import {
  Activity,
  BookOpen,
  ClipboardCheck,
  Database,
  FlaskConical,
  MessageSquareHeart,
  ShieldCheck,
  Workflow,
} from 'lucide-react'
import type { HealthInfo } from '../types'

export type TabKey = 'chat' | 'kb' | 'lab' | 'eval' | 'arch'

interface NavbarProps {
  activeTab: TabKey
  onTabChange: (tab: TabKey) => void
  health: HealthInfo | null
}

const TABS: { key: TabKey; label: string; icon: typeof MessageSquareHeart }[] = [
  { key: 'chat', label: 'Clinical Q&A', icon: MessageSquareHeart },
  { key: 'kb', label: 'Knowledge Base', icon: BookOpen },
  { key: 'lab', label: 'Chunking Lab', icon: FlaskConical },
  { key: 'eval', label: 'Evaluation', icon: ClipboardCheck },
  { key: 'arch', label: 'Architecture', icon: Workflow },
]

export function Navbar({ activeTab, onTabChange, health }: NavbarProps) {
  return (
    <header className="sticky top-0 z-30 px-4 pt-3 pb-2">
      <div className="mx-auto max-w-[1440px] glass-panel-strong rounded-2xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="relative h-10 w-10 rounded-xl bg-gradient-to-br from-teal-500 to-sky-600 flex items-center justify-center shadow-pill">
            <Activity className="h-5 w-5 text-white" strokeWidth={2.4} />
            <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full bg-emerald-400 border-2 border-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-[15px] font-bold tracking-tight text-slate-900">
                Northstar Clinical RAG
              </h1>
              <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-amber-50/90 border border-amber-200/80 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700">
                Educational Demo
              </span>
            </div>
            <p className="text-[11px] text-slate-500">
              Grounded Medical Knowledge Workbench · Not Medical Advice
            </p>
          </div>
        </div>

        {/* Navigation Segmented Glass Pills */}
        <nav className="flex items-center gap-1 rounded-xl bg-slate-100/70 p-1 border border-white/80">
          {TABS.map(({ key, label, icon: Icon }) => {
            const active = activeTab === key
            return (
              <button
                key={key}
                onClick={() => onTabChange(key)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all duration-150 ${
                  active
                    ? 'bg-white text-teal-700 shadow-sm border border-teal-100/80'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-white/50'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span className="hidden md:inline">{label}</span>
              </button>
            )
          })}
        </nav>

        {/* Live System Status Pills */}
        <div className="hidden xl:flex items-center gap-2 text-[11px] font-medium">
          <div className="flex items-center gap-1.5 rounded-full bg-white/75 border border-white px-2.5 py-1 text-slate-700 shadow-sm">
            <Database className="h-3 w-3 text-teal-600" />
            <span className="font-mono">
              {health ? `${health.chunks_indexed} chunks` : 'loading…'}
            </span>
          </div>
          <div className="flex items-center gap-1.5 rounded-full bg-white/75 border border-white px-2.5 py-1 text-slate-700 shadow-sm">
            <span
              className={`h-2 w-2 rounded-full ${
                health?.ollama_reachable ? 'bg-emerald-500' : 'bg-amber-400'
              }`}
            />
            <span className="font-mono max-w-[130px] truncate">
              {health ? health.llm_model : 'checking…'}
            </span>
          </div>
          <div className="flex items-center gap-1 rounded-full bg-emerald-50/85 border border-emerald-200/70 px-2.5 py-1 text-emerald-700">
            <ShieldCheck className="h-3 w-3" />
            <span>Guardrails On</span>
          </div>
        </div>
      </div>
    </header>
  )
}
