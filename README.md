# Northstar Clinical RAG — Production Medical Knowledge Workbench

> **Educational Prototype Only:** Uses a 100% fictional dataset created for software development, retrieval testing, and the LangChain RAG individual assignment. It is **not** medical advice and must not be used to diagnose or treat anyone.

An end-to-end **production-grade Retrieval-Augmented Generation (RAG)** application built with **LangChain**, **Hugging Face embeddings (`BAAI/bge-base-en-v1.5`)**, **persistent ChromaDB**, **BM25 lexical search**, **Cross-Encoder reranking (`ms-marco-MiniLM-L-6-v2`)**, **fault-tolerant multi-API routing (`Gemini`, `Groq`, `NVIDIA NIM`, + local `Ollama` fallback)**, **deterministic medical safety guardrails**, and a **light hospital glassmorphism React UI**.

---

## Multi-Provider AI Routing & Fault Tolerance

Each AI workload uses its own specialized primary API with a **per-provider circuit breaker** (auto-trips on consecutive failures, half-open recovery, zero downtime failover):

| AI Workload | Primary Provider | Automatic Failover Chain |
| --- | --- | --- |
| **Grounded RAG Generation (SSE)** | **Gemini** (`gemini-3.5-flash-lite`) | `gemini → groq → nvidia → ollama` |
| **Query Rewriting & Expansion** | **Groq** (`openai/gpt-oss-20b`) | `groq → gemini → nvidia → ollama` |
| **Independent Safety / Grounding Judge** | **NVIDIA NIM** (`nvidia/nemotron-3.5-bolt-e4b`) | `nvidia → groq → gemini → ollama` |

API keys live strictly in your local gitignored `.env` (see `.env.example`). Use the **Architecture** tab to probe all APIs live, simulate faults (trip circuit breakers), and inspect failover chains.

---

## Features & Assignment Alignment

| Requirement | Implementation |
| --- | --- |
| **Task 1 — RAG Fundamentals** | [docs/rag_fundamentals.md](docs/rag_fundamentals.md) + Architecture tab |
| **Task 2 — Multi-Format Docs & Metadata** | 4 fictional formats (`PDF`, `DOCX`, `MD`, `TXT`) with PyMuPDF, `python-docx` (tables → Markdown), SHA-256 dedup, and `doc_id` / `page` / `section` / `category` metadata |
| **Task 3 — Chunking, Embeddings & VDB** | `RecursiveCharacterTextSplitter` + Chunking Lab benchmarking `300/50`, `512/100`, `800/150`, `1200/200` on **FAISS** with `BAAI/bge-base-en-v1.5`; persistent **ChromaDB + BM25** |
| **Task 4 — LangChain LCEL RAG Pipeline** | Hybrid RRF retriever → Cross-Encoder reranker → Pre-LLM relevance gate → Strict `<context>` prompt → Ollama `qwen2.5:7b` SSE streaming |
| **Task 5 — Evaluation & Safety Testing** | Isolated 20-question golden set (`eval/golden_eval_set.json`, **never indexed in VDB** to avoid eval leakage!) measuring Recall@k, MRR, Citation Accuracy, Refusal Accuracy, & Emergency Triage |
| **Task 6 — Architecture Documentation** | [docs/architecture.md](docs/architecture.md) with Mermaid diagram & step-by-step execution flow |

---

## Knowledge Base Corpus (`data/source_docs/`)

| Document ID | Format | Contents |
| --- | --- | --- |
| `NSH-EDU-001` | PDF (9 pages) | Health concepts (BP, glucose, HbA1c, BMI, SpO₂), Hypertension, Type 2 Diabetes, Asthma, Chronic Kidney Health, Iron-Deficiency Anemia, Preventive Health table, Safe Use & Limitations |
| `NSH-EDU-002` | DOCX | Structured measurement/test comparison table, seated BP checklist, 12-term educational glossary |
| `NSH-EDU-003` | Markdown | Red-flag emergency symptoms table, Allowed vs. Prohibited boundaries, refusal template |
| `NSH-EDU-004` | TXT | Structured fictional patient education case records (`NSH-C001`–`NSH-C006`) for BM25 exact-ID lookup |

To regenerate all 4 documents reproducibly:
```bash
.venv/bin/python scripts/generate_medical_docs.py
```

---

## Quick Start

### 1. Prerequisites
- Python `3.10+` and `uv` (or `pip`)
- Node.js `18+` and `npm`
- [Ollama](https://ollama.com/) with `qwen2.5:7b` pulled (or configure an OpenAI-compatible API key in `.env`)

### 2. Backend Setup
```bash
cp .env.example .env
uv venv --python 3.10 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# Generate corpus & ingest into ChromaDB + BM25
.venv/bin/python scripts/generate_medical_docs.py
.venv/bin/python scripts/ingest.py --force

# Run unit tests
.venv/bin/pytest backend/tests -v

# Start FastAPI server (http://127.0.0.1:8000)
PYTHONPATH=backend .venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (Glassy Hospital UI)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser.

### 4. Run Experiments & Evaluation (CLI)
```bash
# Task 3: Chunking & FAISS benchmark
.venv/bin/python scripts/chunking_experiment.py

# Task 5: Full 20-question Golden Evaluation Suite (Recall@5, MRR, Citation, Refusal, Emergency)
.venv/bin/python scripts/run_eval.py
```

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI routes + SSE streaming
│   │   ├── config.py         # Pydantic Settings (.env)
│   │   ├── guardrails.py     # Emergency triage, dosing/dx block, injection & citation checks
│   │   ├── ingestion.py      # Multi-format loaders (PDF/DOCX/MD/TXT) & splitter
│   │   ├── embeddings.py     # Hugging Face BGE embeddings + Cross-Encoder reranker
│   │   ├── vectorstore.py    # Persistent ChromaDB + BM25 + RRF fusion
│   │   ├── pipeline.py       # LangChain LCEL chain
│   │   ├── evaluator.py      # Eval metrics & FAISS chunking lab
│   │   └── audit.py          # SQLite query traces & feedback
│   └── tests/                # Pytest guardrail & citation tests
├── frontend/                 # React + Vite + Tailwind light hospital glassmorphism UI
├── data/source_docs/         # Generated NSH-EDU-001..004 corpus
├── eval/                     # Isolated golden_eval_set.json + generated reports
├── scripts/                  # Corpus generator, ingest, chunking lab & eval runners
└── docs/                     # Fundamentals, architecture, test results & screenshots
```
