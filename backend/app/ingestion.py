"""Multi-format document ingestion, preprocessing, metadata enrichment & chunking.

Supports PDF (PyMuPDF), DOCX (python-docx with Markdown table extraction),
Markdown (.md), and plain text (.txt). Deduplicates by SHA-256 hash.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf
from docx import Document as DocxDocument
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt"}


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def infer_doc_metadata(path: Path) -> dict[str, str]:
    """Infer doc_id, category, and version from filename conventions or defaults."""
    stem = path.stem
    m = re.match(r"^(NSH-[A-Z]+-\d+)", stem, re.IGNORECASE)
    doc_id = m.group(1).upper() if m else re.sub(r"[^A-Za-z0-9_-]+", "_", stem).upper()[:32]

    lower = stem.lower()
    if "case" in lower:
        category = "fictional_cases"
    elif "triage" in lower or "policy" in lower or "safe" in lower:
        category = "safety_policy"
    elif "lab" in lower or "measurement" in lower or "glossary" in lower:
        category = "measurements_glossary"
    elif "medical_knowledge" in lower or "nsh-edu-001" in lower:
        category = "core_guide"
    else:
        category = "uploaded_doc"

    return {
        "doc_id": doc_id,
        "category": category,
        "version": "2.0" if doc_id.startswith("NSH-EDU-") else "1.0",
    }


def _clean_text(text: str) -> str:
    """Normalize whitespace and strip repeated boilerplate footers."""
    text = text.replace("\u00a0", " ")
    text = re.sub(
        r"Fictional educational dataset\s*[—–-]\s*not for clinical use\s*\|\s*NSH-EDU-\d+.*?(?:\n|$)",
        "\n",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _detect_section(text: str, fallback: str = "General") -> str:
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            return s.lstrip("#").strip()[:80]
        if re.match(r"^(\d+\.\s+[A-Z]|Case\s+NSH-C\d+)", s):
            return s[:80]
    return fallback


def _table_to_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    cleaned = [[cell.replace("\n", " ").strip() for cell in row] for row in rows]
    header = cleaned[0]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * len(header)) + " |",
    ]
    for row in cleaned[1:]:
        padded = row + [""] * (len(header) - len(row))
        lines.append("| " + " | ".join(padded[: len(header)]) + " |")
    return "\n".join(lines)


def _load_pdf(path: Path, meta_base: dict[str, Any]) -> list[Document]:
    docs: list[Document] = []
    with pymupdf.open(str(path)) as pdf:
        current_section = "Overview"
        for idx, page in enumerate(pdf, start=1):
            raw = page.get_text("text") or ""
            cleaned = _clean_text(raw)
            if not cleaned:
                continue
            current_section = _detect_section(cleaned, fallback=current_section)
            docs.append(
                Document(
                    page_content=cleaned,
                    metadata={
                        **meta_base,
                        "page": idx,
                        "section": current_section,
                        "page_count": len(pdf),
                    },
                )
            )
    return docs


def _load_docx(path: Path, meta_base: dict[str, Any]) -> list[Document]:
    docx = DocxDocument(str(path))
    blocks: list[str] = []

    # Preserve document order for paragraphs and tables
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in docx.element.body.iterchildren():
        if isinstance(child, CT_P):
            p = Paragraph(child, docx)
            txt = p.text.strip()
            if not txt:
                continue
            if p.style and p.style.name and "Heading" in p.style.name:
                blocks.append(f"\n## {txt}")
            else:
                blocks.append(txt)
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, docx)
            rows = [[cell.text.strip() for cell in row.cells] for row in tbl.rows]
            md_tbl = _table_to_markdown(rows)
            if md_tbl:
                blocks.append("\n" + md_tbl + "\n")

    full_text = _clean_text("\n\n".join(blocks))
    if not full_text:
        return []

    # Split DOCX into logical sections as virtual pages so citations stay informative
    sections = re.split(r"(?=\n## )", full_text)
    docs: list[Document] = []
    for idx, sec in enumerate(sections, start=1):
        sec_clean = sec.strip()
        if not sec_clean:
            continue
        docs.append(
            Document(
                page_content=sec_clean,
                metadata={
                    **meta_base,
                    "page": idx,
                    "section": _detect_section(sec_clean, fallback=f"Section {idx}"),
                    "page_count": len(sections),
                },
            )
        )
    return docs


def _load_text_or_md(path: Path, meta_base: dict[str, Any]) -> list[Document]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    cleaned = _clean_text(raw)
    if not cleaned:
        return []

    # For TXT case logs separated by ====, split per case so metadata stays sharp
    if "Case NSH-C" in cleaned and "========" in cleaned:
        parts = [p.strip() for p in re.split(r"={10,}", cleaned) if p.strip()]
        docs: list[Document] = []
        for idx, part in enumerate(parts, start=1):
            docs.append(
                Document(
                    page_content=part,
                    metadata={
                        **meta_base,
                        "page": 1,
                        "section": _detect_section(part, fallback=f"Record {idx}"),
                        "page_count": 1,
                    },
                )
            )
        return docs

    return [
        Document(
            page_content=cleaned,
            metadata={
                **meta_base,
                "page": 1,
                "section": _detect_section(cleaned, fallback="Overview"),
                "page_count": 1,
            },
        )
    ]


def load_document(path: Path) -> tuple[list[Document], dict[str, Any]]:
    """Load a supported file into LangChain Documents plus summary metadata."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {ext}. Allowed: {sorted(SUPPORTED_EXTENSIONS)}")

    inferred = infer_doc_metadata(path)
    content_hash = compute_sha256(path)
    meta_base: dict[str, Any] = {
        "doc_id": inferred["doc_id"],
        "source": path.name,
        "file_path": str(path),
        "file_type": ext.lstrip("."),
        "category": inferred["category"],
        "version": inferred["version"],
        "content_hash": content_hash,
    }

    if ext == ".pdf":
        docs = _load_pdf(path, meta_base)
    elif ext == ".docx":
        docs = _load_docx(path, meta_base)
    else:
        docs = _load_text_or_md(path, meta_base)

    total_chars = sum(len(d.page_content) for d in docs)
    page_count = max((int(d.metadata.get("page_count", 1)) for d in docs), default=1)
    summary = {
        **meta_base,
        "page_count": page_count,
        "char_count": total_chars,
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }
    return docs, summary


def split_documents(
    docs: list[Document],
    chunk_size: int = 512,
    chunk_overlap: int = 100,
) -> list[Document]:
    """Structure-aware recursive splitting that preserves tables, headings & metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=min(chunk_overlap, max(0, chunk_size // 2)),
        separators=["\n## ", "\n\n", "\n| ", "\n• ", "\n- ", "\n", ". ", " ", ""],
        length_function=len,
        add_start_index=True,
    )
    chunks = splitter.split_documents(docs)

    # Assign deterministic, human-readable chunk IDs for citations & audit logs
    per_doc_counter: dict[str, int] = {}
    for ch in chunks:
        doc_id = str(ch.metadata.get("doc_id", "DOC"))
        idx = per_doc_counter.get(doc_id, 0) + 1
        per_doc_counter[doc_id] = idx
        page = ch.metadata.get("page", 1)
        ch.metadata["chunk_id"] = f"{doc_id}-p{page}-c{idx:03d}"
        ch.metadata["section"] = _detect_section(
            ch.page_content,
            fallback=str(ch.metadata.get("section", "General")),
        )
        # Ensure all metadata values are Chroma-compatible scalars
        for k, v in list(ch.metadata.items()):
            if v is None:
                ch.metadata[k] = ""
            elif not isinstance(v, (str, int, float, bool)):
                ch.metadata[k] = str(v)
    return chunks
