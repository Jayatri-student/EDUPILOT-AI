"""Explain-it-back: grade the student's own explanation against their notes and syllabus topic."""
import re
from collections import Counter
from chatbot.llm import get_provider
from .library import search
from .reasoning import toks
from .services import parse_json, save_answer

GENERIC = {"because", "between", "example", "process", "through", "should", "which", "their", "there", "about", "using", "where", "these", "those", "being", "called", "another"}


def key_terms(passages, k=8):
    c = Counter(w for p in passages for w in re.findall(r"[a-z]{6,}", p.lower()) if w not in GENERIC)
    return [w for w, _ in c.most_common(k)]


def explain_back(user, topic, text):
    passages = [h[2] for h in search(user, topic.title, "notes", 3)]
    q, p = f"Explain {topic.title} in your own words.", get_provider()
    if p:
        try:
            raw = p.complete('Grade a student\'s own explanation of a topic against the notes. Reply ONLY JSON: {"score":0.0-1.0,"covered":["ideas covered"],"missing":["important ideas missing or wrong"],"feedback":"2 short sentences"}',
                             [{"role": "user", "content": f"Topic: {topic.title}\nNotes:\n" + ("\n".join(passages) or "(no notes uploaded)") + f"\n\nStudent explanation:\n{text}"}])
            d = parse_json(raw); score = max(0.0, min(1.0, float(d["score"])))
            res = save_answer(user, topic, q, text, score, d.get("feedback", ""), list(d.get("missing", [])), "ai")
            return {**res, "covered": list(d.get("covered", [])), "has_notes": bool(passages)}
        except Exception:
            pass
    terms = key_terms(passages) if passages else sorted(toks(topic.title))
    low = text.lower()
    covered, missing = [t for t in terms if t in low], [t for t in terms if t not in low]
    score = round(len(covered) / len(terms), 2) if terms else 0.0
    fb = ("Keyword coverage against your notes (no AI connected). It checks key terms, not whether your explanation is correct." if passages
          else "No notes found for this topic, so I only checked the topic words. Upload notes on the Library page for a better check.")
    return {**save_answer(user, topic, q, text, score, fb, missing, "fallback"), "covered": covered, "has_notes": bool(passages)}
