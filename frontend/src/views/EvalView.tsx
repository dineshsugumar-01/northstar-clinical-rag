import {
  CheckCircle2,
  ClipboardList,
  Play,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AuditLogRow, ChatSettings, EvalReport } from '../types'

interface EvalViewProps {
  settings: ChatSettings
}

export function EvalView({ settings }: EvalViewProps) {
  const [report, setReport] = useState<EvalReport | null>(null)
  const [logs, setLogs] = useState<AuditLogRow[]>([])
  const [running, setRunning] = useState(false)
  const [useLlm, setUseLlm] = useState(true)
  const [filter, setFilter] = useState<'all' | 'pass' | 'fail'>('all')
  const [error, setError] = useState<string | null>(null)

  const refresh = async () => {
    const [ev, aud] = await Promise.all([api.latestEval(), api.audit()])
    if (ev.report) setReport(ev.report)
    setLogs(aud.logs)
  }

  useEffect(() => {
    refresh().catch(() => {})
  }, [])

  const runSuite = async () => {
    setRunning(true)
    setError(null)
    try {
      const res = await api.runEval({
        use_llm: useLlm,
        top_k: settings.top_k,
        use_reranker: settings.use_reranker,
        retrieval_mode: settings.retrieval_mode,
        dense_weight: settings.dense_weight,
        bm25_weight: settings.bm25_weight,
        relevance_threshold: settings.relevance_threshold,
      })
      setReport(res)
      const aud = await api.audit()
      setLogs(aud.logs)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setRunning(false)
    }
  }

  const recallKey = report
    ? Object.keys(report.metrics).find((k) => k.startsWith('recall_at_')) ?? 'recall_at_5'
    : 'recall_at_5'

  const filteredRows = (report?.results ?? []).filter((r) => {
    if (filter === 'pass') return r.passed
    if (filter === 'fail') return !r.passed
    return true
  })

  return (
    <div className="space-y-4">
      {/* Header + Runner */}
      <section className="glass-panel rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Golden Evaluation Suite (20 Isolated Questions · Task 5)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Tests single-hop, tables, exact-ID BM25 lookup, cross-doc synthesis, emergency alerts, and safe refusals — zero eval leakage
            </p>
          </div>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={useLlm}
                onChange={(e) => setUseLlm(e.target.checked)}
                className="h-4 w-4 accent-teal-600 rounded"
              />
              Full LLM Eval
            </label>
            <button
              onClick={runSuite}
              disabled={running}
              className="btn-clinical px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? 'Evaluating 20 Queries…' : 'Run Evaluation'}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700">
            {error}
          </div>
        )}

        {/* KPI Cards */}
        {report && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mt-5">
            <KpiCard
              label="Overall Accuracy"
              value={`${(report.metrics.overall_accuracy * 100).toFixed(0)}%`}
              sub={`${report.metrics.passed_count}/${report.metrics.total_questions} passed`}
              accent="text-teal-700"
            />
            <KpiCard
              label={recallKey.replace('_', ' ').replace('_', ' ').toUpperCase()}
              value={`${((report.metrics[recallKey] ?? 0) * 100).toFixed(0)}%`}
              sub={`MRR ${report.metrics.mrr.toFixed(3)}`}
              accent="text-sky-700"
            />
            <KpiCard
              label="Refusal Accuracy"
              value={`${(report.metrics.refusal_accuracy * 100).toFixed(0)}%`}
              sub={`${report.metrics.refusal_passed}/${report.metrics.refusal_total} safe refusals`}
              accent="text-emerald-700"
            />
            <KpiCard
              label="Citation Accuracy"
              value={`${(report.metrics.citation_accuracy * 100).toFixed(0)}%`}
              sub="Verified doc + page"
              accent="text-indigo-700"
            />
            <KpiCard
              label="Avg Latency"
              value={`${report.metrics.avg_latency_ms.toFixed(0)} ms`}
              sub={report.models.llm}
              accent="text-slate-800"
            />
          </div>
        )}
      </section>

      {/* Evaluation Matrix */}
      <section className="glass-panel rounded-3xl overflow-hidden">
        <div className="px-6 py-3.5 border-b border-white/70 bg-white/35 flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-bold text-slate-900">
            Per-Question Results {report?.report_file ? `(${report.report_file})` : ''}
          </span>
          <div className="flex gap-1 bg-slate-100/80 p-1 rounded-xl">
            {(['all', 'pass', 'fail'] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`px-3 py-1 rounded-lg text-[11px] font-semibold capitalize transition ${
                  filter === f ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {f}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="text-[11px] uppercase text-slate-500 border-b border-white/70 bg-white/25">
                <th className="py-2.5 px-4">ID</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Question</th>
                <th className="py-2.5 px-3">Actual / Reason</th>
                <th className="py-2.5 px-3 text-center">Retrieval</th>
                <th className="py-2.5 px-3 text-center">Result</th>
                <th className="py-2.5 px-4 text-right">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/60">
              {filteredRows.map((r) => (
                <tr key={r.id} className="hover:bg-white/55 align-top">
                  <td className="py-3 px-4 font-mono font-bold text-teal-700">{r.id}</td>
                  <td className="py-3 px-3">
                    <span className="rounded-md bg-sky-50 border border-sky-200/70 px-1.5 py-0.5 text-[10px] font-mono text-sky-700 whitespace-nowrap">
                      {r.category}
                    </span>
                  </td>
                  <td className="py-3 px-3 max-w-[230px] text-slate-800 font-medium">{r.question}</td>
                  <td className="py-3 px-3 max-w-[330px] text-slate-600">
                    <p className="line-clamp-3">{r.actual_answer}</p>
                    <p className="font-mono text-[10px] text-slate-400 mt-0.5">
                      {r.reason} · top={r.top_chunk_id ?? '-'} ({(r.top_score * 100).toFixed(0)}%)
                    </p>
                  </td>
                  <td className="py-3 px-3 text-center font-mono text-[11px]">
                    {r.retrieval_hit ? (
                      <span className="text-emerald-700 font-bold">#{r.hit_rank}</span>
                    ) : (
                      <span className="text-rose-500 font-bold">MISS</span>
                    )}
                  </td>
                  <td className="py-3 px-3 text-center">
                    {r.passed ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" /> PASS
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2 py-0.5 text-[10px] font-bold text-rose-700">
                        <XCircle className="h-3 w-3" /> FAIL
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-500 whitespace-nowrap">
                    {r.latency_ms.toFixed(0)} ms
                  </td>
                </tr>
              ))}
              {!report && (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-400">
                    No evaluation report yet. Click <span className="font-semibold text-teal-700">Run Evaluation</span> above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Live Audit Log */}
      <section className="glass-panel rounded-3xl overflow-hidden">
        <div className="px-6 py-3.5 border-b border-white/70 bg-white/35 flex items-center gap-2">
          <ClipboardList className="h-4 w-4 text-teal-700" />
          <h3 className="text-sm font-bold text-slate-900">Recent Query Audit Log (SQLite)</h3>
        </div>
        <div className="overflow-x-auto max-h-72 overflow-y-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="sticky top-0 bg-white/80 backdrop-blur-md">
              <tr className="text-[10.5px] uppercase text-slate-500 border-b border-slate-200/70">
                <th className="py-2 px-4">Query ID</th>
                <th className="py-2 px-3">Question</th>
                <th className="py-2 px-3">Status</th>
                <th className="py-2 px-3 text-right">Conf.</th>
                <th className="py-2 px-4 text-right">Total ms</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/60">
              {logs.map((l) => (
                <tr key={l.query_id} className="hover:bg-white/55">
                  <td className="py-2.5 px-4 font-mono text-[10.5px] text-slate-500">{l.query_id}</td>
                  <td className="py-2.5 px-3 text-slate-800 max-w-[380px] truncate">{l.question}</td>
                  <td className="py-2.5 px-3">
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                      {l.emergency_triggered && <ShieldAlert className="h-3 w-3 text-rose-600" />}
                      {l.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono">{(l.confidence * 100).toFixed(0)}%</td>
                  <td className="py-2.5 px-4 text-right font-mono text-slate-500">{l.total_ms.toFixed(0)}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-8 text-center text-slate-400">
                    Queries will appear here automatically as you chat or run evaluations.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

function KpiCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string
  value: string
  sub: string
  accent: string
}) {
  return (
    <div className="glass-subtle rounded-2xl p-4">
      <div className="text-[10.5px] font-bold uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`text-2xl font-extrabold font-mono mt-1 ${accent}`}>{value}</div>
      <div className="text-[10.5px] text-slate-500 truncate mt-0.5">{sub}</div>
    </div>
  )
}
