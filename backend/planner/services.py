"""Rule-based scheduling (no ML claims). Earliest-deadline-first with a daily study-hour budget."""
from datetime import date, timedelta

DAILY_HOURS = 4  # default study hours per day; later: read from the student's profile
PRIORITY_WEIGHT = {"high": 3, "medium": 2, "low": 1}


def analyse(tasks, today=None, daily_hours=DAILY_HOURS):
    today = today or date.today()
    pending = sorted([t for t in tasks if t.status == "pending"], key=lambda t: t.deadline)
    conflicts, cumulative, overdue = [], 0.0, []
    for t in pending:
        days_left = (t.deadline - today).days
        if days_left < 0:
            overdue.append(t)
            continue
        cumulative += t.est_hours
        capacity = (days_left + 1) * daily_hours  # today counts as a working day
        if cumulative > capacity:
            conflicts.append({
                "task": t.title, "deadline": str(t.deadline),
                "reason": f"Work due up to this deadline totals {cumulative:g}h, "
                          f"but only about {capacity:g}h is available at {daily_hours}h/day.",
            })
    by_day = {}
    for t in pending:
        by_day.setdefault(str(t.deadline), []).append(t.title)
    clustered = [{"date": d, "tasks": n} for d, n in by_day.items() if len(n) >= 2]
    return {
        "pending": len(pending), "total_hours": round(sum(t.est_hours for t in pending), 1),
        "overdue": [t.title for t in overdue], "at_risk": conflicts, "same_day_deadlines": clustered,
        "daily_hours_assumed": daily_hours,
    }


def build_plan(tasks, days=7, today=None, daily_hours=DAILY_HOURS):
    """Greedy EDF: fill each day's budget with the most urgent remaining work."""
    today = today or date.today()
    remaining = {t.id: t.est_hours for t in tasks if t.status == "pending" and t.deadline >= today}
    order = sorted([t for t in tasks if t.id in remaining], key=lambda t: (t.deadline, -PRIORITY_WEIGHT[t.priority]))
    plan = []
    for i in range(days):
        budget, slots = daily_hours, []
        for t in order:
            if budget <= 0:
                break
            if remaining[t.id] > 0:
                h = min(budget, remaining[t.id])
                slots.append({"task": t.title, "hours": round(h, 1), "due": str(t.deadline)})
                remaining[t.id] -= h
                budget -= h
        plan.append({"date": str(today + timedelta(days=i)), "slots": slots})
    return plan
