"""Flashcards from the student's own notes: AI-written if a model is connected, otherwise fill-in-the-blank cards (labelled)."""
import re
from chatbot.llm import get_provider
from .library import search
from .models import Topic
from .reasoning import toks
from .services import parse_json, priorities


def _cloze(passage, topic):
    tt, out = toks(topic.title), []
    for s in re.split(r"(?<=[.!?])\s+", " ".join(passage.split())):
        words = re.findall(r"[A-Za-z]{6,}", s)
        if 40 <= len(s) <= 220 and words and (tt & toks(s)):
            key = max((w for w in words if w.lower() not in {"because", "between", "through"}), key=lambda w: (w.lower() in tt, len(w)))
            out.append((re.sub(rf"\b{key}\b", "_____", s, count=1), key))
    return out


def make_cards(user, subject_id=None, topic_id=None, n=8):
    qs = Topic.objects.filter(unit__subject__user=user).select_related("unit__subject")
    if topic_id: topics = list(qs.filter(pk=topic_id))
    elif subject_id: topics = list(qs.filter(unit__subject_id=subject_id)[:8])
    else:
        ids = [p["topic_id"] for p in priorities(user, 8)]  # weakest / most urgent topics first
        topics = sorted(qs.filter(id__in=ids), key=lambda t: ids.index(t.id))
    passages, per = [], max(1, min(6, -(-n // max(len(topics), 1))))  # more cards wanted -> pull more passages per topic
    for t in topics:
        for h in search(user, t.title, "notes", per): passages.append((t, h[2], h[1]))
    if not passages: return [], "none"
    p = get_provider()
    if p:
        try:
            body = "\n\n".join(f"[{i}] {' '.join(c.split())}" for i, (_, c, _) in enumerate(passages))
            raw = p.complete(f"Write flashcards using ONLY these passages, at most {-(-n // len(passages)) + 1} per passage, {n} total. "
                             'Reply ONLY JSON: [{"i":0,"q":"question","a":"short answer"}]', [{"role": "user", "content": body}])
            cards = [{"q": d["q"], "a": d["a"], "topic": passages[d["i"]][0].title, "source": passages[d["i"]][2], "mode": "ai"} for d in parse_json(raw)]
            if cards: return cards[:n], "ai"
        except Exception:
            pass
    cards = [{"q": "Fill in the blank: " + q, "a": a, "topic": t.title, "source": src, "mode": "cloze"} for t, c, src in passages for q, a in _cloze(c, t)[:3]]
    return cards[:n], "cloze"
