import {
  ArrowRight,
  Cpu,
  Database,
  FileStack,
  Layers,
  MessageSquare,
  SearchCheck,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import type { HealthInfo } from '../types'

interface ArchitectureViewProps {
  health: HealthInfo | null
}

const STAGES = [
  { icon: FileStack, title: '1. Multi-Format Load', desc: 'PyMuPDF (PDF), python-docx (DOCX tables → MD), Text/MD loaders with SHA-256 dedup & metadata.' },
  { icon: Layers, title: '2. Structure Chunking', desc: 'RecursiveCharacterTextSplitter (512 chars / 100 overlap) with deterministic chunk IDs & page numbers.' },
  { icon: Database, title: '3. Embed & Index', desc: 'Hugging Face BAAI/bge-base-en-v1.5 (768-dim) → Persistent ChromaDB cosine store + BM25 lexical index.' },
  { icon: SearchCheck, title: '4. Hybrid Retrieval', desc: 'Dense semantic + BM25 sparse search fused via Reciprocal Rank Fusion (RRF) with metadata filters.' },
  { icon: Sparkles, title: '5. Cross-Encoder Rerank', desc: 'ms-marco-MiniLM-L-6-v2 rescores top-15 candidates into top-5 high-precision evidence chunks.' },
  { icon: ShieldCheck, title: '6. Safety & Threshold Gate', desc: 'Emergency triage detector, injection guard, dosing/diagnosis refusal, and relevance gate (τ).' },
  { icon: MessageSquare, title: '7. Grounded LCEL Gen', desc: 'LangChain prompt contract → local Ollama qwen2.5:7b streaming with inline [DOC_ID, p.PAGE] verification.' },
]

export function ArchitectureView({ health }: ArchitectureViewProps) {
  return (
    <div className="space-y-4">
      <section className="glass-panel rounded-3xl p-6">
        <h2 className="text-lg font-bold text-slate-900">Production RAG Execution Pipeline (Task 6)</h2>
        <p className="text-xs text-slate-500 mt-0.5 mb-6">
          End-to-end LangChain LCEL architecture powering Northstar Clinical RAG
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

      {/* Active Stack Specs */}
      <div className="grid md:grid-cols-2 gap-4">
        <section className="glass-panel rounded-3xl p-6 space-y-3">
          <div className="flex items-center gap-2">
            <Cpu className="h-4.5 w-4.5 text-teal-700" />
            <h3 className="text-sm font-bold text-slate-900">Active Models & Infrastructure</h3>
          </div>
          <div className="space-y-2 text-xs">
            {[
              ['LLM Generator', health?.llm_model ?? 'ollama:qwen2.5:7b'],
              ['Embedding Model', health?.embedding_model ?? 'BAAI/bge-base-en-v1.5'],
              ['Cross-Encoder Reranker', health?.reranker_model ?? 'cross-encoder/ms-marco-MiniLM-L-6-v2'],
              ['Primary Vector DB', `${health?.vector_store ?? 'chroma'} (persistent cosine HNSW)`],
              ['Lexical Index', 'BM25Okapi (exact IDs: NSH-C002, eGFR, uACR)'],
              ['Chunking Default', `${health?.defaults.chunk_size ?? 512} chars / ${health?.defaults.chunk_overlap ?? 100} overlap`],
              ['Audit Log', 'SQLite trace + feedback store'],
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
                  <td className="py-2 font-semibold">Hallucination control</td>
                  <td className="py-2 text-teal-700 font-medium">Threshold gate + refuse</td>
                  <td className="py-2">Harder to guarantee</td>
                </tr>
                <tr>
                  <td className="py-2 font-semibold">Data leakage check</td>
                  <td className="py-2 text-teal-700 font-medium">Eval set isolated</td>
                  <td className="py-2">Risk of memorizing Q&A</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  )
}
