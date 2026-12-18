"""Joint planner: deadlines + revision + spaced reviews in ONE A* search, with root-cause and marks-aware revision choice."""
import math
from datetime import date, timedelta
from django.utils import timezone
from accounts.models import get_daily_hours
from planner.models import AcademicTask
from planner.services import PRIORITY_WEIGHT
from .library import marks_by_topic, notes_topics, pyq_freq
from .models import Subject, Topic
from .planning import astar_plan, greedy_cost
from .reasoning import trace_gaps
from .services import priorities


def due_reviews(user):
    """Spaced repetition: re-review after 1 / 3 / 7 days depending on mastery (weak / medium / strong)."""
    today, out = timezone.localdate(), []
    for t in Topic.objects.filter(unit__subject__user=user, attempts__gt=0):
        last = t.answers.order_by("-created_at").first()
        if last and today >= timezone.localtime(last.created_at).date() + timedelta(days=1 if t.mastery < 0.5 else 3 if t.mastery < 0.75 else 7):
            out.append({"topic": t.title, "topic_id": t.id})
    return out


def joint_plan(user, today=None, horizon=7):
    today = today or date.today()
    if not Subject.objects.filter(user=user).exists(): return None
    dh = get_daily_hours(user); daily = max(1, int(dh)); items = []
    for t in AcademicTask.objects.filter(user=user, status="pending"):
        items.append(dict(name=t.title, hours=max(1, math.ceil(t.est_hours)), due=(t.deadline - today).days, weight=PRIORITY_WEIGHT[t.priority], kind="task", why=f"due {t.deadline}"))
    overloaded = sum(i["hours"] for i in items) > 0.75 * daily * horizon  # heavy week: fewer, shorter revision blocks
    exam = {s.name: s.exam_date for s in Subject.objects.filter(user=user)}
    marks = marks_by_topic(user); mtot = sum(marks.values()); notes, freq = notes_topics(user), pyq_freq(user)
    gaps = trace_gaps(user, 10)
    root_of, causes = {g["weak"]: g["root"] for g in gaps}, {}
    for g in gaps: causes.setdefault(g["root"], []).append(g["weak"])
    pr = priorities(user, 40); byname = {p["topic"]: p for p in pr}; cands, seen = [], set()
    for p in pr:
        extra, r = "", root_of.get(p["topic"])
        if r and r in byname: p = byname[r]
        if p["topic_id"] in seen: continue
        seen.add(p["topic_id"]); share = marks.get(p["topic_id"], 0) / mtot if mtot else 0
        cands.append((p["score"] + 0.3 * share, p, extra, share))
    for sc, p, extra, share in sorted(cands, key=lambda x: -x[0])[: 3 if overloaded else 6]:
        why = [p["reason"]]
        if p["topic"] in causes: why.append("root cause of: " + ", ".join(causes[p["topic"]]))
        if p["topic_id"] in marks: why.append(f"about {marks[p['topic_id']]:g} marks per paper in your uploaded papers")
        n, tot = freq.get(p["topic_id"], (0, 0))
        if tot: why.append(f"in {n} of {tot} papers")
        if p["topic_id"] in notes: why.append("you have notes on it")
        d = exam.get(p["subject"]); days = (d - today).days if d and d >= today else horizon - 1
        big = share >= 0.15
        items.append(dict(name=p["topic"], hours=1 + (1 if big and not overloaded else 0), due=min(days, horizon - 1),
                          weight=max(1, round(p["score"] * 3)) + (1 if big else 0), kind="revise", why="; ".join(why)))
    if not overloaded:
        items += [dict(name=f"Review: {r['topic']}", hours=1, due=2, weight=1, kind="review", why="spaced repetition: due for a refresh") for r in due_reviews(user)[:2]]
    if not items or sum(i["hours"] for i in items) > 60: return None
    tup = [(i["name"], i["hours"], i["due"], i["weight"]) for i in items]
    res = astar_plan(tup, daily)
    if not res: return None
    seq, cost, n = res; days = {}
    for k, i in enumerate(seq): days.setdefault(k // daily, {})[i] = days.get(k // daily, {}).get(i, 0) + 1
    out = [{"date": today + timedelta(days=d), "slots": [{"label": items[i]["name"], "hours": h, "kind": items[i]["kind"], "reason": items[i]["why"]} for i, h in v.items()]} for d, v in sorted(days.items())]
    base = lambda key: greedy_cost(tup, daily, sorted(range(len(items)), key=key))
    return {"days": out, "cost": cost, "expanded": n, "overloaded": overloaded, "daily_hours": dh,
            "edf": base(lambda i: (items[i]["due"], -items[i]["weight"])),
            "tasks_first": base(lambda i: (items[i]["kind"] != "task", items[i]["due"], -items[i]["weight"]))}


def format_joint(jp):
    head = f"**Joint study plan** (deadlines + revision + reviews in one A* search, {jp['daily_hours']:g}h/day)"
    if jp["overloaded"]:
        head += "\n\n> Your week is heavy, so I limited revision to your biggest gaps. Use short 25-minute focus sessions with 5-minute breaks."
    body = "\n\n".join(f"**{d['date']}**: " + "; ".join(f"{s['label']} ({s['hours']}h, {s['kind']})" for s in d["slots"]) for d in jp["days"][:7])
    return (f"{head}\n\n{body}\n\n*A* expanded {jp['expanded']} states. Weighted lateness {jp['cost']} "
            f"(deadline-order baseline {jp['edf']}, tasks-then-revision baseline {jp['tasks_first']}). Lower is better.*")
