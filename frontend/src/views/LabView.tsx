import { BarChart3, Filter, Play, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api/client'
import type { ChatSettings, ChunkPresetResult, ProviderChoice, RetrievalMode } from '../types'

interface LabViewProps {
  settings: ChatSettings
  onChangeSettings: (next: ChatSettings) => void
}

export function LabView({ settings, onChangeSettings }: LabViewProps) {
  const [running, setRunning] = useState(false)
  const [results, setResults] = useState<ChunkPresetResult[] | null>(null)
  const [note, setNote] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const update = <K extends keyof ChatSettings>(key: K, val: ChatSettings[K]) => {
    const next = { ...settings, [key]: val }
    if (key === 'dense_weight') next.bm25_weight = Number((1 - Number(val)).toFixed(2))
    onChangeSettings(next)
  }

  const runBenchmark = async () => {
    setRunning(true)
    setErr(null)
    try {
      const res = await api.runChunkingBenchmark(settings.top_k)
      setResults(res.presets)
      setNote(`${res.note} (Embedding: ${res.embedding_model}, Top-${res.top_k})`)
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-4">
      {/* Live Retrieval Controls */}
      <section className="glass-panel rounded-3xl p-6">
        <div className="flex items-center gap-2.5 mb-5">
          <div className="h-9 w-9 rounded-xl bg-teal-100/90 flex items-center justify-center">
            <SlidersHorizontal className="h-4.5 w-4.5 text-teal-700" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900">Retrieval Tuning & Guardrail Controls</h2>
            <p className="text-xs text-slate-500">
              Changes apply live to the Clinical Q&A tab so you can compare Dense, BM25, Hybrid RRF, and Reranking behavior
            </p>
          </div>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* Retrieval Mode */}
          <div className="glass-subtle rounded-2xl p-4">
            <label className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
              Retrieval Mode
            </label>
            <div className="grid grid-cols-3 gap-1.5 mt-2.5">
              {(['hybrid', 'dense', 'bm25'] as RetrievalMode[]).map((mode) => (
                <button
                  key={mode}
                  onClick={() => update('retrieval_mode', mode)}
                  className={`py-2 rounded-xl text-xs font-semibold capitalize transition border ${
                    settings.retrieval_mode === mode
                      ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                      : 'bg-white/75 text-slate-600 border-white hover:bg-white'
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>
            <p className="text-[10.5px] text-slate-500 mt-2">
              Hybrid fuses Chroma cosine + BM25 lexical ranks via RRF.
            </p>
          </div>

          {/* Dense vs BM25 Fusion Slider */}
          <div className="glass-subtle rounded-2xl p-4">
            <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wide text-slate-500">
              <span>Fusion Weight</span>
              <span className="font-mono text-teal-700">
                D:{settings.dense_weight.toFixed(2)} / B:{settings.bm25_weight.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={settings.dense_weight}
              onChange={(e) => update('dense_weight', Number(e.target.value))}
              className="w-full mt-4 accent-teal-600"
            />
            <div className="flex justify-between text-[10px] text-slate-400 mt-1">
              <span>More BM25 (exact IDs)</span>
              <span>More Dense (semantic)</span>
            </div>
          </div>

          {/* Top-K & Reranker */}
          <div className="glass-subtle rounded-2xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                Top-K Chunks
              </span>
              <span className="font-mono text-xs font-bold text-sky-700">{settings.top_k}</span>
            </div>
            <input
              type="range"
              min={1}
              max={10}
              step={1}
              value={settings.top_k}
              onChange={(e) => update('top_k', Number(e.target.value))}
              className="w-full accent-sky-600"
            />
            <label className="flex items-center justify-between cursor-pointer pt-1">
              <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-teal-600" /> Cross-Encoder Reranker
              </span>
              <input
                type="checkbox"
                checked={settings.use_reranker}
                onChange={(e) => update('use_reranker', e.target.checked)}
                className="h-4 w-4 accent-teal-600 rounded"
              />
            </label>
          </div>

          {/* Confidence Gate Threshold */}
          <div className="glass-subtle rounded-2xl p-4">
            <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wide text-slate-500">
              <span>Confidence Gate (τ)</span>
              <span className="font-mono text-amber-700">{settings.relevance_threshold.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={0.85}
              step={0.02}
              value={settings.relevance_threshold}
              onChange={(e) => update('relevance_threshold', Number(e.target.value))}
              className="w-full mt-4 accent-amber-500"
            />
            <p className="text-[10.5px] text-slate-500 mt-1.5">
              Queries scoring below τ trigger a safe refusal before the LLM runs.
            </p>
          </div>

          {/* Category Metadata Filter */}
          <div className="glass-subtle rounded-2xl p-4 md:col-span-2">
            <label className="text-[11px] font-bold uppercase tracking-wide text-slate-500 flex items-center gap-1.5">
              <Filter className="h-3 w-3" /> Metadata Filters (Chroma + BM25)
            </label>
            <div className="grid sm:grid-cols-2 gap-3 mt-2.5">
              <select
                value={settings.category_filter}
                onChange={(e) => update('category_filter', e.target.value)}
                className="glass-input rounded-xl px-3 py-2 text-xs text-slate-800"
              >
                <option value="">All Categories</option>
                <option value="core_guide">core_guide (NSH-EDU-001)</option>
                <option value="measurements_glossary">measurements_glossary (NSH-EDU-002)</option>
                <option value="safety_policy">safety_policy (NSH-EDU-003)</option>
                <option value="fictional_cases">fictional_cases (NSH-EDU-004)</option>
                <option value="uploaded_doc">uploaded_doc</option>
              </select>
              <select
                value={settings.doc_id_filter}
                onChange={(e) => update('doc_id_filter', e.target.value)}
                className="glass-input rounded-xl px-3 py-2 text-xs text-slate-800"
              >
                <option value="">All Document IDs</option>
                <option value="NSH-EDU-001">NSH-EDU-001 (PDF)</option>
                <option value="NSH-EDU-002">NSH-EDU-002 (DOCX)</option>
                <option value="NSH-EDU-003">NSH-EDU-003 (MD)</option>
                <option value="NSH-EDU-004">NSH-EDU-004 (TXT)</option>
              </select>
            </div>
          </div>

          {/* Multi-Provider AI Routing Controls */}
          <div className="glass-subtle rounded-2xl p-4 md:col-span-3">
            <div className="grid sm:grid-cols-3 gap-4 items-center">
              <div>
                <label className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                  Primary Generator API
                </label>
                <select
                  value={settings.preferred_provider}
                  onChange={(e) => update('preferred_provider', e.target.value as ProviderChoice)}
                  className="glass-input rounded-xl px-3 py-2 text-xs text-slate-800 w-full mt-1.5"
                >
                  <option value="auto">auto (Gemini → Groq → NVIDIA → Ollama)</option>
                  <option value="gemini">gemini (gemini-3.5-flash-lite)</option>
                  <option value="groq">groq (openai/gpt-oss-20b)</option>
                  <option value="nvidia">nvidia (nemotron-3.5-bolt-e4b)</option>
                  <option value="ollama">ollama (qwen2.5:7b local)</option>
                </select>
              </div>
              <label className="flex items-center justify-between gap-2 cursor-pointer rounded-xl bg-white/60 border border-white px-3.5 py-2.5">
                <div>
                  <div className="text-xs font-semibold text-slate-800">Query Rewriting (Groq)</div>
                  <div className="text-[10px] text-slate-500">Expands query terms before search</div>
                </div>
                <input
                  type="checkbox"
                  checked={settings.enable_query_rewrite}
                  onChange={(e) => update('enable_query_rewrite', e.target.checked)}
                  className="h-4 w-4 accent-teal-600 rounded"
                />
              </label>
              <label className="flex items-center justify-between gap-2 cursor-pointer rounded-xl bg-white/60 border border-white px-3.5 py-2.5">
                <div>
                  <div className="text-xs font-semibold text-slate-800">Safety Judge (NVIDIA → Groq)</div>
                  <div className="text-[10px] text-slate-500">Cross-checks grounding post-generation</div>
                </div>
                <input
                  type="checkbox"
                  checked={settings.enable_safety_judge}
                  onChange={(e) => update('enable_safety_judge', e.target.checked)}
                  className="h-4 w-4 accent-teal-600 rounded"
                />
              </label>
            </div>
          </div>
        </div>
      </section>

      {/* Task 3 Chunking Experiment */}
      <section className="glass-panel rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-sky-100/90 flex items-center justify-center">
              <BarChart3 className="h-4.5 w-4.5 text-sky-700" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900">
                Chunking & FAISS Experiment (Task 3)
              </h2>
              <p className="text-xs text-slate-500">
                Compares 300/50, 512/100, 800/150, and 1200/200 presets on the 20 isolated golden questions
              </p>
            </div>
          </div>
          <button
            onClick={runBenchmark}
            disabled={running}
            className="btn-clinical px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? 'Running Benchmark…' : 'Run Chunking Benchmark'}
          </button>
        </div>

        {err && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700 mb-4">
            {err}
          </div>
        )}

        {results ? (
          <div className="space-y-5">
            <div className="h-72 w-full rounded-2xl bg-white/60 border border-white p-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={results.map((r) => ({ ...r, recallPct: Math.round(r.recall_at_k * 100), mrrPct: Math.round(r.mrr * 100) }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} />
                  <Tooltip
                    contentStyle={{
                      background: 'rgba(255,255,255,0.92)',
                      borderRadius: 12,
                      border: '1px solid rgba(255,255,255,0.95)',
                      boxShadow: '0 8px 24px rgba(15,23,42,0.08)',
                      fontSize: 12,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="recallPct" name={`Recall@${settings.top_k} (%)`} fill="#0D9488" radius={[8, 8, 0, 0]} />
                  <Bar dataKey="mrrPct" name="MRR × 100" fill="#0284C7" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="text-[11px] uppercase text-slate-500 border-b border-white/80">
                    <th className="py-2.5 px-3">Size / Overlap</th>
                    <th className="py-2.5 px-3 text-right">Chunks</th>
                    <th className="py-2.5 px-3 text-right">Avg Chars</th>
                    <th className="py-2.5 px-3 text-right">Recall@{settings.top_k}</th>
                    <th className="py-2.5 px-3 text-right">MRR</th>
                    <th className="py-2.5 px-3 text-right">Index Time</th>
                    <th className="py-2.5 px-3 text-right">Avg Query</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/60 font-mono">
                  {results.map((r) => (
                    <tr key={r.label} className="hover:bg-white/55">
                      <td className="py-2.5 px-3 font-bold text-teal-700">{r.label}</td>
                      <td className="py-2.5 px-3 text-right">{r.chunk_count}</td>
                      <td className="py-2.5 px-3 text-right">{r.avg_chunk_chars}</td>
                      <td className="py-2.5 px-3 text-right font-bold text-emerald-700">
                        {(r.recall_at_k * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-3 text-right text-sky-700">{r.mrr.toFixed(3)}</td>
                      <td className="py-2.5 px-3 text-right">{r.index_ms.toFixed(0)} ms</td>
                      <td className="py-2.5 px-3 text-right">{r.avg_query_ms.toFixed(1)} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {note && <p className="text-[11px] text-slate-500">{note}</p>}
          </div>
        ) : (
          <div className="rounded-2xl bg-white/45 border border-white/80 py-14 text-center text-slate-500 text-xs">
            Click <span className="font-semibold text-teal-700">Run Chunking Benchmark</span> to compare chunk sizes & overlaps in FAISS using your active Hugging Face embedding model.
          </div>
        )}
      </section>
    </div>
  )
}
