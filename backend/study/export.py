"""Export the plan as a PDF (PyMuPDF) or an iCalendar (.ics) file."""
import textwrap, zlib
from datetime import date, datetime, timezone as tz
from accounts.models import get_daily_hours
from planner.models import AcademicTask
from planner.services import build_plan
from .joint import joint_plan
from .models import Subject


def collect(user, today=None):
    today, events, lines = today or date.today(), [], ["# EduPilot study plan", f"Generated {today}", ""]
    tasks = list(AcademicTask.objects.filter(user=user, status="pending").order_by("deadline"))
    lines.append("# Pending tasks")
    for t in tasks:
        lines.append(f"- {t.title} ({t.subject or 'no subject'}): due {t.deadline}, {t.est_hours:g}h, {t.priority}")
        events.append({"date": t.deadline, "title": f"Due: {t.title}"})
    if not tasks: lines.append("- none")
    exams = Subject.objects.filter(user=user, exam_date__gte=today).order_by("exam_date")
    if exams: lines += ["", "# Exams"] + [f"- {s.name}: {s.exam_date}" for s in exams]
    events += [{"date": s.exam_date, "title": f"Exam: {s.name}"} for s in exams]
    lines += ["", "# Day-by-day plan"]
    jp = joint_plan(user, today)
    if jp:
        for d in jp["days"]:
            lines.append(f"{d['date']}: " + "; ".join(f"{s['label']} ({s['hours']}h, {s['kind']})" for s in d["slots"]))
            events += [{"date": d["date"], "title": f"Study: {s['label']} ({s['hours']}h)"} for s in d["slots"]]
    else:
        for d in build_plan(list(tasks), daily_hours=get_daily_hours(user)):
            if d["slots"]:
                lines.append(f"{d['date']}: " + "; ".join(f"{s['task']} ({s['hours']}h)" for s in d["slots"]))
                events += [{"date": date.fromisoformat(d["date"]), "title": f"Study: {s['task']} ({s['hours']}h)"} for s in d["slots"]]
    return events, lines


def ics(events):
    esc = lambda s: s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    stamp, out = datetime.now(tz.utc).strftime("%Y%m%dT%H%M%SZ"), ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//EduPilot AI//EN", "CALSCALE:GREGORIAN"]
    for e in events:
        d = e["date"]; nxt = date.fromordinal(d.toordinal() + 1)
        out += ["BEGIN:VEVENT", f"UID:edupilot-{d:%Y%m%d}-{zlib.crc32(e['title'].encode())}@edupilot", f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{nxt:%Y%m%d}", f"SUMMARY:{esc(e['title'])}", "END:VEVENT"]
    return "\r\n".join(out + ["END:VCALENDAR"]) + "\r\n"


def pdf_bytes(lines):
    import fitz
    doc, page, y = fitz.open(), None, 0
    for line in lines:
        head = line.startswith("# ")
        for part in (textwrap.wrap(line[2:] if head else line, 95) or [""]):
            if page is None or y > 790: page, y = doc.new_page(), 50
            page.insert_text((50, y), part.encode("latin-1", "replace").decode("latin-1"), fontsize=14 if head else 10, fontname="hebo" if head else "helv")
            y += 20 if head else 14
    return doc.tobytes()
