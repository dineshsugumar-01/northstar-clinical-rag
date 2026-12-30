# Task 1 — RAG Fundamentals Explained

## 1. What Is RAG and Why Is It Needed?
**Retrieval-Augmented Generation (RAG)** pairs a large language model (LLM) with an external, searchable knowledge base. Instead of relying solely on facts memorized during pre-training, RAG retrieves the most relevant source passages for each question at runtime and passes them to the LLM as grounded context.

In **healthcare education**, RAG is essential because users need **verifiable, up-to-date, cited answers** grounded in approved documents — and safe refusals whenever a document does not contain a dosage, diagnosis, or phone number.

## 2. Limitations of Standalone LLMs
- **Hallucinations:** Plausible-sounding but fabricated medical facts, doses, or phone numbers.
- **Knowledge cutoff:** Cannot know private, fictional, or newly updated hospital documents.
- **No verifiable citations:** Cannot reliably cite exact document IDs and page numbers.
- **Unsafe over-confidence:** Tendency to answer diagnostic or dosing prompts instead of declining.
- **Auditability gap:** Difficult to inspect *why* the model produced a specific claim.

## 3. Stages of a Production RAG Pipeline
1. **Document Loading & Parsing:** Extract text and tables from PDF, DOCX, MD, and TXT files while preserving page numbers.
2. **Preprocessing & Metadata Enrichment:** Clean headers/footers, normalize whitespace, deduplicate via SHA-256 hash, and attach `doc_id`, `page`, `section`, `category`, and `version`.
3. **Chunking:** Split documents into overlapping passages (`RecursiveCharacterTextSplitter`) so context stays semantically coherent.
4. **Embedding Generation:** Convert chunks into dense vectors using a Hugging Face embedding model (`BAAI/bge-base-en-v1.5`, 768 dimensions).
5. **Indexing (Vector DB + Lexical Index):** Store vectors in persistent **ChromaDB** and keywords/IDs in **BM25**.
6. **Hybrid Retrieval & Reranking:** Combine dense semantic matches with exact BM25 matches via Reciprocal Rank Fusion (RRF), then rerank top candidates with a Cross-Encoder (`ms-marco-MiniLM-L-6-v2`).
7. **Safety Guardrails & Confidence Gate:** Detect emergency symptoms, prompt injections, dosing/diagnosis requests, and low-relevance queries before generation.
8. **Grounded Generation & Citation Verification:** Pass delimited `<context>` blocks to the LLM (`qwen2.5:7b` via Ollama), verify inline `[DOC_ID, p.PAGE]` tags, and log traces to SQLite.

## 4. What Are Embeddings and Why Are They Required?
Embeddings are fixed-length numerical vectors that encode semantic meaning. Texts with similar meaning (for example, *"average blood sugar over months"* and *"HbA1c estimates average blood glucose over approximately two to three months"*) land close together in vector space, enabling similarity search even when exact wording differs.

## 5. What Is a Vector Database?
A vector database stores embedding vectors alongside metadata and indexes them (e.g., HNSW cosine similarity) for fast nearest-neighbor retrieval. This project uses persistent **ChromaDB** (plus in-memory **FAISS** in the Task 3 Chunking Lab) to support metadata filtering (`category`, `doc_id`), upserts, and deletions.

## 6. Role of the Retriever
The retriever bridges the user's question and the LLM. A **hybrid retriever** combines:
- **Dense retrieval** (ChromaDB cosine) — captures semantic paraphrases.
- **Sparse retrieval** (BM25) — captures exact clinical identifiers such as `NSH-C002`, `eGFR`, `uACR`, and `mmHg`.
- **Cross-Encoder reranking** — reads query + passage jointly to promote the highest-precision evidence to the top.

## 7. RAG vs. Fine-Tuning

| Criterion | RAG (Northstar Clinical RAG) | Fine-Tuning |
| --- | --- | --- |
| Knowledge updates | Upload & re-index in seconds | Requires costly retraining |
| Exact source citations | Exact `[doc_id, p.PAGE]` verified against chunks | Cannot guarantee reliable citations |
| Hallucination & refusal | Relevance threshold gate + strict prompt contract | Harder to enforce strict abstention |
| Private / fictional corpora | Stays in local DB, easy to delete | Baked into model weights |
| Evaluation integrity | Eval Q&A cleanly isolated from indexed corpus | High risk of memorization |
