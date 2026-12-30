import type {
  AuditLogRow,
  ChatResponse,
  ChatSettings,
  ChunkPresetResult,
  ChunkPreview,
  DocumentInfo,
  EvalReport,
  HealthInfo,
  ProviderStatus,
  QueryRewriteInfo,
  RetrievedChunk,
  SafetyResult,
} from '../types'

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `Request failed with ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => jsonFetch<HealthInfo>('/api/health'),

  providers: () =>
    jsonFetch<{
      providers: ProviderStatus[]
      routes: { generate: string[]; rewrite: string[]; verify: string[] }
      circuit_breaker: { failure_threshold: number; cooldown_seconds: number; timeout_seconds: number }
    }>('/api/providers'),

  probeProviders: () =>
    jsonFetch<{
      probes: { provider: string; model: string; status: string; latency_ms: number; reply?: string; error?: string }[]
      providers: ProviderStatus[]
    }>('/api/providers/probe', { method: 'POST' }),

  tripProvider: (provider: string) =>
    jsonFetch<{ status: string; provider: string; providers: ProviderStatus[] }>(
      `/api/providers/${encodeURIComponent(provider)}/trip`,
      { method: 'POST' },
    ),

  resetProviders: (provider?: string) =>
    jsonFetch<{ status: string; providers: ProviderStatus[] }>(
      `/api/providers/reset${provider ? `?provider=${encodeURIComponent(provider)}` : ''}`,
      { method: 'POST' },
    ),

  documents: () =>
    jsonFetch<{ documents: DocumentInfo[]; total_documents: number; total_chunks: number }>(
      '/api/documents',
    ),

  docChunks: (docId: string) =>
    jsonFetch<{ doc_id: string; chunks: ChunkPreview[] }>(
      `/api/documents/${encodeURIComponent(docId)}/chunks`,
    ),

  uploadDocument: (file: File, chunkSize?: number, chunkOverlap?: number) => {
    const fd = new FormData()
    fd.append('file', file)
    const params = new URLSearchParams()
    if (chunkSize) params.set('chunk_size', String(chunkSize))
    if (chunkOverlap !== undefined) params.set('chunk_overlap', String(chunkOverlap))
    const qs = params.toString() ? `?${params.toString()}` : ''
    return jsonFetch<Record<string, unknown>>(`/api/documents/upload${qs}`, {
      method: 'POST',
      body: fd,
    })
  },

  reindex: (chunk_size?: number, chunk_overlap?: number, force_reindex = true) =>
    jsonFetch<{ results: Record<string, unknown>[]; total_chunks: number }>(
      '/api/documents/reindex',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chunk_size, chunk_overlap, force_reindex }),
      },
    ),

  deleteDocument: (docId: string) =>
    jsonFetch<{ status: string; doc_id: string; total_chunks: number }>(
      `/api/documents/${encodeURIComponent(docId)}`,
      { method: 'DELETE' },
    ),

  feedback: (query_id: string, rating: 1 | -1, comment?: string) =>
    jsonFetch('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query_id, rating, comment }),
    }),

  audit: () =>
    jsonFetch<{ stats: HealthInfo['audit_stats']; logs: AuditLogRow[] }>('/api/audit'),

  latestEval: () => jsonFetch<{ report: EvalReport | null }>('/api/eval/latest'),

  runEval: (payload: {
    use_llm: boolean
    top_k: number
    use_reranker: boolean
    retrieval_mode: 'hybrid' | 'dense' | 'bm25'
    dense_weight: number
    bm25_weight: number
    relevance_threshold: number
  }) =>
    jsonFetch<EvalReport>('/api/eval/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  runChunkingBenchmark: (top_k = 5) =>
    jsonFetch<{
      top_k: number
      embedding_model: string
      document_count: number
      presets: ChunkPresetResult[]
      note: string
    }>('/api/lab/chunking-benchmark', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ top_k }),
    }),

  streamChat: async (
    question: string,
    settings: ChatSettings,
    handlers: {
      onContext: (payload: {
        query_id: string
        chunks: RetrievedChunk[]
        safety: SafetyResult
        confidence: number
        query_rewrite?: QueryRewriteInfo
        model_info: Record<string, string>
      }) => void
      onToken: (token: string) => void
      onDone: (resp: ChatResponse) => void
      onError: (err: string) => void
    },
  ) => {
    const res = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question,
        top_k: settings.top_k,
        dense_weight: settings.dense_weight,
        bm25_weight: settings.bm25_weight,
        use_reranker: settings.use_reranker,
        relevance_threshold: settings.relevance_threshold,
        retrieval_mode: settings.retrieval_mode,
        category_filter: settings.category_filter || null,
        doc_id_filter: settings.doc_id_filter || null,
        preferred_provider: settings.preferred_provider,
        enable_query_rewrite: settings.enable_query_rewrite,
        enable_safety_judge: settings.enable_safety_judge,
      }),
    })

    if (!res.ok || !res.body) {
      handlers.onError(`Server returned ${res.status}`)
      return
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    const dispatchBlock = (rawBlock: string) => {
      const lines = rawBlock.split('\n')
      let eventName = 'message'
      const dataLines: string[] = []
      for (const line of lines) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
      }
      const dataStr = dataLines.join('\n').trim()
      if (!dataStr) return
      try {
        const parsed = JSON.parse(dataStr)
        if (eventName === 'context') handlers.onContext(parsed)
        else if (eventName === 'token') handlers.onToken(parsed.text || '')
        else if (eventName === 'done') handlers.onDone(parsed)
      } catch {
        // ignore malformed SSE fragment
      }
    }

    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        const rem = buffer.replace(/\r\n/g, '\n').replace(/\r/g, '\n').trim()
        if (rem) dispatchBlock(rem)
        break
      }
      buffer += decoder.decode(value, { stream: true })
      // sse-starlette sends CRLF (\r\n\r\n); normalize to LF before splitting SSE blocks
      buffer = buffer.replace(/\r\n/g, '\n').replace(/\r/g, '\n')

      const parts = buffer.split('\n\n')
      buffer = parts.pop() ?? ''

      for (const block of parts) {
        dispatchBlock(block)
      }
    }
  },
}
