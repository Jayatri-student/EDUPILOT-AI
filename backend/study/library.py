"""Notes retrieval and previous-year-paper (PYQ) analysis."""
import re

from django.db import models

from .models import Document, Subject, Topic, Unit
from .reasoning import toks

EXTRA = {"notes", "note", "pyq", "pyqs", "paper", "papers", "question", "questions", "previous", "year", "from", "vtu", "show", "give", "explain", "any"}
qtok = lambda s: toks(s) - EXTRA



def chunks(text, size=1000, overlap=150):
    """
    Split extracted notes into readable chunks.
    Preserve paragraph boundaries where possible and overlap adjacent chunks
    so important explanations are not cut off.
    """
    paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    out = []
    current = ""

    for paragraph in paragraphs:
        while len(paragraph) > size:
            if current:
                out.append(current.strip())
                current = ""

            out.append(paragraph[:size].strip())
            paragraph = paragraph[size - overlap:]

        candidate = f"{current}\n{paragraph}".strip() if current else paragraph

        if len(candidate) > size and current:
            out.append(current.strip())
            current = paragraph
        else:
            current = candidate

    if current.strip():
        out.append(current.strip())

    return out


def search(user, query, kind, k=5, subject_id=None, unit_id=None):
    """
    Retrieve relevant chunks from the user's documents.

    If unit_id is provided, search the corresponding module first.
    If no relevant chunks are found there, fall back to other
    documents belonging to the same subject.
    """
    q = qtok(query)

    if not q:
        return []

    documents = Document.objects.filter(
        user=user,
        kind=kind
    )

    if subject_id is not None:
        documents = documents.filter(
            subject_id=subject_id
        )

    documents = list(documents.order_by("id"))

    # Identify the module associated with the selected topic.
    module_documents = []

    if unit_id is not None:
        unit = Unit.objects.filter(
            id=unit_id,
            subject_id=subject_id
        ).first()

        if unit:
            match = re.search(r"\bUnit\s*(\d+)\b", unit.title, re.I)

            if match:
                module_number = match.group(1)
                expected_title = f"M{module_number}".lower()

                module_documents = [
                    d for d in documents
                    if d.title.strip().lower() == expected_title
                ]

    def retrieve_from(document_list):
        results = []

        for document in document_list:
            for chunk in chunks(document.text or ""):
                words = toks(chunk)
                overlap = q & words

                if not overlap:
                    continue

                coverage = len(overlap) / len(q)
                density = len(overlap) / max(1, len(words))

                score = (0.8 * coverage) + (0.2 * density)

                results.append((
                    score,
                    document.title,
                    chunk
                ))

        results.sort(key=lambda item: item[0], reverse=True)

        return results[:max(1, min(k, 20))]

    # First preference: the selected topic's own module.
    if module_documents:
        module_results = retrieve_from(module_documents)

        if module_results:
            return module_results

    # Fallback: search the remaining subject documents.
    return retrieve_from(documents)


def _match(topic, words):
    tt = toks(topic.title)
    return bool(tt) and len(tt & words) / len(tt) >= 0.6


def _docs_for(user, subject_id, kind):
    return [d for d in Document.objects.filter(user=user, kind=kind) if d.subject_id in (None, subject_id)]


def pyq_freq(user):
    """{topic_id: (papers mentioning the topic, papers uploaded)}. A description of the papers you uploaded, not a prediction."""
    out = {}
    for s in Subject.objects.filter(user=user):
        docs = _docs_for(user, s.id, "pyq")
        if not docs: continue
        words = [toks(d.text) for d in docs]
        for t in Topic.objects.filter(unit__subject=s):
            out[t.id] = (sum(1 for w in words if _match(t, w)), len(docs))
    return out


def notes_topics(user):
    out = set()
    for s in Subject.objects.filter(user=user):
        words = [toks(d.text) for d in _docs_for(user, s.id, "notes")]
        out |= {t.id for t in Topic.objects.filter(unit__subject=s) if any(_match(t, w) for w in words)}
    return out


MARK_RE = re.compile(r"(\d{1,2})\s*(?:marks?|m)\b", re.I)
QSTART = re.compile(r"^\s*(?:q\.?\s*\d+|\d+\s*[.)])", re.I)


def marks_by_topic(user):
    """Average marks per paper that a topic carries in the papers you uploaded (reads '10 marks' / '[10M]' next to questions)."""
    out = {}
    for s in Subject.objects.filter(user=user):
        docs, topics = _docs_for(user, s.id, "pyq"), list(Topic.objects.filter(unit__subject=s))
        for d in docs:
            blocks, cur = [], []
            for line in d.text.splitlines():
                if QSTART.match(line) and cur: blocks.append("\n".join(cur)); cur = []
                cur.append(line)
            blocks.append("\n".join(cur))
            for b in blocks:
                marks, w = sum(int(m) for m in MARK_RE.findall(b)), toks(b)
                if marks:
                    for t in topics:
                        if _match(t, w): out[t.id] = out.get(t.id, 0) + marks / len(docs)
    return {k: round(v, 1) for k, v in out.items()}


def question_blocks(doc):
    """Split a paper's text into questions (blocks that start with Q1 / 1. / 2) ...)."""
    blocks, cur = [], []
    for line in doc.text.splitlines():
        if QSTART.match(line) and cur: blocks.append("\n".join(cur)); cur = []
        cur.append(line)
    blocks.append("\n".join(cur))
    return [" ".join(b.split()) for b in blocks if QSTART.match(b.lstrip()) and len(b.strip()) > 15]


def pyq_questions(user, query="", subject_id=None, n=10):
    """Real questions from the papers you uploaded, best keyword match first. Returns (first n, total matches)."""
    q, cands = qtok(query), []
    for d in Document.objects.filter(user=user, kind="pyq").order_by("-created_at"):
        if subject_id and d.subject_id not in (None, int(subject_id)): continue
        for b in question_blocks(d):
            s = len(q & toks(b)) / len(q) if q else 0
            if q and s == 0: continue
            marks = sum(int(m) for m in MARK_RE.findall(b)) or None
            cands.append({"question": b[:700], "paper": d.title, "year": d.year, "university": d.university, "marks": marks, "score": s, "source": "uploaded"})
    cands.sort(key=lambda c: -c["score"])
    return cands[:n], len(cands)


def ai_questions(topic_titles, k, examples):
    """Optional top-up: NEW practice questions written by the AI. Always labelled as generated, never as real PYQs."""
    from chatbot.llm import get_provider
    from .services import parse_json
    p = get_provider()
    if not p or k < 1: return []
    try:
        ex = "\n".join(f"- {e['question'][:200]}" for e in examples[:3])
        raw = p.complete(f'Write {k} NEW university exam-style questions (mixed difficulty, with marks; include application and analysis questions, not only definitions) on: {", ".join(topic_titles)}.'
                         + (f"\nMatch the style of:\n{ex}" if ex else "") + '\nReply ONLY JSON: [{"q":"question","marks":5}]', [{"role": "user", "content": "Go."}])
        return [{"question": d["q"], "paper": "AI-generated practice question", "year": "", "university": "", "marks": d.get("marks"), "score": 0, "source": "generated"} for d in parse_json(raw)][:k]
    except Exception:
        return []
