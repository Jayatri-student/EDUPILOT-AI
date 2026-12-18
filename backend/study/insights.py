"""Confidence calibration and mistake-type summaries."""
from collections import Counter
from .models import StudentAnswer

LEVELS = {1: "Guessing", 2: "Fairly sure", 3: "Very sure"}
MISTAKE_LABELS = {"incomplete": "Incomplete answer", "missing_concept": "Missing concept", "wrong_terminology": "Wrong terminology"}


def insights(user):
    ans = list(StudentAnswer.objects.filter(user=user).select_related("topic"))
    levels = []
    for L in (1, 2, 3):
        xs = [a for a in ans if a.confidence == L]
        levels.append({"level": L, "label": LEVELS[L], "n": len(xs), "accuracy": round(100 * sum(a.score >= 0.5 for a in xs) / len(xs)) if xs else None})
    blind = Counter(a.topic.title for a in ans if a.confidence == 3 and a.score < 0.5)
    mist = Counter(a.mistake for a in ans if a.mistake)
    return {"total": len(ans), "rated": sum(1 for a in ans if a.confidence), "levels": levels,
            "blind_spots": [{"topic": k, "count": v} for k, v in blind.most_common(5)],
            "mistakes": [{"type": k, "label": MISTAKE_LABELS.get(k, k), "count": v} for k, v in mist.most_common()]}
