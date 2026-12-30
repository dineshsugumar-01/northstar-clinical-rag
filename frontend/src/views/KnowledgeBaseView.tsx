import {
  CheckCircle2,
  Eye,
  FileCode2,
  FileText,
  RefreshCw,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { ChunkPreview, DocumentInfo } from '../types'

const PIPELINE_STEPS = ['Load', 'Clean & Table Parse', 'Chunk', 'Embed (BGE)', 'Index (Chroma + BM25)']

interface KnowledgeBaseViewProps {
  onDocsChanged: () => void
}

export function KnowledgeBaseView({ onDocsChanged }: KnowledgeBaseViewProps) {
  const [docs, setDocs] = useState<DocumentInfo[]>([])
  const [totalChunks, setTotalChunks] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [activeStep, setActiveStep] = useState(-1)
  const [notice, setNotice] = useState<string | null>(null)
  const [previewDoc, setPreviewDoc] = useState<{ doc: DocumentInfo; chunks: ChunkPreview[] } | null>(null)
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const load = async () => {
    const res = await api.documents()
    setDocs(res.documents)
    setTotalChunks(res.total_chunks)
  }

  useEffect(() => {
    load().catch(() => {})
  }, [])

  const handleUpload = async (file: File) => {
    setUploading(true)
    setNotice(null)
    setActiveStep(0)
    const timer = window.setInterval(() => {
      setActiveStep((s) => (s < PIPELINE_STEPS.length - 2 ? s + 1 : s))
    }, 350)
    try {
      const res = await api.uploadDocument(file)
      window.clearInterval(timer)
      setActiveStep(PIPELINE_STEPS.length - 1)
      setNotice(`Indexed ${String(res.source ?? file.name)} (${String(res.chunk_count ?? '')} chunks).`)
      await load()
      onDocsChanged()
    } catch (e) {
      window.clearInterval(timer)
      setActiveStep(-1)
      setNotice(`Upload failed: ${e instanceof Error ? e.message : String(e)}`)
    } finally {
      setUploading(false)
    }
  }

  const handleReindex = async () => {
    setUploading(true)
    setNotice(null)
    try {
      const res = await api.reindex(undefined, undefined, true)
      setNotice(`Re-indexed corpus successfully (${res.total_chunks} total chunks).`)
      await load()
      onDocsChanged()
    } catch (e) {
      setNotice(`Re-index failed: ${e instanceof Error ? e.message : String(e)}`)
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async (docId: string) => {
    if (!window.confirm(`Remove ${docId} from ChromaDB and BM25?`)) return
    await api.deleteDocument(docId)
    setNotice(`Removed ${docId}.`)
    await load()
    onDocsChanged()
  }

  const openPreview = async (doc: DocumentInfo) => {
    const res = await api.docChunks(doc.doc_id)
    setPreviewDoc({ doc, chunks: res.chunks })
  }

  return (
    <div className="space-y-4">
      {/* Upload Card */}
      <section className="glass-panel rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Knowledge Base & Ingestion Pipeline</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Multi-format loaders (PDF · DOCX · MD · TXT) with SHA-256 deduplication and page-level metadata
            </p>
          </div>
          <button
            onClick={handleReindex}
            disabled={uploading}
            className="flex items-center gap-1.5 rounded-xl bg-white/80 hover:bg-white border border-slate-200/80 px-3.5 py-2 text-xs font-semibold text-slate-700 transition shadow-sm"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${uploading ? 'animate-spin text-teal-600' : ''}`} />
            Force Re-index All
          </button>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            const f = e.dataTransfer.files?.[0]
            if (f) handleUpload(f)
          }}
          onClick={() => fileRef.current?.click()}
          className={`cursor-pointer rounded-2xl border-2 border-dashed p-7 text-center transition-all ${
            dragOver
              ? 'border-teal-500 bg-teal-50/70'
              : 'border-slate-300/70 bg-white/45 hover:bg-white/75 hover:border-teal-400'
          }`}
        >
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.md,.txt"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) handleUpload(f)
              e.target.value = ''
            }}
          />
          <div className="mx-auto h-11 w-11 rounded-2xl bg-teal-100/80 flex items-center justify-center mb-2.5">
            <UploadCloud className="h-6 w-6 text-teal-700" />
          </div>
          <p className="text-sm font-semibold text-slate-800">
            Drop a medical education file or click to upload
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Supports <span className="font-mono">.pdf</span>, <span className="font-mono">.docx</span>,{' '}
            <span className="font-mono">.md</span>, and <span className="font-mono">.txt</span>
          </p>
        </div>

        {/* Ingestion Pipeline Stepper */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 mt-4">
          {PIPELINE_STEPS.map((label, idx) => {
            const done = activeStep >= idx && activeStep !== -1
            return (
              <div
                key={label}
                className={`rounded-xl px-3 py-2 border text-center text-[11px] font-semibold transition ${
                  done
                    ? 'bg-teal-50/90 border-teal-300 text-teal-800'
                    : 'bg-white/55 border-white/80 text-slate-500'
                }`}
              >
                <span className="font-mono mr-1">{idx + 1}.</span>
                {label}
              </div>
            )
          })}
        </div>

        {notice && (
          <div className="mt-3 rounded-xl bg-teal-50/90 border border-teal-200 px-3.5 py-2 text-xs text-teal-800 flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{notice}</span>
          </div>
        )}
      </section>

      {/* Indexed Corpus Table */}
      <section className="glass-panel rounded-3xl overflow-hidden">
        <div className="px-6 py-4 border-b border-white/70 flex items-center justify-between bg-white/35">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Indexed Documents ({docs.length})</h3>
            <p className="text-[11px] text-slate-500">
              {totalChunks} total vector chunks stored in ChromaDB + BM25 lexical index
            </p>
          </div>
          <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[10.5px] font-semibold text-emerald-700">
            Eval Set Isolated (No Leakage)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="text-[11px] uppercase tracking-wider text-slate-500 border-b border-white/70 bg-white/25">
                <th className="py-3 px-5 font-semibold">Document ID</th>
                <th className="py-3 px-4 font-semibold">Source File</th>
                <th className="py-3 px-4 font-semibold">Format</th>
                <th className="py-3 px-4 font-semibold">Category</th>
                <th className="py-3 px-4 font-semibold text-right">Pages</th>
                <th className="py-3 px-4 font-semibold text-right">Chunks</th>
                <th className="py-3 px-4 font-semibold">SHA-256</th>
                <th className="py-3 px-5 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/60 text-xs">
              {docs.map((d) => (
                <tr key={d.doc_id} className="hover:bg-white/55 transition">
                  <td className="py-3.5 px-5 font-mono font-bold text-teal-700">{d.doc_id}</td>
                  <td className="py-3.5 px-4 text-slate-800 font-medium">
                    <div className="flex items-center gap-2">
                      {d.file_type === 'md' || d.file_type === 'txt' ? (
                        <FileCode2 className="h-4 w-4 text-sky-600 shrink-0" />
                      ) : (
                        <FileText className="h-4 w-4 text-teal-600 shrink-0" />
                      )}
                      <span className="truncate max-w-[260px]">{d.source}</span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[10.5px] uppercase text-slate-700 font-semibold">
                      {d.file_type}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className="rounded-full bg-sky-50 border border-sky-200/70 px-2.5 py-0.5 text-[10.5px] font-semibold text-sky-700">
                      {d.category}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-right font-mono text-slate-700">{d.page_count}</td>
                  <td className="py-3.5 px-4 text-right font-mono font-bold text-slate-900">{d.chunk_count}</td>
                  <td className="py-3.5 px-4 font-mono text-[10.5px] text-slate-400">
                    {d.content_hash.slice(0, 10)}…
                  </td>
                  <td className="py-3.5 px-5">
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        onClick={() => openPreview(d)}
                        className="p-1.5 rounded-lg bg-white/80 hover:bg-sky-50 text-sky-700 border border-white transition"
                        title="Preview chunks"
                      >
                        <Eye className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => handleDelete(d.doc_id)}
                        className="p-1.5 rounded-lg bg-white/80 hover:bg-rose-50 text-rose-600 border border-white transition"
                        title="Delete document"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {docs.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-slate-400 text-xs">
                    No documents indexed yet. Upload files above or click Force Re-index All.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Chunk Preview Modal */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 bg-slate-900/25 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel-strong rounded-3xl w-full max-w-3xl max-h-[82vh] flex flex-col overflow-hidden">
            <div className="px-6 py-4 border-b border-white/80 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  {previewDoc.doc.doc_id} — {previewDoc.chunks.length} Chunks
                </h3>
                <p className="text-[11px] text-slate-500">{previewDoc.doc.source}</p>
              </div>
              <button
                onClick={() => setPreviewDoc(null)}
                className="p-1.5 rounded-xl hover:bg-slate-100 text-slate-500"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3">
              {previewDoc.chunks.map((c) => (
                <div key={c.chunk_id} className="rounded-2xl bg-white/80 border border-white p-3.5">
                  <div className="flex items-center justify-between text-[10.5px] font-mono text-slate-500 mb-1.5">
                    <span className="font-bold text-teal-700">
                      {c.chunk_id} · p.{c.page}
                    </span>
                    <span>{c.char_count} chars</span>
                  </div>
                  <p className="text-[11px] font-semibold text-slate-600 mb-1">{c.section}</p>
                  <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap">{c.content}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
