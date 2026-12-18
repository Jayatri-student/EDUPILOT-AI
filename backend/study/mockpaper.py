"""Mock paper that copies the marks blueprint of the papers you uploaded (or a labelled default)."""
import math
from collections import Counter
from chatbot.llm import get_provider
from .library import MARK_RE, _docs_for, question_blocks
from .models import Topic
from .services import parse_json, priorities

DEFAULT = {10: 2, 5: 3, 2: 3}


def blueprint(user, subject):
    docs, counts = _docs_for(user, subject.id, "pyq"), Counter()
    for d in docs:
        for b in question_blocks(d):
            m = sum(int(x) for x in MARK_RE.findall(b))
            if 1 <= m <= 25: counts[m] += 1
    if docs and counts:
        bp, src = {m: max(1, round(c / len(docs))) for m, c in counts.items()}, f"the marks pattern in your {len(docs)} uploaded paper(s)"
    else:
        bp, src = dict(DEFAULT), "a default pattern (no marks found in your papers)"
    marks = [m for m, c in sorted(bp.items(), reverse=True) for _ in range(c)][:10]
    return marks, src


def _template(title, marks):
    if marks <= 3: return f"Define {title}."
    if marks <= 6: return f"Explain {title} with a suitable example."
    return f"Discuss {title} in detail, with an example, its purpose, advantages and limitations."


def build(user, subject):
    marks, src = blueprint(user, subject)
    pool = [p for p in priorities(user, 80) if p["subject"] == subject.name]
    if not pool: return None
    picks = [(pool[i % len(pool)], m) for i, m in enumerate(marks)]  # weakest topics first, cycling
    qs, mode, texts = [], "template", {}
    p = get_provider()
    if p:
        try:
            lvl = lambda m: "short recall or definition" if m <= 3 else "apply it to a small scenario" if m <= 6 else "analyse, compare or justify a design choice in depth"
            body = "\n".join(f"{i}. {t['topic']} ({m} marks) - {lvl(m)}" for i, (t, m) in enumerate(picks))
            sys_ = ('You are a strict university examiner. Write one question per line below, matching its marks and stated style. Only 1-3 mark questions may be plain definitions; '
                    'longer ones must test application or analysis. Reply ONLY JSON: [{"i":0,"q":"..."}]')
            texts = {d["i"]: d["q"] for d in parse_json(p.complete(sys_, [{"role": "user", "content": body}]))}
            mode = "ai"
        except Exception:
            texts = {}
    for i, (t, m) in enumerate(picks):
        qs.append({"topic_id": t["topic_id"], "topic": t["topic"], "marks": m, "question": texts.get(i) or _template(t["topic"], m)})
    total = sum(marks)
    return {"questions": qs, "total": total, "minutes": max(10, math.ceil(total * 1.8)), "source": src, "mode": mode,
            "blueprint": {str(m): marks.count(m) for m in sorted(set(marks), reverse=True)}}
