"""Syllabus parsing, answer evaluation, mastery and revision priorities. Everything is rule-based or labelled AI."""
import io, json, re
from datetime import date
from chatbot.llm import get_provider
from .models import StudentAnswer, Topic

UNIT_RE = re.compile(r"^\s*(unit|module|chapter)\s*[-–:.]?\s*([ivx\d]+)\s*[-–:.]?\s*(.*)$", re.I)


MAX_OCR_PAGES = 30
IMAGE_EXT = (".png", ".jpg", ".jpeg")


def extract_text(f):
    name, data = f.name.lower(), f.read()
    if name.endswith(IMAGE_EXT):
        from .ocr import ocr_image
        return ocr_image(data)
    if name.endswith(".pdf"):
        import fitz
        parts, scanned = [], 0
        for page in fitz.open(stream=data, filetype="pdf"):
            t = page.get_text()
            if len(t.strip()) < 20 and scanned < MAX_OCR_PAGES:  # no text layer: treat the page as a scan
                from .ocr import ocr_image
                parts.append(ocr_image(page.get_pixmap(dpi=150).tobytes("png"))); scanned += 1
            else:
                parts.append(t)
        return "\n".join(parts)
    if name.endswith(".txt"):
        return data.decode("utf-8", "ignore")
    import docx
    d = docx.Document(io.BytesIO(data))
    lines = [p.text for p in d.paragraphs]
    for t in d.tables:
        lines += [" : ".join(c.text for c in r.cells) for r in t.rows]
    return "\n".join(lines)


def parse_units(text):
    units, cur = [], None

    def add_topics(s):
        for piece in re.split(r"[,;•·●▪]|\s-\s", s):
            piece = piece.strip(" -–.:\t")
            if 3 <= len(piece) <= 80 and piece not in cur["topics"]:
                cur["topics"].append(piece)

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = UNIT_RE.match(line)
        if m:
            rest = m[3].strip()
            short = rest and len(rest) < 60 and "," not in rest
            cur = {"title": f"Unit {m[2].upper()}" + (f": {rest}" if short else ""), "topics": []}
            units.append(cur)
            if rest and not short:
                add_topics(rest)
        elif cur is not None:
            add_topics(line)
    return [u for u in units if u["topics"]]


def parse_json(raw):
    return json.loads(re.search(r"[\[{].*[\]}]", raw, re.S).group(0))


LEVELS = {"understand": "explain WHY or HOW it works, including what goes wrong without it",
          "apply": "give a short realistic scenario or small example the student must work through step by step",
          "analyse": "ask the student to compare with a related concept, find the flaw in a design, or justify a choice"}
TEMPLATES = {"understand": "Explain why '{t}' matters and what goes wrong without it. Support your answer with one example.",
             "apply": "A student has to use '{t}' in a small project. Describe one concrete situation where it is needed and work through how you would apply it, step by step.",
             "analyse": "Compare '{t}' with a closely related concept you have studied. When would you choose one over the other, and why?"}


def make_questions(topics, depth="deep"):
    """AI-written questions at higher thinking levels (apply / analyse), or templates at the same levels when no AI is connected."""
    levels = [("understand" if depth == "basic" else ["apply", "analyse", "understand"][i % 3]) for i in range(len(topics))]
    p = get_provider()
    if p:
        try:
            listing = "\n".join(f"{i}. {t.title} ({t.unit.subject.name}) - level: {levels[i]}" for i, t in enumerate(topics))
            system = ("You are a strict university examiner. Write ONE question per line below at the stated level. "
                      + " ".join(f"'{k}' means: {v}." for k, v in LEVELS.items())
                      + " Never write definition-only questions like 'What is X?'. Each must need 4-8 sentences to answer well and test understanding, not memory. "
                        'Reply ONLY JSON: [{"i":0,"q":"..."}]')
            qs = {d["i"]: d["q"] for d in parse_json(p.complete(system, [{"role": "user", "content": listing}]))}
            return [{"topic_id": t.id, "topic": t.title, "question": qs[i]} for i, t in enumerate(topics) if i in qs], "ai"
        except Exception:
            pass
    return [{"topic_id": t.id, "topic": t.title, "question": TEMPLATES[levels[i]].format(t=t.title)} for i, t in enumerate(topics)], "template"


_model = None
def semantic_similarity(a, b):
    """Optional (set SEMANTIC=1 and pip install sentence-transformers). Returns cosine similarity or None."""
    global _model
    import os
    if os.getenv("SEMANTIC") != "1": return None
    try:
        from sentence_transformers import SentenceTransformer, util
        _model = _model or SentenceTransformer("all-MiniLM-L6-v2")
        return float(util.cos_sim(_model.encode(a), _model.encode(b)))
    except Exception:
        return None


def evaluate(topic, question, answer):
    p = get_provider()
    if p:
        try:
            raw = p.complete('Grade a university student\'s answer. Reply ONLY JSON: {"score":0.0-1.0,"feedback":"2 short sentences","missing":["concepts wrong or missing"]}',
                             [{"role": "user", "content": f"Subject: {topic.unit.subject.name}\nTopic: {topic.title}\nQuestion: {question}\nAnswer: {answer}"}])
            d = parse_json(raw)
            return max(0.0, min(1.0, float(d["score"]))), d.get("feedback", ""), list(d.get("missing", [])), "ai"
        except Exception:
            pass
    words = {w for w in re.findall(r"[a-z]{4,}", topic.title.lower())}
    low = answer.lower()
    cover = len([w for w in words if w in low]) / len(words) if words else 0
    from .library import search
    ref = search(topic.unit.subject.user, topic.title, "notes", 1)
    sem = semantic_similarity(answer, ref[0][2]) if ref else None
    if sem is not None:
        return round(max(0.0, min(1.0, sem)), 2), "Estimated by semantic similarity to your own notes. Treat it as a hint, not a grade.", [], "semantic"
    score = round(0.5 * cover + 0.5 * min(len(answer.split()) / 40, 1), 2)
    return score, "Rough keyword-and-length estimate (no AI connected). Treat it as a hint, not a grade.", [w for w in words if w not in low], "fallback"


def classify_mistake(score, answer, missing, mode, topic):
    """Rule-based label for a weak answer (a hint, not a diagnosis)."""
    from .reasoning import toks
    if score >= 0.6: return ""
    if len(answer.split()) < 25: return "incomplete"
    if mode == "ai": return "missing_concept" if missing else "wrong_terminology"
    tt = toks(topic.title)
    return "missing_concept" if tt and not (tt & toks(answer)) else "wrong_terminology"


def save_answer(user, topic, question, answer, score, fb, missing, mode, conf=None):
    mistake = classify_mistake(score, answer, missing, mode, topic)
    StudentAnswer.objects.create(user=user, topic=topic, question=question, answer=answer, score=score, feedback=fb, missing=", ".join(missing),
                                 mode=mode, confidence=conf, mistake=mistake)
    topic.mastery = score if topic.mastery is None else round(0.6 * topic.mastery + 0.4 * score, 2)
    topic.attempts += 1
    topic.save()
    return {"score": score, "feedback": fb, "missing": missing, "mode": mode, "mastery": topic.mastery, "mistake": mistake, "blind_spot": conf == 3 and score < 0.5}


def record_answer(user, topic, question, answer, conf=None):
    score, fb, missing, mode = evaluate(topic, question, answer)
    return save_answer(user, topic, question, answer, score, fb, missing, mode, conf)


def priorities(user, limit=8):
    from collections import Counter
    today, out = date.today(), []
    bs = Counter(StudentAnswer.objects.filter(user=user, confidence=3, score__lt=0.5).values_list("topic_id", flat=True))  # blind spots
    for t in Topic.objects.filter(unit__subject__user=user).select_related("unit__subject"):
        s = t.unit.subject
        days = (s.exam_date - today).days if s.exam_date else None
        urg = 0.2 if days is None or days < 0 else 1.0 if days <= 3 else 0.7 if days <= 7 else 0.4 if days <= 14 else 0.2
        gap = 1 - (t.mastery if t.mastery is not None else 0.5)  # unassessed = unknown, treated as middling
        why = "Not assessed yet" if t.mastery is None else f"Mastery {round(t.mastery * 100)}% after {t.attempts} attempt(s)"
        if days is not None and days >= 0:
            why += f"; {s.name} exam in {days} day(s)"
        if bs.get(t.id): why += f"; blind spot: you were very sure but wrong {bs[t.id]} time(s)"
        out.append({"topic_id": t.id, "topic": t.title, "subject": s.name, "unit": t.unit.title, "score": round(gap * (0.5 + urg) * (1.5 if bs.get(t.id) else 1), 3), "reason": why})
    return sorted(out, key=lambda x: -x["score"])[:limit]


def weak_topics(user):
    res = []
    for t in Topic.objects.filter(unit__subject__user=user, attempts__gt=0, mastery__lt=0.6).select_related("unit__subject"):
        last = t.answers.order_by("-created_at").first()
        res.append({"topic": t.title, "subject": t.unit.subject.name, "mastery": t.mastery, "missing": last.missing if last else "", "feedback": last.feedback if last else ""})
    return sorted(res, key=lambda x: x["mastery"])
