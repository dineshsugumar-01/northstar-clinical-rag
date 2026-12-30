import {
  Activity,
  ArrowRight,
  Cpu,
  Database,
  FileStack,
  Layers,
  MessageSquare,
  RefreshCw,
  RotateCcw,
  SearchCheck,
  ShieldCheck,
  Sparkles,
  ZapOff,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { HealthInfo, ProviderStatus } from '../types'

interface ArchitectureViewProps {
  health: HealthInfo | null
}

const STAGES = [
  { icon: FileStack, title: '1. Multi-Format Load', desc: 'PyMuPDF (PDF), python-docx (DOCX tables → MD), Text/MD loaders with SHA-256 dedup & metadata.' },
  { icon: Layers, title: '2. Structure Chunking', desc: 'RecursiveCharacterTextSplitter (512 chars / 100 overlap) with deterministic chunk IDs & page numbers.' },
  { icon: Database, title: '3. Embed & Index', desc: 'Hugging Face BAAI/bge-base-en-v1.5 (768-dim) → Persistent ChromaDB cosine store + BM25 lexical index.' },
  { icon: SearchCheck, title: '4. Query Rewrite + Hybrid', desc: 'Groq expands queries → Dense + BM25 search fused via Reciprocal Rank Fusion (RRF) + metadata filters.' },
  { icon: Sparkles, title: '5. Cross-Encoder Rerank', desc: 'ms-marco-MiniLM-L-6-v2 rescores top-15 candidates into top-5 high-precision evidence chunks.' },
  { icon: ShieldCheck, title: '6. Safety & Threshold Gate', desc: 'Emergency triage detector, injection guard, dosing/diagnosis refusal, and relevance gate (τ = 0.15).' },
  { icon: MessageSquare, title: '7. Multi-API Gen + Judge', desc: 'Gemini streams cited answers (failover: Groq → NVIDIA → Ollama). Independent judge verifies grounding.' },
]

export function ArchitectureView({ health }: ArchitectureViewProps) {
  const [providers, setProviders] = useState<ProviderStatus[]>(health?.providers ?? [])
  const [routes, setRoutes] = useState(health?.routes ?? { generate: [], rewrite: [], verify: [] })
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)

  const refresh = async () => {
    const res = await api.providers()
    setProviders(res.providers)
    setRoutes(res.routes)
  }

  useEffect(() => {
    refresh().catch(() => {})
  }, [])

  const handleProbe = async () => {
    setBusy(true)
    setNote(null)
    try {
      const res = await api.probeProviders()
      setProviders(res.providers)
      const summary = res.probes.map((p) => `${p.provider}: ${p.status} (${p.latency_ms}ms)`).join(' · ')
      setNote(`Live probe complete — ${summary}`)
    } finally {
      setBusy(false)
    }
  }

  const handleTrip = async (prov: string) => {
    setBusy(true)
    try {
      const res = await api.tripProvider(prov)
      setProviders(res.providers)
      setNote(`Simulated fault on ${prov}: circuit breaker OPEN. Queries now auto-failover to next healthy provider.`)
    } finally {
      setBusy(false)
    }
  }

  const handleReset = async () => {
    setBusy(true)
    try {
      const res = await api.resetProviders()
      setProviders(res.providers)
      setNote('All circuit breakers reset to healthy/idle.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      {/* Live Multi-Provider Fault Tolerance Console */}
      <section className="glass-panel rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Multi-Provider AI Routing & Circuit Breakers
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              3 cloud APIs (Gemini, Groq, NVIDIA NIM) + local Ollama fallback assigned to specialized AI workloads with automatic failover
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleReset}
              disabled={busy}
              className="flex items-center gap-1.5 rounded-xl bg-white/80 hover:bg-white border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset Circuits
            </button>
            <button
              onClick={handleProbe}
              disabled={busy}
              className="btn-clinical flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
              Probe All APIs
            </button>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-3">
          {providers.map((p) => {
            const healthy = p.configured && !p.circuit_open
            return (
              <div
                key={p.provider}
                className={`rounded-2xl p-4 border transition ${
                  p.circuit_open
                    ? 'bg-rose-50/75 border-rose-200'
                    : healthy
                    ? 'glass-subtle border-white/90'
                    : 'bg-slate-50/60 border-slate-200'
                }`}
              >
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-mono text-xs font-bold uppercase text-slate-900 flex items-center gap-1.5">
                    <Activity className={`h-3.5 w-3.5 ${p.circuit_open ? 'text-rose-500' : healthy ? 'text-emerald-500' : 'text-slate-400'}`} />
                    {p.provider}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[9.5px] font-bold uppercase ${
                      p.circuit_open
                        ? 'bg-rose-100 text-rose-700'
                        : !p.configured
                        ? 'bg-slate-200 text-slate-600'
                        : 'bg-emerald-100 text-emerald-700'
                    }`}
                  >
                    {p.circuit_open ? 'Circuit Open' : !p.configured ? 'Unconfigured' : p.last_status}
                  </span>
                </div>
                <p className="text-[11px] font-semibold text-teal-700">{p.role}</p>
                <p className="font-mono text-[10px] text-slate-500 truncate mt-0.5">{p.model}</p>

                <div className="grid grid-cols-3 gap-1.5 mt-3 text-center font-mono text-[10px]">
                  <div className="rounded-lg bg-white/75 border border-white py-1">
                    <div className="text-slate-400">OK</div>
                    <div className="font-bold text-emerald-700">{p.total_successes}</div>
                  </div>
                  <div className="rounded-lg bg-white/75 border border-white py-1">
                    <div className="text-slate-400">Fail</div>
                    <div className="font-bold text-rose-600">{p.total_failures}</div>
                  </div>
                  <div className="rounded-lg bg-white/75 border border-white py-1">
                    <div className="text-slate-400">Avg ms</div>
                    <div className="font-bold text-slate-800">{p.avg_latency_ms.toFixed(0)}</div>
                  </div>
                </div>

                {p.last_error && (
                  <p className="text-[10px] text-rose-700 mt-2 line-clamp-2 font-mono">{p.last_error}</p>
                )}

                <button
                  onClick={() => handleTrip(p.provider)}
                  disabled={busy || p.circuit_open}
                  className="mt-3 w-full flex items-center justify-center gap-1 rounded-xl border border-rose-200/80 bg-white/70 hover:bg-rose-50 py-1.5 text-[10.5px] font-semibold text-rose-700 disabled:opacity-45 transition"
                >
                  <ZapOff className="h-3 w-3" />
                  {p.circuit_open ? 'Fault Active' : 'Simulate Fault'}
                </button>
              </div>
            )
          })}
        </div>

        {/* Failover Chains */}
        <div className="grid md:grid-cols-3 gap-2.5 mt-4 text-[11px]">
          {[
            ['RAG Generation Chain', routes.generate],
            ['Query Rewrite Chain', routes.rewrite],
            ['Safety Judge Chain', routes.verify],
          ].map(([label, chain]) => (
            <div key={label as string} className="glass-subtle rounded-xl px-3.5 py-2.5">
              <div className="text-[10px] font-bold uppercase tracking-wide text-slate-500 mb-1">
                {label as string}
              </div>
              <div className="font-mono font-semibold text-teal-800 flex items-center flex-wrap gap-1">
                {((chain as string[]) || []).map((name, i, arr) => (
                  <span key={`${name}-${i}`} className="flex items-center gap-1">
                    <span>{name}</span>
                    {i < arr.length - 1 && <ArrowRight className="h-3 w-3 text-slate-400" />}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>

        {note && (
          <div className="mt-3 rounded-xl bg-sky-50/90 border border-sky-200 px-3.5 py-2 text-xs text-sky-900">
            {note}
          </div>
        )}
      </section>

      {/* Pipeline Stages */}
      <section className="glass-panel rounded-3xl p-6">
        <h2 className="text-lg font-bold text-slate-900">Production RAG Execution Pipeline (Task 6)</h2>
        <p className="text-xs text-slate-500 mt-0.5 mb-5">
          End-to-end LangChain + Multi-API architecture powering Northstar Clinical RAG
        </p>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {STAGES.map(({ icon: Icon, title, desc }, i) => (
            <div key={title} className="relative glass-subtle rounded-2xl p-4 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-teal-500/15 to-sky-500/20 border border-teal-200/70 flex items-center justify-center">
                  <Icon className="h-4.5 w-4.5 text-teal-700" />
                </div>
                {i < STAGES.length - 1 && (
                  <ArrowRight className="hidden lg:block h-4 w-4 text-slate-300" />
                )}
              </div>
              <h3 className="text-xs font-bold text-slate-900">{title}</h3>
              <p className="text-[11px] text-slate-600 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Specs & RAG vs Fine-Tuning */}
      <div className="grid md:grid-cols-2 gap-4">
        <section className="glass-panel rounded-3xl p-6 space-y-3">
          <div className="flex items-center gap-2">
            <Cpu className="h-4.5 w-4.5 text-teal-700" />
            <h3 className="text-sm font-bold text-slate-900">Active Models & Infrastructure</h3>
          </div>
          <div className="space-y-2 text-xs">
            {[
              ['Primary Answer Generator', 'gemini-3.5-flash-lite (Gemini)'],
              ['Query Rewriter / Fast Failover', 'openai/gpt-oss-20b (Groq)'],
              ['Independent Safety Judge', 'nvidia/nemotron-3.5-bolt-e4b (NVIDIA NIM)'],
              ['Offline Local Fallback', 'qwen2.5:7b (Ollama)'],
              ['Embedding Model', health?.embedding_model ?? 'BAAI/bge-base-en-v1.5'],
              ['Cross-Encoder Reranker', health?.reranker_model ?? 'cross-encoder/ms-marco-MiniLM-L-6-v2'],
              ['Vector Store + Lexical', 'ChromaDB (cosine) + BM25Okapi (RRF)'],
            ].map(([k, v]) => (
              <div key={k} className="flex items-center justify-between gap-3 py-1.5 border-b border-white/60 last:border-0">
                <span className="text-slate-500 font-medium">{k}</span>
                <span className="font-mono text-[11px] font-semibold text-slate-800 text-right">{v}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="glass-panel rounded-3xl p-6 space-y-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4.5 w-4.5 text-sky-700" />
            <h3 className="text-sm font-bold text-slate-900">Why RAG vs. Fine-Tuning (Task 1)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="text-[10.5px] uppercase text-slate-500 border-b border-white/70">
                  <th className="py-2 text-left">Criterion</th>
                  <th className="py-2 text-left">RAG (This App)</th>
                  <th className="py-2 text-left">Fine-Tuning</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/60 text-slate-700">
                <tr>
                  <td className="py-2 font-semibold">Knowledge updates</td>
                  <td className="py-2 text-teal-700 font-medium">Instant re-index</td>
                  <td className="py-2">Requires retraining</td>
                </tr>
                <tr>
                  <td className="py-2 font-semibold">Page citations</td>
                  <td className="py-2 text-teal-700 font-medium">Exact [doc_id, p.X]</td>
                  <td className="py-2">Unreliable memory</td>
                </tr>
                <tr>
                  <td className="py-2 font-semibold">Fault tolerance</td>
                  <td className="py-2 text-teal-700 font-medium">4-provider failover</td>
                  <td className="py-2">Single model endpoint</td>
                </tr>
                <tr>
                  <td className="py-2 font-semibold">Hallucination control</td>
                  <td className="py-2 text-teal-700 font-medium">Judge + τ gate + refuse</td>
                  <td className="py-2">Harder to guarantee</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  )
}
