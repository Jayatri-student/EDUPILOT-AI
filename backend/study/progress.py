"""Study streak, weekly summary and in-app exam/deadline reminders."""
from datetime import timedelta
from django.utils import timezone
from accounts.models import Profile
from planner.models import AcademicTask
from .models import StudentAnswer, Subject


def progress(user, today=None):
    today = today or timezone.localdate()
    answers = list(StudentAnswer.objects.filter(user=user))
    days = {timezone.localtime(a.created_at).date() for a in answers}
    d, streak = (today if today in days else today - timedelta(days=1)), 0
    while d in days: streak += 1; d -= timedelta(days=1)
    best = run = 0
    for x in sorted(days):
        run = run + 1 if (x - timedelta(days=1)) in days else 1
        best = max(best, run)
    week = [a for a in answers if timezone.localtime(a.created_at).date() > today - timedelta(days=7)]
    return {"streak": streak, "best_streak": best, "answers_week": len(week),
            "avg_score": round(100 * sum(a.score for a in week) / len(week)) if week else None,
            "topics_week": len({a.topic_id for a in week}), "active_days_week": len({d for d in days if d > today - timedelta(days=7)}),
            "tasks_done": AcademicTask.objects.filter(user=user, status="done").count(),
            "tasks_pending": AcademicTask.objects.filter(user=user, status="pending").count()}


def reminders(user, today=None):
    today = today or timezone.localdate()
    if not Profile.objects.get_or_create(user=user)[0].notify_deadlines: return {"enabled": False, "items": []}
    items = []
    for s in Subject.objects.filter(user=user, exam_date__gte=today).order_by("exam_date"):
        n = (s.exam_date - today).days
        if n <= 14:
            items.append({"level": "urgent" if n <= 3 else "info", "text": f"{s.name} exam is " + ("today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days") + f" ({s.exam_date})"})
    for t in AcademicTask.objects.filter(user=user, status="pending").order_by("deadline"):
        n = (t.deadline - today).days
        if n <= 2:
            items.append({"level": "urgent", "text": f"{t.title} is " + (f"overdue by {-n} day(s)" if n < 0 else "due today" if n == 0 else "due tomorrow" if n == 1 else "due in 2 days")})
    return {"enabled": True, "items": items}
