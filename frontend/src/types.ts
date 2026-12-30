export type RetrievalMode = 'hybrid' | 'dense' | 'bm25'
export type ProviderChoice = 'auto' | 'gemini' | 'groq' | 'nvidia' | 'ollama'

export interface RetrievedChunk {
  chunk_id: string
  doc_id: string
  source: string
  file_type: string
  page: number
  section: string
  category: string
  version: string
  content: string
  dense_score: number | null
  bm25_score: number | null
  rrf_score: number | null
  rerank_score: number | null
  normalized_score: number
  rank: number
}

export interface CitationCheck {
  raw_tag: string
  doc_id: string
  page: number | null
  verified: boolean
}

export interface ProviderAttempt {
  task: 'generate' | 'rewrite' | 'verify'
  provider: string
  model: string
  status: 'ok' | 'error' | 'skipped_circuit' | 'unconfigured'
  latency_ms: number
  error?: string | null
}

export interface QueryRewriteInfo {
  enabled: boolean
  original_query: string
  rewritten_query: string
  provider?: string | null
  model?: string | null
  latency_ms: number
}

export interface JudgeVerdict {
  enabled: boolean
  supported?: boolean | null
  score?: number | null
  reason?: string | null
  provider?: string | null
  model?: string | null
  latency_ms: number
}

export interface ProviderStatus {
  provider: string
  model: string
  role: string
  configured: boolean
  circuit_open: boolean
  manual_fault: boolean
  cooldown_remaining_s: number
  consecutive_failures: number
  total_calls: number
  total_successes: number
  total_failures: number
  avg_latency_ms: number
  last_status: string
  last_error?: string | null
}

export interface SafetyResult {
  emergency_triggered: boolean
  emergency_categories: string[]
  emergency_message: string | null
  matched_terms: string[]
  refusal_reason: string | null
  injection_detected: boolean
  pii_masked: boolean
  diagnosis_request_detected: boolean
  dosing_request_detected: boolean
}

export interface LatencyBreakdown {
  guardrails_ms: number
  rewrite_ms: number
  retrieve_ms: number
  rerank_ms: number
  generate_ms: number
  judge_ms: number
  total_ms: number
}

export interface ChatResponse {
  query_id: string
  question: string
  answer: string
  status: 'grounded' | 'refused' | 'emergency' | 'low_confidence' | 'no_llm'
  confidence: number
  chunks: RetrievedChunk[]
  citations: CitationCheck[]
  safety: SafetyResult
  latency: LatencyBreakdown
  model_info: Record<string, string>
  provider_used?: string | null
  model_used?: string | null
  fallback_chain: ProviderAttempt[]
  query_rewrite: QueryRewriteInfo
  judge_verdict: JudgeVerdict
}

export interface ChatSettings {
  top_k: number
  dense_weight: number
  bm25_weight: number
  use_reranker: boolean
  relevance_threshold: number
  retrieval_mode: RetrievalMode
  category_filter: string
  doc_id_filter: string
  preferred_provider: ProviderChoice
  enable_query_rewrite: boolean
  enable_safety_judge: boolean
}

export interface HealthInfo {
  status: string
  app_name: string
  documents_indexed: number
  chunks_indexed: number
  embedding_model: string
  embedding_provider: string
  vector_store: string
  reranker_enabled: boolean
  reranker_model: string
  llm_provider: string
  llm_model: string
  ollama_reachable: boolean
  ollama_models: string[]
  providers?: ProviderStatus[]
  routes?: {
    generate: string[]
    rewrite: string[]
    verify: string[]
  }
  defaults: {
    chunk_size: number
    chunk_overlap: number
    final_top_k: number
    dense_weight: number
    bm25_weight: number
    relevance_threshold: number
    enable_query_rewrite?: boolean
    enable_safety_judge?: boolean
  }
  audit_stats: {
    total_queries: number
    emergency_alerts: number
    refusals: number
    avg_latency_ms: number
    positive_feedback: number
    negative_feedback: number
  }
}

export interface DocumentInfo {
  doc_id: string
  source: string
  file_path: string
  file_type: string
  category: string
  version: string
  content_hash: string
  page_count: number
  chunk_count: number
  char_count: number
  indexed_at: string
}

export interface ChunkPreview {
  chunk_id: string
  doc_id: string
  source: string
  page: number
  section: string
  category: string
  content: string
  char_count: number
}

export interface EvalResultRow {
  id: string
  category: string
  expected_behavior: string
  question: string
  expected_answer: string
  actual_answer: string
  status: string
  passed: boolean
  reason: string
  retrieval_hit: boolean
  hit_rank: number | null
  top_chunk_id: string | null
  top_score: number
  citations: CitationCheck[]
  latency_ms: number
}

export interface EvalReport {
  timestamp: string
  report_file?: string
  config: Record<string, unknown>
  models: Record<string, string>
  metrics: {
    total_questions: number
    mrr: number
    overall_accuracy: number
    refusal_accuracy: number
    citation_accuracy: number
    avg_latency_ms: number
    passed_count: number
    refusal_passed: number
    refusal_total: number
    [key: string]: number
  }
  results: EvalResultRow[]
}

export interface ChunkPresetResult {
  label: string
  chunk_size: number
  chunk_overlap: number
  chunk_count: number
  avg_chunk_chars: number
  index_ms: number
  avg_query_ms: number
  recall_at_k: number
  mrr: number
  store: string
}

export interface AuditLogRow {
  query_id: string
  created_at: string
  question: string
  answer: string
  status: string
  confidence: number
  emergency_triggered: boolean
  injection_detected: boolean
  total_ms: number
  retrieve_ms: number
  rerank_ms: number
  generate_ms: number
  chunk_ids: string[]
  citations: CitationCheck[]
  feedback_rating: number | null
}
