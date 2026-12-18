"""Phase 8: today's brief, built from the joint A* plan (deadlines, exams, mastery, root causes, marks, notes, reviews)."""
from datetime import date
from accounts.models import get_daily_hours
from planner.models import AcademicTask
from planner.services import analyse
from .joint import joint_plan
from .models import Subject, Topic
from .reasoning import trace_gaps


def daily_brief(user, today=None):
    today = today or date.today()
    tasks, dh, sections = list(AcademicTask.objects.filter(user=user)), get_daily_hours(user), []
    jp = joint_plan(user, today)
    td = next((d for d in jp["days"] if d["date"] == today), None) if jp else None
    if td:
        dl = [s for s in td["slots"] if s["kind"] == "task"]; st = [s for s in td["slots"] if s["kind"] != "task"]
        if dl: sections.append("**Deadline work today**\n\n" + "\n".join(f"- {s['label']} ({s['hours']}h)" for s in dl))
        if st:
            sections.append("**Study blocks**" + (" (short 25-minute focus sessions, since your week is heavy)" if jp["overloaded"] else "") + "\n\n"
                            + "\n".join(f"- {s['hours']}h: **{s['label']}**: {s['reason']}" for s in st))
    elif any(t.status == "pending" for t in tasks) and not jp:
        sections.append("**Deadline work**\n\n- See the Planner page for your pending tasks.")
    risk = analyse(tasks, daily_hours=dh)["at_risk"][:2]
    if risk: sections.append("**At risk**\n\n" + "\n".join(f"- {c['task']} (due {c['deadline']}): {c['reason']}" for c in risk))
    gaps = trace_gaps(user, 3)
    if gaps: sections.append("**Root causes**\n\n" + "\n".join(f"- *{g['weak']}* is weak mainly because *{g['root']}*, one of its prerequisites, is weak" for g in gaps))
    exams = [f"- {s.name}: {(s.exam_date - today).days} day(s) left" for s in Subject.objects.filter(user=user, exam_date__gte=today).order_by("exam_date")]
    if exams: sections.append("**Exams**\n\n" + "\n".join(exams))
    total = Topic.objects.filter(unit__subject__user=user).count()
    seen = Topic.objects.filter(unit__subject__user=user, attempts__gt=0)
    avg = round(sum(t.mastery for t in seen) / len(seen) * 100) if seen else None
    return {"markdown": "\n\n".join(sections) or "Nothing pending. Add tasks or upload a syllabus to get recommendations.",
            "coverage": {"assessed": seen.count(), "total": total, "avg_mastery": avg}}
