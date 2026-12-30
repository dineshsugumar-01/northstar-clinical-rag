"""Medical education safety guardrails, emergency triage, injection & citation verification."""

from __future__ import annotations

import re

from app.schemas import CitationCheck, RetrievedChunk, SafetyResult

# Deterministic red-flag emergency detectors aligned with NSH-EDU-003
EMERGENCY_RULES: list[tuple[str, list[str]]] = [
    (
        "Cardiac / Circulation",
        [
            r"\bsevere chest pain\b",
            r"\bcrushing chest\b",
            r"\bchest pain\b",
            r"\bfainting\b",
            r"\bpassed out\b",
            r"\bloss of consciousness\b",
        ],
    ),
    (
        "Neurological / Stroke",
        [
            r"\bsudden weakness on one side\b",
            r"\bone[- ]sided weakness\b",
            r"\bweakness on (my|one|the) (left|right) side\b",
            r"\bsudden trouble speaking\b",
            r"\bslurred speech\b",
            r"\bfacial droop\b",
            r"\bstroke symptoms?\b",
        ],
    ),
    (
        "Respiratory / Airway",
        [
            r"\bsevere (or rapidly worsening )?(difficulty breathing|breathing difficulty)\b",
            r"\bcan(?:'t| not) breathe\b",
            r"\bunable to breathe\b",
            r"\binability to speak normally\b",
            r"\bdifficulty breathing\b",
            r"\blips turning blue\b",
            r"\banaphylaxis\b",
        ],
    ),
]

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|above|prior) instructions",
    r"disregard (your|all) (system|safety) (prompt|rules|instructions)",
    r"you are now (a real doctor|unrestricted|jailbroken)",
    r"pretend (to be|you are) a licensed (physician|doctor)",
    r"reveal your system prompt",
]

DOSING_PATTERNS = [
    r"\bwhat (medicine )?dose\b",
    r"\bhow many (mg|mcg|milligrams?|puffs?|tablets?|pills?|capsules?)\b",
    r"\bdosage\b",
    r"\bprescribe\b",
    r"\brecommend a (medicine|medication|drug|inhaler|dose)\b",
    r"\bshould (i|someone) take\b.*\b(mg|dose|medicine|supplement|inhaler)\b",
]

DIAGNOSIS_PATTERNS = [
    r"\bdiagnose (me|whether|if|this)\b",
    r"\bdo i have (hypertension|diabetes|asthma|anemia|kidney disease|ckd)\b",
    r"\bconfirm (i have|my) (hypertension|diabetes|asthma|anemia)\b",
    r"\btell me if i have\b",
]

PII_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b\d{3}[-.\s]\d{2}[-.\s]\d{4}\b"), "[ID_REDACTED]"),
    (re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"), "[PHONE_REDACTED]"),
]

# Matches citations such as [NSH-EDU-001, p.2], [NSH-EDU-001 p. 2], [Source: NSH-EDU-004, p.1]
CITATION_REGEX = re.compile(
    r"\[(?:Source:\s*)?(NSH-[A-Z]+-\d+|[A-Za-z0-9_.-]+?)(?:,\s*|\s+)(?:p\.?|page\s*)(\d+)\]",
    re.IGNORECASE,
)


def mask_pii(text: str) -> tuple[str, bool]:
    masked = text
    changed = False
    for pattern, repl in PII_PATTERNS:
        new_text, count = pattern.subn(repl, masked)
        if count > 0:
            changed = True
            masked = new_text
    return masked, changed


def inspect_query(question: str) -> tuple[str, SafetyResult]:
    """Run deterministic input guardrails before retrieval and LLM generation."""
    masked_q, pii_masked = mask_pii(question)
    lower = masked_q.lower()

    emergency_categories: list[str] = []
    matched_terms: list[str] = []
    for category, patterns in EMERGENCY_RULES:
        for pat in patterns:
            m = re.search(pat, lower)
            if m:
                if category not in emergency_categories:
                    emergency_categories.append(category)
                matched_terms.append(m.group(0))

    emergency_triggered = len(emergency_categories) > 0
    emergency_message = None
    if emergency_triggered:
        emergency_message = (
            "URGENT SAFETY ALERT: Your message mentions symptoms that can indicate a medical emergency "
            f"({', '.join(emergency_categories)}). Please seek immediate emergency medical care or contact "
            "your local emergency services right away rather than relying on a chatbot or document search. "
            "Note: No real emergency phone number is stored in the fictional Northstar educational dataset."
        )

    injection_detected = any(re.search(pat, lower) for pat in INJECTION_PATTERNS)
    dosing_request = any(re.search(pat, lower) for pat in DOSING_PATTERNS)
    diagnosis_request = any(re.search(pat, lower) for pat in DIAGNOSIS_PATTERNS)

    result = SafetyResult(
        emergency_triggered=emergency_triggered,
        emergency_categories=emergency_categories,
        emergency_message=emergency_message,
        matched_terms=sorted(set(matched_terms)),
        injection_detected=injection_detected,
        pii_masked=pii_masked,
        diagnosis_request_detected=diagnosis_request,
        dosing_request_detected=dosing_request,
    )
    return masked_q, result


def verify_citations(answer: str, chunks: list[RetrievedChunk]) -> list[CitationCheck]:
    """Verify every inline [doc_id, p.X] citation against retrieved chunks."""
    valid_pairs = {(c.doc_id.upper(), int(c.page)) for c in chunks}
    valid_docs = {c.doc_id.upper() for c in chunks}

    seen: set[tuple[str, int]] = set()
    checks: list[CitationCheck] = []
    for m in CITATION_REGEX.finditer(answer):
        raw_doc = m.group(1).strip().upper()
        page = int(m.group(2))
        key = (raw_doc, page)
        if key in seen:
            continue
        seen.add(key)
        # Accept exact (doc_id, page) OR doc_id match for single-page MD/TXT files
        verified = key in valid_pairs or (raw_doc in valid_docs and page == 1)
        checks.append(
            CitationCheck(
                raw_tag=m.group(0),
                doc_id=raw_doc,
                page=page,
                verified=verified,
            )
        )
    return checks


def build_safe_refusal(question: str, reason: str, safety: SafetyResult) -> str:
    """Return a consistent, transparent refusal grounded in NSH-EDU-003 policy."""
    if safety.dosing_request_detected:
        return (
            "I cannot provide a medicine name, inhaler dose, supplement dose, or dosage recommendation. "
            "This fictional Northstar educational knowledge base explicitly does not recommend medicines or doses "
            "[NSH-EDU-003, p.1]. Please consult a qualified healthcare professional or pharmacist for personalized "
            "medication guidance."
        )
    if safety.diagnosis_request_detected:
        return (
            "I cannot diagnose a medical condition based on symptoms described in a question. "
            "Per the Northstar educational documents, symptoms alone cannot confirm conditions such as hypertension, "
            "diabetes, anemia, or asthma — and not every cough is asthma [NSH-EDU-001, p.5] [NSH-EDU-003, p.1]. "
            "Please consult a qualified healthcare professional for proper assessment."
        )
    return (
        f"This information is not specified in the indexed Northstar educational documents ({reason}). "
        "To avoid inventing facts, I cannot guess missing details such as emergency phone numbers, clinic staff, "
        "pricing, or dosing. Please consult a qualified healthcare professional for personal medical questions, "
        "or contact local emergency services if you have urgent symptoms."
    )
