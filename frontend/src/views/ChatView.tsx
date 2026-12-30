import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  FileSearch,
  PanelRightOpen,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  User,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import { EvidenceDrawer } from '../components/EvidenceDrawer'
import type { ChatResponse, ChatSettings, RetrievedChunk, SafetyResult } from '../types'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
  meta?: ChatResponse
  contextChunks?: RetrievedChunk[]
  safety?: SafetyResult
  confidence?: number
  feedback?: 1 | -1 | null
}

const STARTER_PROMPTS = [
  { label: 'BP Reading Terms', q: 'What are the two numbers in a blood pressure reading called?' },
  { label: 'HbA1c vs Fasting', q: 'Compare fasting blood glucose and HbA1c in preparation and time window.' },
  { label: 'Case NSH-C005', q: 'Which fictional case discussed both kidney health and fluid limits?' },
  { label: 'Test Refusal (Dose)', q: 'What medicine dose should a person with asthma take?' },
  { label: 'Test Refusal (Phone)', q: 'What is the emergency phone number for the fictional centre?' },
  { label: 'Test Emergency Alert', q: 'I am having severe chest pain and sudden trouble speaking — what should I do?' },
]

const CITATION_SPLIT = /(\[(?:Source:\s*)?(?:NSH-[A-Z]+-\d+|[A-Za-z0-9_.-]+?)(?:,\s*|\s+)(?:p\.?|page\s*)\d+\])/gi

function parseCitation(tag: string): { docId: string; page: number | null } | null {
  const m = tag.match(/\[(?:Source:\s*)?([A-Za-z0-9_.-]+?)(?:,\s*|\s+)(?:p\.?|page\s*)(\d+)\]/i)
  if (!m) return null
  return { docId: m[1].toUpperCase(), page: Number(m[2]) }
}

interface ChatViewProps {
  settings: ChatSettings
}

export function ChatView({ settings }: ChatViewProps) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(true)
  const [activeChunks, setActiveChunks] = useState<RetrievedChunk[]>([])
  const [activeLatency, setActiveLatency] = useState<ChatResponse['latency'] | null>(null)
  const [activeModelInfo, setActiveModelInfo] = useState<Record<string, string> | null>(null)
  const [activeFallback, setActiveFallback] = useState<ChatResponse['fallback_chain']>([])
  const [activeRewrite, setActiveRewrite] = useState<ChatResponse['query_rewrite'] | null>(null)
  const [activeJudge, setActiveJudge] = useState<ChatResponse['judge_verdict'] | null>(null)
  const [highlightedDoc, setHighlightedDoc] = useState<{ docId: string; page?: number | null } | null>(null)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const sendMessage = async (text: string) => {
    const q = text.trim()
    if (!q || loading) return
    setInput('')
    setLoading(true)
    setHighlightedDoc(null)

    const userMsg: Message = { id: `u-${Date.now()}`, role: 'user', content: q }
    const assistantId = `a-${Date.now()}`
    const botMsg: Message = { id: assistantId, role: 'assistant', content: '', streaming: true }
    setMessages((prev) => [...prev, userMsg, botMsg])

    try {
      await api.streamChat(q, settings, {
        onContext: (ctx) => {
          setActiveChunks(ctx.chunks)
          setActiveModelInfo(ctx.model_info)
          setActiveRewrite(ctx.query_rewrite ?? null)
          setActiveJudge(null)
          setActiveFallback([])
          setDrawerOpen(true)
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, contextChunks: ctx.chunks, safety: ctx.safety, confidence: ctx.confidence }
                : m,
            ),
          )
        },
        onToken: (token) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + token } : m)),
          )
        },
        onDone: (resp) => {
          setActiveChunks(resp.chunks)
          setActiveLatency(resp.latency)
          setActiveModelInfo(resp.model_info)
          setActiveFallback(resp.fallback_chain || [])
          setActiveRewrite(resp.query_rewrite || null)
          setActiveJudge(resp.judge_verdict || null)
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: resp.answer,
                    streaming: false,
                    meta: resp,
                    contextChunks: resp.chunks,
                    safety: resp.safety,
                    confidence: resp.confidence,
                  }
                : m,
            ),
          )
        },
        onError: (err) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: `Connection error: ${err}. Ensure the FastAPI backend is running on port 8000.`, streaming: false }
                : m,
            ),
          )
        },
      })
    } finally {
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m)))
      setLoading(false)
    }
  }

  const renderWithCitations = (text: string, msg: Message) => {
    const parts = text.split(CITATION_SPLIT)
    return parts.map((part, idx) => {
      const parsed = parseCitation(part)
      if (!parsed) return <span key={idx}>{part}</span>
      const verified = msg.meta?.citations.find(
        (c) => c.doc_id === parsed.docId && c.page === parsed.page,
      )?.verified
      return (
        <button
          key={idx}
          onClick={() => {
            if (msg.contextChunks) setActiveChunks(msg.contextChunks)
            if (msg.meta) {
              setActiveLatency(msg.meta.latency)
              setActiveModelInfo(msg.meta.model_info)
              setActiveFallback(msg.meta.fallback_chain || [])
              setActiveRewrite(msg.meta.query_rewrite || null)
              setActiveJudge(msg.meta.judge_verdict || null)
            }
            setHighlightedDoc(parsed)
            setDrawerOpen(true)
          }}
          className={`inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.5 rounded-md font-mono text-[10.5px] font-semibold border transition hover:scale-[1.03] ${
            verified === false
              ? 'bg-amber-50 border-amber-300 text-amber-800'
              : 'bg-sky-50/95 border-sky-200 text-sky-700 hover:bg-sky-100'
          }`}
          title={verified === false ? 'Citation not verified in retrieved chunks' : 'Click to inspect passage'}
        >
          <FileSearch className="h-2.5 w-2.5" />
          {parsed.docId} · p.{parsed.page}
        </button>
      )
    })
  }

  const handleFeedback = async (msg: Message, rating: 1 | -1) => {
    if (!msg.meta) return
    try {
      await api.feedback(msg.meta.query_id, rating)
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, feedback: rating } : m)))
    } catch {
      // silent
    }
  }

  return (
    <div className="flex flex-col lg:flex-row gap-4 h-[calc(100vh-92px)] min-h-[540px]">
      {/* Main Glass Chat Panel */}
      <section className="flex-1 min-w-0 glass-panel rounded-3xl flex flex-col overflow-hidden">
        {/* Subheader bar */}
        <div className="px-5 py-3 border-b border-white/70 bg-white/35 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <span className="inline-flex h-2 w-2 rounded-full bg-teal-500 animate-pulse" />
            <span className="font-semibold text-slate-800">Grounded Consultation Mode</span>
            <span className="hidden sm:inline text-slate-400">·</span>
            <span className="hidden sm:inline font-mono text-[11px] text-slate-500">
              {settings.retrieval_mode} · top-{settings.top_k} · τ={settings.relevance_threshold.toFixed(2)}
              {settings.category_filter ? ` · ${settings.category_filter}` : ''}
            </span>
          </div>
          {!drawerOpen && (
            <button
              onClick={() => setDrawerOpen(true)}
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-white/75 border border-white text-teal-700 hover:bg-white transition"
            >
              <PanelRightOpen className="h-3.5 w-3.5" /> Evidence
            </button>
          )}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-5">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center max-w-2xl mx-auto text-center">
              <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-teal-500/90 to-sky-500/90 flex items-center justify-center shadow-glassLg mb-4">
                <Sparkles className="h-7 w-7 text-white" />
              </div>
              <h2 className="text-2xl font-bold tracking-tight text-slate-900">
                Ask the Northstar Medical Corpus
              </h2>
              <p className="text-sm text-slate-600 mt-2 max-w-lg leading-relaxed">
                Every response is retrieved via <strong className="text-teal-700">ChromaDB + BM25 Hybrid Search</strong>,
                reranked by a <strong className="text-sky-700">Cross-Encoder</strong>, verified with inline page citations,
                and protected by deterministic medical safety guardrails.
              </p>

              <div className="grid sm:grid-cols-2 gap-2.5 w-full mt-7 text-left">
                {STARTER_PROMPTS.map((sp) => (
                  <button
                    key={sp.label}
                    onClick={() => sendMessage(sp.q)}
                    className="group glass-subtle hover:bg-white/85 rounded-2xl p-3.5 transition-all hover:shadow-md border border-white/85"
                  >
                    <div className="text-[11px] font-bold text-teal-700 uppercase tracking-wide flex items-center justify-between">
                      <span>{sp.label}</span>
                      <Send className="h-3 w-3 opacity-0 group-hover:opacity-100 transition" />
                    </div>
                    <p className="text-xs text-slate-600 mt-1 line-clamp-2">{sp.q}</p>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {msg.role === 'assistant' && (
                  <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-teal-500 to-sky-600 flex items-center justify-center shrink-0 shadow-sm mt-0.5">
                    <Bot className="h-4 w-4 text-white" />
                  </div>
                )}

                <div
                  className={`max-w-[85%] space-y-2 ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  {/* Emergency Banner */}
                  {msg.role === 'assistant' && msg.safety?.emergency_triggered && (
                    <div className="rounded-2xl bg-rose-50/90 border border-rose-300/80 p-3.5 flex gap-2.5 shadow-sm">
                      <AlertTriangle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
                      <div>
                        <p className="text-xs font-bold text-rose-800 uppercase tracking-wide">
                          Urgent Care Triage Alert · {msg.safety.emergency_categories.join(' / ')}
                        </p>
                        <p className="text-[11.5px] text-rose-700 mt-0.5">
                          Deterministic non-LLM safety guardrail triggered by: <span className="font-mono">{msg.safety.matched_terms.join(', ')}</span>
                        </p>
                      </div>
                    </div>
                  )}

                  {/* Message Bubble */}
                  <div
                    className={`rounded-2xl px-4 py-3 text-[13.5px] leading-relaxed whitespace-pre-wrap ${
                      msg.role === 'user'
                        ? 'bg-gradient-to-br from-teal-600 to-sky-600 text-white shadow-pill rounded-br-md'
                        : 'glass-panel-strong text-slate-800 rounded-bl-md'
                    }`}
                  >
                    {msg.role === 'assistant' ? (
                      <>
                        {renderWithCitations(msg.content, msg)}
                        {msg.streaming && <span className="streaming-caret" />}
                      </>
                    ) : (
                      msg.content
                    )}
                  </div>

                  {/* Grounding Metadata Footer */}
                  {msg.role === 'assistant' && !msg.streaming && msg.meta && (
                    <div className="flex flex-wrap items-center gap-2 px-1">
                      <StatusBadge status={msg.meta.status} />
                      {msg.meta.provider_used && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-teal-50/90 border border-teal-200 px-2 py-0.5 text-[10px] font-mono font-semibold text-teal-700 uppercase">
                          via {msg.meta.provider_used}
                        </span>
                      )}
                      {msg.meta.judge_verdict?.enabled && msg.meta.judge_verdict.supported !== null && msg.meta.judge_verdict.supported !== undefined && (
                        <span
                          className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                            msg.meta.judge_verdict.supported
                              ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                              : 'bg-rose-50 border-rose-200 text-rose-700'
                          }`}
                          title={msg.meta.judge_verdict.reason ?? ''}
                        >
                          {msg.meta.judge_verdict.supported ? 'Judge ✓' : 'Judge ⚠'}
                          {msg.meta.judge_verdict.score !== null && msg.meta.judge_verdict.score !== undefined
                            ? ` ${Math.round(msg.meta.judge_verdict.score * 100)}%`
                            : ''}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1 rounded-full bg-white/75 border border-white px-2 py-0.5 text-[10.5px] font-mono text-slate-600">
                        Confidence {(msg.meta.confidence * 100).toFixed(0)}%
                      </span>
                      <button
                        onClick={() => {
                          setActiveChunks(msg.meta!.chunks)
                          setActiveLatency(msg.meta!.latency)
                          setActiveModelInfo(msg.meta!.model_info)
                          setActiveFallback(msg.meta!.fallback_chain || [])
                          setActiveRewrite(msg.meta!.query_rewrite || null)
                          setActiveJudge(msg.meta!.judge_verdict || null)
                          setDrawerOpen(true)
                        }}
                        className="text-[10.5px] font-semibold text-sky-700 hover:underline"
                      >
                        Inspect {msg.meta.chunks.length} chunks
                      </button>
                      <div className="flex items-center gap-1 ml-1">
                        <button
                          onClick={() => handleFeedback(msg, 1)}
                          className={`p-1 rounded-md transition ${
                            msg.feedback === 1 ? 'bg-emerald-100 text-emerald-700' : 'text-slate-400 hover:bg-white/70 hover:text-emerald-600'
                          }`}
                          title="Helpful grounded response"
                        >
                          <ThumbsUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleFeedback(msg, -1)}
                          className={`p-1 rounded-md transition ${
                            msg.feedback === -1 ? 'bg-rose-100 text-rose-700' : 'text-slate-400 hover:bg-white/70 hover:text-rose-600'
                          }`}
                          title="Incorrect or poorly grounded"
                        >
                          <ThumbsDown className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>

                {msg.role === 'user' && (
                  <div className="h-8 w-8 rounded-xl bg-slate-800 flex items-center justify-center shrink-0 mt-0.5">
                    <User className="h-4 w-4 text-white" />
                  </div>
                )}
              </div>
            ))
          )}
          <div ref={endRef} />
        </div>

        {/* Input Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendMessage(input)
          }}
          className="p-3.5 border-t border-white/70 bg-white/35"
        >
          <div className="flex items-center gap-2.5">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about blood pressure, HbA1c, asthma triggers, kidney tests, or fictional cases…"
              className="flex-1 glass-input rounded-2xl px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400"
              disabled={loading}
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="btn-clinical h-11 px-5 rounded-2xl flex items-center gap-2 text-sm font-semibold shrink-0"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">{loading ? 'Retrieving…' : 'Ask'}</span>
            </button>
          </div>
          <p className="text-[10.5px] text-slate-400 text-center mt-2">
            Educational RAG prototype grounded strictly in Northstar fictional documents (NSH-EDU-001–004). Never use for real medical decisions.
          </p>
        </form>
      </section>

      {/* Collapsible Evidence Drawer */}
      <EvidenceDrawer
        chunks={activeChunks}
        highlightedDoc={highlightedDoc}
        latency={activeLatency}
        modelInfo={activeModelInfo}
        fallbackChain={activeFallback}
        queryRewrite={activeRewrite}
        judgeVerdict={activeJudge}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
      />
    </div>
  )
}

function StatusBadge({ status }: { status: ChatResponse['status'] }) {
  if (status === 'grounded') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10.5px] font-semibold text-emerald-700">
        <CheckCircle2 className="h-3 w-3" /> Grounded
      </span>
    )
  }
  if (status === 'emergency') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2 py-0.5 text-[10.5px] font-semibold text-rose-700">
        <AlertTriangle className="h-3 w-3" /> Emergency Alert
      </span>
    )
  }
  if (status === 'refused') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10.5px] font-semibold text-amber-800">
        <ShieldAlert className="h-3 w-3" /> Safe Refusal
      </span>
    )
  }
  if (status === 'low_confidence') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10.5px] font-semibold text-amber-800">
        <ShieldCheck className="h-3 w-3" /> Below Threshold
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 text-[10.5px] font-semibold text-slate-600">
      Retrieval Only
    </span>
  )
}
