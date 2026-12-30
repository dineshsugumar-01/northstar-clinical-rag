"""Unit tests for MultiProviderLLMRouter circuit breaker & automatic failover."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings
from app.llm_router import MultiProviderLLMRouter, parse_judge_json


def _make_settings() -> Settings:
    return Settings(
        llm_provider="auto",
        gemini_api_key="test-gemini",
        groq_api_key="test-groq",
        nvidia_api_key="test-nvidia",
        route_generate="gemini,groq,nvidia,ollama",
        route_rewrite="groq,gemini,nvidia,ollama",
        route_verify="nvidia,groq,gemini,ollama",
        circuit_breaker_failure_threshold=2,
        circuit_breaker_cooldown_seconds=60,
    )


def test_task_specialized_route_chains():
    router = MultiProviderLLMRouter(_make_settings())
    assert router.route_chain("generate")[0] == "gemini"
    assert router.route_chain("rewrite")[0] == "groq"
    assert router.route_chain("verify")[0] == "nvidia"


def test_failover_and_circuit_breaker(monkeypatch):
    router = MultiProviderLLMRouter(_make_settings())
    calls = []

    def fake_call(provider, system_prompt, user_prompt, max_tokens=700, temperature=0.0):
        calls.append(provider)
        if provider == "gemini":
            raise RuntimeError("HTTP 429 rate limited")
        return f"answered-by-{provider}"

    monkeypatch.setattr(router, "_call_sync", fake_call)

    # Call 1: gemini fails -> auto failover to groq
    text, prov, _, attempts = router.invoke_with_fallback("generate", "sys", "hi")
    assert prov == "groq"
    assert text == "answered-by-groq"
    assert attempts[0].provider == "gemini" and attempts[0].status == "error"
    assert attempts[1].provider == "groq" and attempts[1].status == "ok"

    # Call 2: gemini fails again -> trips circuit breaker OPEN
    router.invoke_with_fallback("generate", "sys", "hi")
    assert router._states["gemini"].is_open() is True

    # Call 3: gemini is skipped immediately via circuit breaker
    _, prov3, _, attempts3 = router.invoke_with_fallback("generate", "sys", "hi")
    assert prov3 == "groq"
    assert attempts3[0].status == "skipped_circuit"

    # Reset restores gemini
    router.reset_provider("gemini")
    assert router._states["gemini"].is_open() is False


def test_manual_trip_and_reset():
    router = MultiProviderLLMRouter(_make_settings())
    router.trip_provider("groq")
    assert router._states["groq"].is_open() is True
    router.reset_provider()
    assert router._states["groq"].is_open() is False


def test_parse_judge_json():
    sup, score, reason = parse_judge_json('```json\n{"supported": true, "score": 0.94, "reason": "All claims cited."}\n```')
    assert sup is True
    assert score == 0.94
    assert "cited" in reason
