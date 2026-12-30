import { CheckCircle2, Clock, FileText, GitFork, Layers, ShieldAlert, Sparkles, Wand2, X } from 'lucide-react'
import type { JudgeVerdict, LatencyBreakdown, ProviderAttempt, QueryRewriteInfo, RetrievedChunk } from '../types'

interface EvidenceDrawerProps {
  chunks: RetrievedChunk[]
  highlightedDoc: { docId: string; page?: number | null } | null
  latency: LatencyBreakdown | null
  modelInfo: Record<string, string> | null
  fallbackChain?: ProviderAttempt[]
  queryRewrite?: QueryRewriteInfo | null
  judgeVerdict?: JudgeVerdict | null
  open: boolean
  onClose: () => void
}

function scoreColor(score: number) {
  if (score >= 0.7) return 'bg-emerald-500'
  if (score >= 0.45) return 'bg-teal-500'
  if (score >= 0.15) return 'bg-amber-400'
  return 'bg-rose-400'
}

export function EvidenceDrawer({
  chunks,
  highlightedDoc,
  latency,
  modelInfo,
  fallbackChain,
  queryRewrite,
  judgeVerdict,
  open,
  onClose,
}: EvidenceDrawerProps) {
  if (!open) return null

  return (
    <aside className="w-full lg:w-[380px] xl:w-[410px] shrink-0 glass-panel rounded-3xl flex flex-col max-h-[calc(100vh-112px)] overflow-hidden">
      {/* Header */}
      <div className="px-4 py-3.5 border-b border-white/70 flex items-center justify-between bg-white/40">
        <div className="flex items-center gap-2">
          <div className="h-7 w-7 rounded-lg bg-sky-100/90 flex items-center justify-center">
            <Layers className="h-4 w-4 text-sky-700" />
          </div>
          <div>
            <h3 className="text-xs font-bold text-slate-900">Source Evidence & AI Trace</h3>
            <p className="text-[10.5px] text-slate-500">
              {chunks.length} retrieved passage{chunks.length === 1 ? '' : 's'}
            </p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-1.5 rounded-lg hover:bg-white/70 text-slate-500 hover:text-slate-800 transition"
          aria-label="Close evidence panel"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Latency & AI Routing Trace */}
      {latency && (
        <div className="px-4 py-2.5 border-b border-white/60 bg-white/30 space-y-2">
          <div className="flex items-center justify-between text-[10.5px]">
            <span className="flex items-center gap-1 font-semibold text-slate-600">
              <Clock className="h-3 w-3 text-teal-600" /> End-to-End Latency
            </span>
            <span className="font-mono font-semibold text-slate-800">
              {latency.total_ms.toFixed(0)} ms
            </span>
          </div>
          <div className="grid grid-cols-5 gap-1 text-[9.5px] font-mono text-slate-600">
            <div className="rounded-lg bg-white/65 border border-white px-1 py-1 text-center">
              <div className="text-slate-400">Rwrt</div>
              <div className="font-semibold text-slate-800">{(latency.rewrite_ms || 0).toFixed(0)}</div>
            </div>
            <div className="rounded-lg bg-white/65 border border-white px-1 py-1 text-center">
              <div className="text-slate-400">Retr</div>
              <div className="font-semibold text-slate-800">{latency.retrieve_ms.toFixed(0)}</div>
            </div>
            <div className="rounded-lg bg-white/65 border border-white px-1 py-1 text-center">
              <div className="text-slate-400">Rank</div>
              <div className="font-semibold text-slate-800">{latency.rerank_ms.toFixed(0)}</div>
            </div>
            <div className="rounded-lg bg-white/65 border border-white px-1 py-1 text-center">
              <div className="text-slate-400">Gen</div>
              <div className="font-semibold text-slate-800">{latency.generate_ms.toFixed(0)}</div>
            </div>
            <div className="rounded-lg bg-white/65 border border-white px-1 py-1 text-center">
              <div className="text-slate-400">Judg</div>
              <div className="font-semibold text-slate-800">{(latency.judge_ms || 0).toFixed(0)}</div>
            </div>
          </div>

          {queryRewrite?.enabled && queryRewrite.rewritten_query && (
            <div className="rounded-xl bg-sky-50/80 border border-sky-200/70 px-2.5 py-1.5 text-[10.5px]">
              <div className="flex items-center justify-between font-semibold text-sky-800">
                <span className="flex items-center gap-1"><Wand2 className="h-3 w-3" /> Query Rewrite</span>
                <span className="font-mono text-[9.5px] uppercase">{queryRewrite.provider ?? 'fallback'}</span>
              </div>
              <p className="text-slate-600 mt-0.5 line-clamp-2">{queryRewrite.rewritten_query}</p>
            </div>
          )}

          {judgeVerdict?.enabled && (
            <div
              className={`rounded-xl border px-2.5 py-1.5 text-[10.5px] ${
                judgeVerdict.supported === false
                  ? 'bg-rose-50/85 border-rose-200 text-rose-800'
                  : 'bg-emerald-50/85 border-emerald-200 text-emerald-800'
              }`}
            >
              <div className="flex items-center justify-between font-semibold">
                <span className="flex items-center gap-1">
                  {judgeVerdict.supported === false ? (
                    <ShieldAlert className="h-3 w-3" />
                  ) : (
                    <CheckCircle2 className="h-3 w-3" />
                  )}
                  Safety Judge {judgeVerdict.score !== null && judgeVerdict.score !== undefined ? `(${Math.round(judgeVerdict.score * 100)}%)` : ''}
                </span>
                <span className="font-mono text-[9.5px] uppercase">{judgeVerdict.provider ?? 'n/a'}</span>
              </div>
              {judgeVerdict.reason && (
                <p className="text-slate-700 mt-0.5 line-clamp-2">{judgeVerdict.reason}</p>
              )}
            </div>
          )}

          {fallbackChain && fallbackChain.length > 0 && (
            <div className="space-y-1">
              <div className="flex items-center gap-1 text-[10px] font-semibold text-slate-500">
                <GitFork className="h-3 w-3 text-teal-600" /> Provider Failover Trace
              </div>
              <div className="flex flex-wrap gap-1">
                {fallbackChain.map((a, i) => (
                  <span
                    key={`${a.task}-${a.provider}-${i}`}
                    className={`rounded-md px-1.5 py-0.5 text-[9.5px] font-mono border ${
                      a.status === 'ok'
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                        : a.status === 'error'
                        ? 'bg-rose-50 border-rose-200 text-rose-700'
                        : 'bg-amber-50 border-amber-200 text-amber-700'
                    }`}
                    title={a.error ?? `${a.model} (${a.latency_ms}ms)`}
                  >
                    {a.task}:{a.provider} {a.status === 'ok' ? `${a.latency_ms.toFixed(0)}ms` : a.status}
                  </span>
                ))}
              </div>
            </div>
          )}

          {modelInfo && (
            <div className="flex flex-wrap gap-1 pt-0.5">
              <span className="inline-flex items-center gap-1 rounded-md bg-teal-50/90 border border-teal-200/60 px-1.5 py-0.5 text-[9.5px] font-mono text-teal-700">
                <Sparkles className="h-2.5 w-2.5" />
                {modelInfo.retrieval_mode}
              </span>
              <span className="rounded-md bg-sky-50/90 border border-sky-200/60 px-1.5 py-0.5 text-[9.5px] font-mono text-sky-700 truncate max-w-[200px]">
                {modelInfo.embedding}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Passages */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
        {chunks.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-6 py-12 text-slate-400">
            <FileText className="h-10 w-10 mb-2.5 opacity-40" />
            <p className="text-xs font-semibold text-slate-600">No evidence selected yet</p>
            <p className="text-[11px] mt-1">
              Ask a question or click an inline citation chip to inspect retrieved passages, hybrid scores, query rewrite, judge verdict, and failover trace.
            </p>
          </div>
        ) : (
          chunks.map((c) => {
            const isHighlighted =
              highlightedDoc &&
              c.doc_id.toUpperCase() === highlightedDoc.docId.toUpperCase() &&
              (!highlightedDoc.page || c.page === highlightedDoc.page)

            return (
              <div
                key={c.chunk_id}
                className={`rounded-2xl p-3 border transition-all ${
                  isHighlighted
                    ? 'bg-sky-50/90 border-sky-400/80 shadow-md ring-2 ring-sky-200/70'
                    : 'bg-white/70 border-white/90 hover:bg-white/85'
                }`}
              >
                <div className="flex items-start justify-between gap-2 mb-1.5">
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="inline-flex items-center justify-center h-4 w-4 rounded bg-slate-800 text-white text-[9px] font-mono font-bold">
                        {c.rank}
                      </span>
                      <span className="font-mono text-[11px] font-bold text-teal-700">
                        {c.doc_id}
                      </span>
                      <span className="rounded-md bg-sky-100/80 text-sky-800 px-1.5 py-0.5 text-[10px] font-mono font-semibold">
                        p.{c.page}
                      </span>
                      <span className="rounded-md bg-slate-100 text-slate-600 px-1.5 py-0.5 text-[9.5px] uppercase font-semibold">
                        {c.file_type}
                      </span>
                    </div>
                    <p className="text-[10.5px] text-slate-500 truncate mt-0.5">{c.section}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-[11px] font-mono font-bold text-slate-800">
                      {(c.normalized_score * 100).toFixed(0)}%
                    </div>
                    <div className="w-12 h-1.5 rounded-full bg-slate-200/80 overflow-hidden mt-0.5">
                      <div
                        className={`h-full rounded-full ${scoreColor(c.normalized_score)}`}
                        style={{ width: `${Math.min(100, Math.max(4, c.normalized_score * 100))}%` }}
                      />
                    </div>
                  </div>
                </div>

                <p className="text-[11.5px] leading-relaxed text-slate-700 whitespace-pre-wrap max-h-40 overflow-y-auto pr-1">
                  {c.content}
                </p>

                <div className="mt-2 pt-2 border-t border-slate-200/50 flex flex-wrap gap-1.5 font-mono text-[9.5px] text-slate-500">
                  {c.dense_score !== null && (
                    <span className="rounded bg-white/80 px-1.5 py-0.5 border border-slate-100">
                      dense {c.dense_score.toFixed(3)}
                    </span>
                  )}
                  {c.bm25_score !== null && (
                    <span className="rounded bg-white/80 px-1.5 py-0.5 border border-slate-100">
                      bm25 {c.bm25_score.toFixed(2)}
                    </span>
                  )}
                  {c.rerank_score !== null && (
                    <span className="rounded bg-teal-50/90 text-teal-700 px-1.5 py-0.5 border border-teal-100">
                      rerank {c.rerank_score.toFixed(2)}
                    </span>
                  )}
                </div>
              </div>
            )
          })
        )}
      </div>
    </aside>
  )
}
