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
      <div className="mx-auto max-w-[1440px] glass-panel-strong rounded-2xl px-4 py-2 flex items-center justify-between gap-2.5">
        {/* Brand */}
        <div className="flex items-center gap-2.5 shrink-0">
          <div className="relative h-9 w-9 rounded-xl bg-gradient-to-br from-teal-500 to-sky-600 flex items-center justify-center shadow-pill">
            <Activity className="h-4.5 w-4.5 text-white" strokeWidth={2.4} />
            <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 border-2 border-white" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <h1 className="text-sm font-bold tracking-tight text-slate-900 whitespace-nowrap">
                Northstar Clinical RAG
              </h1>
              <span className="hidden 2xl:inline-flex items-center rounded-full bg-amber-50/90 border border-amber-200/80 px-2 py-0.5 text-[9.5px] font-semibold uppercase tracking-wide text-amber-700 whitespace-nowrap">
                Edu Demo
              </span>
            </div>
            <p className="hidden sm:block text-[10.5px] text-slate-500 whitespace-nowrap">
              Grounded Medical Workbench · Not Medical Advice
            </p>
          </div>
        </div>

        {/* Navigation Segmented Glass Pills */}
        <nav className="flex items-center gap-1 rounded-xl bg-slate-100/70 p-1 border border-white/80 shrink-0">
          {TABS.map(({ key, label, icon: Icon }) => {
            const active = activeTab === key
            return (
              <button
                key={key}
                onClick={() => onTabChange(key)}
                className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11.5px] font-semibold whitespace-nowrap transition-all duration-150 ${
                  active
                    ? 'bg-white text-teal-700 shadow-sm border border-teal-100/80'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-white/50'
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="hidden lg:inline">{label}</span>
              </button>
            )
          })}
        </nav>

        {/* Live System Status Pills */}
        <div className="hidden xl:flex items-center gap-1.5 text-[10.5px] font-medium shrink-0">
          <div className="flex items-center gap-1 rounded-full bg-white/75 border border-white px-2.5 py-1 text-slate-700 shadow-sm whitespace-nowrap">
            <Database className="h-3 w-3 text-teal-600" />
            <span className="font-mono">
              {health ? `${health.chunks_indexed} chunks` : '…'}
            </span>
          </div>
          <div className="flex items-center gap-1.5 rounded-full bg-white/75 border border-white px-2.5 py-1 text-slate-700 shadow-sm whitespace-nowrap">
            <span
              className={`h-2 w-2 rounded-full shrink-0 ${
                health?.llm_model && health.llm_model !== 'offline' ? 'bg-emerald-500' : 'bg-amber-400'
              }`}
            />
            <span className="font-mono max-w-[100px] truncate">
              {health ? health.llm_model.split(':')[0] : '…'}
            </span>
          </div>
          <div className="hidden 2xl:flex items-center gap-1 rounded-full bg-emerald-50/85 border border-emerald-200/70 px-2.5 py-1 text-emerald-700 whitespace-nowrap">
            <ShieldCheck className="h-3 w-3" />
            <span>Guardrails On</span>
          </div>
        </div>
      </div>
    </header>
  )
}
