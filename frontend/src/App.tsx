import { useEffect, useState } from 'react'
import { api } from './api/client'
import { Navbar, type TabKey } from './components/Navbar'
import type { ChatSettings, HealthInfo } from './types'
import { ArchitectureView } from './views/ArchitectureView'
import { ChatView } from './views/ChatView'
import { EvalView } from './views/EvalView'
import { KnowledgeBaseView } from './views/KnowledgeBaseView'
import { LabView } from './views/LabView'

const DEFAULT_SETTINGS: ChatSettings = {
  top_k: 5,
  dense_weight: 0.6,
  bm25_weight: 0.4,
  use_reranker: true,
  relevance_threshold: 0.15,
  retrieval_mode: 'hybrid',
  category_filter: '',
  doc_id_filter: '',
  preferred_provider: 'auto',
  enable_query_rewrite: true,
  enable_safety_judge: true,
}

export default function App() {
  const [tab, setTab] = useState<TabKey>('chat')
  const [health, setHealth] = useState<HealthInfo | null>(null)
  const [settings, setSettings] = useState<ChatSettings>(DEFAULT_SETTINGS)

  const fetchHealth = async () => {
    try {
      const h = await api.health()
      setHealth(h)
    } catch {
      // backend may still be starting
    }
  }

  useEffect(() => {
    fetchHealth()
    const id = window.setInterval(fetchHealth, 15000)
    return () => window.clearInterval(id)
  }, [])

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar activeTab={tab} onTabChange={setTab} health={health} />
      <main className="flex-1 mx-auto w-full max-w-[1440px] px-4 pb-5 pt-2">
        {tab === 'chat' && <ChatView settings={settings} />}
        {tab === 'kb' && <KnowledgeBaseView onDocsChanged={fetchHealth} />}
        {tab === 'lab' && <LabView settings={settings} onChangeSettings={setSettings} />}
        {tab === 'eval' && <EvalView settings={settings} />}
        {tab === 'arch' && <ArchitectureView health={health} />}
      </main>
    </div>
  )
}
