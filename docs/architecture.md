# Task 6 — System Architecture & Execution Walkthrough

## Complete Pipeline Diagram

```mermaid
flowchart TD
    subgraph INGEST["1. Offline / Upload Ingestion Pipeline"]
        A["Source Docs<br/>(PDF · DOCX · MD · TXT)"] --> B["Multi-Format Loaders<br/>(PyMuPDF · python-docx · Text/MD)"]
        B --> C["Preprocess & Clean<br/>(Strip footers, tables → MD,<br/>SHA-256 dedup)"]
        C --> D["Metadata Enrichment<br/>(doc_id, page, section, category)"]
        D --> E["RecursiveCharacterTextSplitter<br/>(512 chars / 100 overlap)"]
        E --> F["Hugging Face Embeddings<br/>(BAAI/bge-base-en-v1.5 · 768-dim)"]
        F --> G[("ChromaDB<br/>Persistent Vector Store")]
        E --> H[("BM25 Lexical Index<br/>(Exact IDs & Medical Terms)")]
    end

    subgraph QUERY["2. Online Guarded Query Pipeline (LangChain LCEL)"]
        Q["User Question"] --> G1["Guardrails & Emergency Triage"]
        G1 -->|"Red-flag symptom"| EM["Urgent Care Alert Banner"]
        G1 --> QR["Hybrid Retrieval<br/>(Dense top-15 + BM25 top-15)"]
        QR --> RRF["Reciprocal Rank Fusion (RRF)"]
        RRF --> RR["Cross-Encoder Reranker<br/>(ms-marco-MiniLM-L-6-v2 · top-5)"]
        RR --> GATE{"Relevance Gate<br/>score >= τ (0.22)?"}
        GATE -->|"No"| REF["Safe Refusal (No LLM)"]
        GATE -->|"Yes"| PR["Strict Grounded Prompt<br/>+ Citation Rules"]
        PR --> LLM["Ollama qwen2.5:7b<br/>(LangChain LCEL Stream)"]
        LLM --> VER["Inline Citation Verifier<br/>+ SQLite Audit Log"]
    end

    G --> QR
    H --> QR
```

## Step-by-Step Execution Flow

1. **How documents are loaded:** `backend/app/ingestion.py` dispatches `.pdf` to PyMuPDF (`pymupdf`, page-by-page), `.docx` to `python-docx` (preserving paragraph and table order, converting tables to Markdown), and `.md`/`.txt` to UTF-8 text loaders (splitting `NSH-EDU-004` per fictional case record).
2. **How documents are split into chunks:** `RecursiveCharacterTextSplitter` breaks text along semantic boundaries (`\n## `, `\n\n`, `\n| `, `\n• `, `\n`, `. `) using configurable `chunk_size=512` and `chunk_overlap=100`, assigning deterministic IDs (`NSH-EDU-001-p2-c004`).
3. **How embeddings are generated:** `backend/app/embeddings.py` loads `BAAI/bge-base-en-v1.5` via `langchain-huggingface` (768-dim normalized vectors, running on Apple MPS/CPU with optional Ollama `nomic-embed-text` fallback).
4. **How embeddings are stored:** `backend/app/vectorstore.py` persists dense vectors and scalar metadata in **ChromaDB** (`./data/chroma_db`, HNSW cosine distance) and maintains a synchronized **BM25Okapi** sparse index (`./data/bm25_index.pkl`) with a medical-aware tokenizer that keeps hyphenated IDs like `NSH-C002`.
5. **How the retriever identifies relevant chunks:** Incoming queries run dense Chroma search + sparse BM25 search, fuse ranked lists via **Reciprocal Rank Fusion** (`k=60`, default weights `0.6` dense / `0.4` BM25), and rescore candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2` to keep the top 5 chunks.
6. **How retrieved context is passed to the LLM:** Chunks are formatted into delimited XML-style `<context>` blocks with `doc_id`, `page`, `section`, and `chunk_id` tags alongside `<question>`, preventing prompt-injection spillover.
7. **How the final response is generated:** A LangChain **LCEL** chain (`prompt | ChatOllama | StrOutputParser`) streams tokens via Server-Sent Events (SSE) to the React UI. Post-generation, `verify_citations()` validates every `[DOC_ID, p.PAGE]` reference against retrieved chunks, and `AuditStore` writes latency metrics, chunk IDs, safety triggers, and user feedback to SQLite.

## Zero Evaluation Leakage Design
Unlike naive demos that place Q&A expected answers *inside* the indexed PDF, Northstar Clinical RAG stores `eval/golden_eval_set.json` **strictly outside** `data/source_docs/` and ChromaDB. This ensures evaluation metrics honestly reflect real retrieval, citation, and refusal performance.
