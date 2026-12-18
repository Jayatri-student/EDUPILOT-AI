"""Rubric-based answer evaluation. The AI scores each criterion 0-10 (meaning, not keywords); Python computes the marks."""
from chatbot.llm import get_provider
from .library import search
from .models import Evaluation
from .reasoning import toks
from .services import parse_json, save_answer

WEIGHTS = {"conceptual": 0.40, "completeness": 0.25, "terminology": 0.15, "explanation": 0.10, "relevance": 0.10}
NAMES = {"conceptual": "Conceptual correctness", "completeness": "Completeness", "terminology": "Technical terminology", "explanation": "Explanation quality", "relevance": "Relevance to the question"}


def _score(v):
    try: return min(10.0, max(0.0, float(v)))
    except (TypeError, ValueError): return 0.0


def _list(v, n=8): return [str(x)[:200] for x in v][:n] if isinstance(v, list) else []


def marks_from_rubric(rubric, max_marks):
    """Deterministic: weighted rubric -> marks, rounded to 0.5, never above max_marks or below 0."""
    frac = sum(w * _score(rubric.get(k)) / 10 for k, w in WEIGHTS.items())
    return float(min(max_marks, max(0, round(frac * max_marks * 2) / 2)))


def _fallback(q, answer, ref, passages):
    terms = toks(ref or " ".join(passages)) | toks(q.text)
    a = toks(answer); overlap = min(1.0, len(a & terms) / max(1, len(terms)))
    length = min(1.0, len(answer.split()) / (q.marks * 20))
    rubric = {"conceptual": overlap * 12, "completeness": length * 10, "terminology": overlap * 12, "explanation": length * 8, "relevance": 10 if overlap > 0.05 else 0}
    return rubric, {"correct": sorted(a & terms)[:8], "missing": sorted(terms - a)[:6], "incorrect": [], "keywords": sorted(terms - a)[:6],
                    "suggestions": ["Add the missing key terms and explain each in a sentence.", "This is a keyword estimate, not a meaning-based grade."],
                    "reasoning": "No AI connected: marks estimated from key-term overlap and answer length only."}


def evaluate_answer(user, q, answer, time_taken=None, previous=None):
    passages = [h[2][:1200] for h in search(user, f"{q.topic.title if q.topic else ''} {q.text}", "notes", 3)]
    ref, p, d, mode = q.reference_answer, get_provider(), None, "fallback"
    if p:
        try:
            ctx = (f"Question ({q.marks} marks): {q.text}\nReference answer: {ref or '(none)'}\nClass notes:\n" + ("\n---\n".join(passages) or "(none)") + f"\n\nStudent answer:\n{answer}")
            raw = p.complete("You are a fair university examiner. Judge MEANING, not wording: a correct idea in different words earns credit. Do NOT give marks. "
                             "Score each rubric criterion 0-10: conceptual (correctness), completeness, terminology, explanation (quality), relevance. "
                             'Reply ONLY JSON: {"rubric":{"conceptual":0,"completeness":0,"terminology":0,"explanation":0,"relevance":0},"correct":[],"missing":[],"incorrect":[],"keywords":[],"suggestions":[],'
                             f'"reasoning":"one sentence per criterion","model_answer":"an ideal answer worth {q.marks} marks"}}', [{"role": "user", "content": ctx}])
            d = parse_json(raw); rubric = {k: _score(d["rubric"].get(k)) for k in WEIGHTS}; mode = "ai"
        except Exception:
            d = None
    if d is None: rubric, d = _fallback(q, answer, ref, passages)
    marks = marks_from_rubric(rubric, q.marks)
    details = {"rubric": {k: {"name": NAMES[k], "score": rubric[k], "weight": WEIGHTS[k]} for k in WEIGHTS}, "correct": _list(d.get("correct")), "missing": _list(d.get("missing")),
               "incorrect": _list(d.get("incorrect")), "keywords": _list(d.get("keywords")), "suggestions": _list(d.get("suggestions")), "reasoning": str(d.get("reasoning", ""))[:1200]}
    model = str(d.get("model_answer") or ref or (passages[0][:500] if passages else ""))[:3000]
    n = Evaluation.objects.filter(user=user, question=q).count() + 1
    ev = Evaluation.objects.create(user=user, question=q, previous=previous, attempt=n, answer=answer, marks=marks, max_marks=q.marks, details=details, model_answer=model, mode=mode, time_taken=time_taken)
    if q.topic: save_answer(user, q.topic, q.text, answer, round(marks / q.marks, 2), details["reasoning"][:300], details["missing"], mode)  # keeps mastery, streak and insights in sync
    return ev
