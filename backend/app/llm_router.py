"""Fault-tolerant Multi-Provider AI Router with per-provider Circuit Breakers.

Routes different AI workloads to specialized providers (all imported safely from .env):
  - generate (Grounded RAG Answer):   gemini -> groq -> nvidia -> ollama
  - rewrite  (Query Expansion):       groq   -> gemini -> nvidia -> ollama
  - verify   (Faithfulness Judge):    nvidia -> groq   -> gemini -> ollama

Provides:
  - Per-provider circuit breaker (trips after N consecutive failures, half-open recovery)
  - Automatic ordered failover with complete ProviderAttempt audit trail
  - Streaming SSE token generator with seamless failover if the first provider fails before streaming
  - Live provider health probe & manual circuit trip/reset endpoints for failover testing
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.config import Settings
from app.schemas import ProviderAttempt

logger = logging.getLogger(__name__)

TaskKind = Literal["generate", "rewrite", "verify"]


@dataclass
class CircuitState:
    name: str
    consecutive_failures: int = 0
    open_until: float = 0.0
    total_calls: int = 0
    total_successes: int = 0
    total_failures: int = 0
    total_latency_ms: float = 0.0
    last_error: str | None = None
    last_status: str = "idle"
    manual_trip: bool = False

    def is_open(self) -> bool:
        if self.manual_trip:
            return True
        if self.open_until <= 0.0:
            return False
        if time.monotonic() >= self.open_until:
            # Half-open: allow next probe
            self.open_until = 0.0
            return False
        return True

    def cooldown_remaining(self) -> float:
        if self.manual_trip:
            return -1.0  # indicates manual fault injection
        return max(0.0, round(self.open_until - time.monotonic(), 1))

    def record_success(self, latency_ms: float) -> None:
        self.total_calls += 1
        self.total_successes += 1
        self.consecutive_failures = 0
        self.open_until = 0.0
        self.total_latency_ms += latency_ms
        self.last_error = None
        self.last_status = "healthy"

    def record_failure(self, err: str, threshold: int, cooldown_s: int) -> None:
        self.total_calls += 1
        self.total_failures += 1
        self.consecutive_failures += 1
        self.last_error = err[:240]
        if self.consecutive_failures >= threshold:
            self.open_until = time.monotonic() + cooldown_s
            self.last_status = "circuit_open"
        else:
            self.last_status = "degraded"

    def reset(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0
        self.manual_trip = False
        self.last_error = None
        self.last_status = "idle"


class ProviderCallError(RuntimeError):
    def __init__(self, provider: str, message: str) -> None:
        super().__init__(message)
        self.provider = provider


class MultiProviderLLMRouter:
    """Specialized task router + circuit-breaker failover across Gemini, Groq, NVIDIA & Ollama."""

    ALL_PROVIDERS: tuple[str, ...] = ("gemini", "groq", "nvidia", "ollama")

    TASK_ROLE_LABELS: dict[str, str] = {
        "gemini": "Primary RAG Answer Synthesis",
        "groq": "Fast Query Rewriting & Failover",
        "nvidia": "Independent Faithfulness / Safety Judge",
        "ollama": "Offline Local Fallback (Zero Cloud Cost)",
    }

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._states: dict[str, CircuitState] = {
            p: CircuitState(name=p) for p in self.ALL_PROVIDERS
        }

    def model_for(self, provider: str) -> str:
        if provider == "gemini":
            return self.settings.gemini_model
        if provider == "groq":
            return self.settings.groq_model
        if provider == "nvidia":
            return self.settings.nvidia_model
        return self.settings.ollama_model

    def is_configured(self, provider: str) -> bool:
        if provider == "gemini":
            return bool(self.settings.gemini_api_key.strip())
        if provider == "groq":
            return bool(self.settings.groq_api_key.strip())
        if provider == "nvidia":
            return bool(self.settings.nvidia_api_key.strip())
        if provider == "ollama":
            return bool(self.settings.ollama_base_url.strip())
        return False

    def route_chain(self, task: TaskKind, preferred: str = "auto") -> list[str]:
        if task == "generate":
            base = self.settings.parse_route(self.settings.route_generate)
        elif task == "rewrite":
            base = self.settings.parse_route(self.settings.route_rewrite)
        else:
            base = self.settings.parse_route(self.settings.route_verify)

        if not base:
            base = list(self.ALL_PROVIDERS)

        # Respect explicit provider override (still falls back to the rest on failure!)
        if preferred and preferred != "auto" and preferred in self.ALL_PROVIDERS:
            return [preferred] + [p for p in base if p != preferred]

        # Respect global LLM_PROVIDER override if pinned in .env
        pinned = self.settings.llm_provider.lower().strip()
        if task == "generate" and pinned in self.ALL_PROVIDERS:
            return [pinned] + [p for p in base if p != pinned]
        return base

    def status_snapshot(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for p in self.ALL_PROVIDERS:
            st = self._states[p]
            avg_ms = (st.total_latency_ms / st.total_successes) if st.total_successes else 0.0
            out.append(
                {
                    "provider": p,
                    "model": self.model_for(p),
                    "role": self.TASK_ROLE_LABELS[p],
                    "configured": self.is_configured(p),
                    "circuit_open": st.is_open(),
                    "manual_fault": st.manual_trip,
                    "cooldown_remaining_s": st.cooldown_remaining(),
                    "consecutive_failures": st.consecutive_failures,
                    "total_calls": st.total_calls,
                    "total_successes": st.total_successes,
                    "total_failures": st.total_failures,
                    "avg_latency_ms": round(avg_ms, 1),
                    "last_status": "circuit_open" if st.is_open() else st.last_status,
                    "last_error": st.last_error,
                }
            )
        return out

    def trip_provider(self, provider: str) -> None:
        if provider not in self._states:
            raise ValueError(f"Unknown provider: {provider}")
        with self._lock:
            st = self._states[provider]
            st.manual_trip = True
            st.last_status = "circuit_open"
            st.last_error = "Manual fault injected for failover testing"

    def reset_provider(self, provider: str | None = None) -> None:
        with self._lock:
            targets = [provider] if provider else list(self.ALL_PROVIDERS)
            for p in targets:
                if p and p in self._states:
                    self._states[p].reset()

    def _call_sync(
        self,
        provider: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 700,
        temperature: float = 0.0,
    ) -> str:
        timeout = self.settings.provider_timeout_seconds
        model = self.model_for(provider)

        if provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload: dict[str, Any] = {
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
            }
            if system_prompt:
                payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
            r = httpx.post(
                url,
                headers={"x-goog-api-key": self.settings.gemini_api_key},
                json=payload,
                timeout=timeout,
            )
            if r.status_code != 200:
                raise ProviderCallError(provider, f"HTTP {r.status_code}: {r.text[:220]}")
            data = r.json()
            cands = data.get("candidates") or []
            if not cands:
                raise ProviderCallError(provider, "Empty candidates list from Gemini")
            parts = (cands[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                raise ProviderCallError(provider, "Empty text from Gemini")
            return text

        if provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}
            r = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self.settings.groq_api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    **extra,
                },
                timeout=timeout,
            )
            if r.status_code != 200:
                raise ProviderCallError(provider, f"HTTP {r.status_code}: {r.text[:220]}")
            text = (r.json()["choices"][0]["message"].get("content") or "").strip()
            if not text:
                raise ProviderCallError(provider, "Empty text from Groq")
            return text

        if provider == "nvidia":
            url = "https://integrate.api.nvidia.com/v1/chat/completions"
            r = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self.settings.nvidia_api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=timeout,
            )
            if r.status_code != 200:
                raise ProviderCallError(provider, f"HTTP {r.status_code}: {r.text[:220]}")
            text = (r.json()["choices"][0]["message"].get("content") or "").strip()
            if not text:
                raise ProviderCallError(provider, "Empty text from NVIDIA")
            return text

        # Local Ollama fallback
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        r = httpx.post(
            url,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens},
            },
            timeout=max(timeout, 45.0),
        )
        if r.status_code != 200:
            raise ProviderCallError(provider, f"HTTP {r.status_code}: {r.text[:220]}")
        text = ((r.json().get("message") or {}).get("content") or "").strip()
        if not text:
            raise ProviderCallError(provider, "Empty text from Ollama")
        return text

    async def _stream_async(
        self,
        provider: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = 750,
        temperature: float = 0.0,
    ) -> AsyncIterator[str]:
        timeout = httpx.Timeout(self.settings.provider_timeout_seconds, read=45.0)
        model = self.model_for(provider)

        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"
                payload: dict[str, Any] = {
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
                }
                if system_prompt:
                    payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
                async with client.stream(
                    "POST",
                    url,
                    headers={"x-goog-api-key": self.settings.gemini_api_key},
                    json=payload,
                ) as resp:
                    if resp.status_code != 200:
                        body = (await resp.aread()).decode("utf-8", errors="replace")
                        raise ProviderCallError(provider, f"HTTP {resp.status_code}: {body[:220]}")
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        data = json.loads(raw)
                        if "error" in data:
                            raise ProviderCallError(provider, str(data["error"]))
                        for cand in data.get("candidates") or []:
                            for part in (cand.get("content") or {}).get("parts") or []:
                                txt = part.get("text", "")
                                if txt:
                                    yield txt
                return

            if provider in ("groq", "nvidia"):
                url = (
                    "https://api.groq.com/openai/v1/chat/completions"
                    if provider == "groq"
                    else "https://integrate.api.nvidia.com/v1/chat/completions"
                )
                key = self.settings.groq_api_key if provider == "groq" else self.settings.nvidia_api_key
                extra = {"reasoning_effort": "low"} if (provider == "groq" and model.startswith("openai/gpt-oss")) else {}
                async with client.stream(
                    "POST",
                    url,
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "stream": True,
                        **extra,
                    },
                ) as resp:
                    if resp.status_code != 200:
                        body = (await resp.aread()).decode("utf-8", errors="replace")
                        raise ProviderCallError(provider, f"HTTP {resp.status_code}: {body[:220]}")
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        chunk = json.loads(raw)
                        choices = chunk.get("choices") or []
                        if choices:
                            delta = (choices[0].get("delta") or {}).get("content") or ""
                            if delta:
                                yield delta
                return

            # Local Ollama streaming
            url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
            async with client.stream(
                "POST",
                url,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": True,
                    "options": {"temperature": temperature, "num_predict": max_tokens},
                },
            ) as resp:
                if resp.status_code != 200:
                    body = (await resp.aread()).decode("utf-8", errors="replace")
                    raise ProviderCallError(provider, f"HTTP {resp.status_code}: {body[:220]}")
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    txt = ((data.get("message") or {}).get("content") or "")
                    if txt:
                        yield txt

    def invoke_with_fallback(
        self,
        task: TaskKind,
        system_prompt: str,
        user_prompt: str,
        preferred: str = "auto",
        max_tokens: int = 700,
        temperature: float = 0.0,
    ) -> tuple[str, str, str, list[ProviderAttempt]]:
        """Execute task across failover chain; returns (text, provider, model, attempts)."""
        chain = self.route_chain(task, preferred=preferred)
        attempts: list[ProviderAttempt] = []
        last_err = "No providers configured"

        for provider in chain:
            model = self.model_for(provider)
            if not self.is_configured(provider):
                attempts.append(
                    ProviderAttempt(task=task, provider=provider, model=model, status="unconfigured")
                )
                continue
            state = self._states[provider]
            if state.is_open():
                attempts.append(
                    ProviderAttempt(
                        task=task,
                        provider=provider,
                        model=model,
                        status="skipped_circuit",
                        error=state.last_error or "circuit open",
                    )
                )
                continue

            t0 = time.perf_counter()
            try:
                text = self._call_sync(provider, system_prompt, user_prompt, max_tokens, temperature)
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                with self._lock:
                    state.record_success(ms)
                attempts.append(
                    ProviderAttempt(task=task, provider=provider, model=model, status="ok", latency_ms=ms)
                )
                return text, provider, model, attempts
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                msg = str(exc)[:220]
                last_err = f"{provider}: {msg}"
                logger.warning("[%s] provider %s failed (%s ms): %s", task, provider, ms, msg)
                with self._lock:
                    state.record_failure(
                        msg,
                        threshold=self.settings.circuit_breaker_failure_threshold,
                        cooldown_s=self.settings.circuit_breaker_cooldown_seconds,
                    )
                attempts.append(
                    ProviderAttempt(
                        task=task, provider=provider, model=model, status="error", latency_ms=ms, error=msg
                    )
                )

        raise ProviderCallError("all", f"All providers failed for {task}. Last error: {last_err}")

    async def stream_with_fallback(
        self,
        task: TaskKind,
        system_prompt: str,
        user_prompt: str,
        preferred: str = "auto",
        max_tokens: int = 750,
        temperature: float = 0.0,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield provider meta, token chunks, and final attempt list with automatic failover."""
        chain = self.route_chain(task, preferred=preferred)
        attempts: list[ProviderAttempt] = []

        for provider in chain:
            model = self.model_for(provider)
            if not self.is_configured(provider):
                attempts.append(
                    ProviderAttempt(task=task, provider=provider, model=model, status="unconfigured")
                )
                continue
            state = self._states[provider]
            if state.is_open():
                attempts.append(
                    ProviderAttempt(
                        task=task,
                        provider=provider,
                        model=model,
                        status="skipped_circuit",
                        error=state.last_error or "circuit open",
                    )
                )
                continue

            t0 = time.perf_counter()
            emitted_any = False
            try:
                async for tok in self._stream_async(provider, system_prompt, user_prompt, max_tokens, temperature):
                    if not emitted_any:
                        emitted_any = True
                        yield {"type": "provider", "provider": provider, "model": model}
                    yield {"type": "token", "text": tok}
                if not emitted_any:
                    raise ProviderCallError(provider, "Stream ended with 0 tokens")
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                with self._lock:
                    state.record_success(ms)
                attempts.append(
                    ProviderAttempt(task=task, provider=provider, model=model, status="ok", latency_ms=ms)
                )
                yield {"type": "done", "provider": provider, "model": model, "attempts": attempts}
                return
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                msg = str(exc)[:220]
                logger.warning("[%s] stream provider %s failed (%s ms): %s", task, provider, ms, msg)
                with self._lock:
                    state.record_failure(
                        msg,
                        threshold=self.settings.circuit_breaker_failure_threshold,
                        cooldown_s=self.settings.circuit_breaker_cooldown_seconds,
                    )
                attempts.append(
                    ProviderAttempt(
                        task=task, provider=provider, model=model, status="error", latency_ms=ms, error=msg
                    )
                )
                if emitted_any:
                    # Don't duplicate partial output mid-sentence
                    yield {"type": "done", "provider": provider, "model": model, "attempts": attempts}
                    return

        yield {"type": "error", "error": "All providers failed", "attempts": attempts}

    def probe_all(self) -> list[dict[str, Any]]:
        """Actively ping every configured provider with a tiny health prompt."""
        results = []
        for p in self.ALL_PROVIDERS:
            model = self.model_for(p)
            if not self.is_configured(p):
                results.append({"provider": p, "model": model, "status": "unconfigured", "latency_ms": 0.0})
                continue
            t0 = time.perf_counter()
            try:
                out = self._call_sync(p, "Health check.", "Reply with exactly: OK", max_tokens=200, temperature=0.0)
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                with self._lock:
                    if not self._states[p].manual_trip:
                        self._states[p].record_success(ms)
                results.append(
                    {
                        "provider": p,
                        "model": model,
                        "status": "ok" if not self._states[p].manual_trip else "manual_fault",
                        "latency_ms": ms,
                        "reply": out[:40],
                    }
                )
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                results.append(
                    {"provider": p, "model": model, "status": "error", "latency_ms": ms, "error": str(exc)[:180]}
                )
        return results


def parse_judge_json(raw: str) -> tuple[bool | None, float | None, str]:
    """Safely parse the judge model's JSON verdict."""
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None, None, raw[:180]
    try:
        obj = json.loads(m.group(0))
        supported = obj.get("supported")
        if isinstance(supported, str):
            supported = supported.lower() == "true"
        score = obj.get("score")
        score_f = float(score) if score is not None else (1.0 if supported else 0.0)
        score_f = max(0.0, min(1.0, score_f))
        reason = str(obj.get("reason", ""))[:220]
        return bool(supported) if supported is not None else None, round(score_f, 2), reason
    except Exception:
        return None, None, raw[:180]
