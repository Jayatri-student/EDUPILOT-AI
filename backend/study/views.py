from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Subject, Topic, Unit
from . import services
from .ocr import OCRUnavailable

def _depth(request):
    return "basic" if request.data.get("depth") == "basic" else "deep"


MAX_BYTES = 20 * 1024 * 1024  # scans are large


def tree(s):
    return {"id": s.id, "name": s.name, "exam_date": s.exam_date, "units": [
        {"id": u.id, "title": u.title, "topics": [{"id": t.id, "title": t.title, "mastery": t.mastery, "attempts": t.attempts} for t in u.topics.all()]}
        for u in s.units.all()]}


@api_view(["GET"])
def subjects(request):
    return Response([tree(s) for s in Subject.objects.filter(user=request.user).prefetch_related("units__topics")])


@api_view(["PATCH", "DELETE"])
def subject_detail(request, pk):
    s = Subject.objects.filter(pk=pk, user=request.user).first()
    if not s:
        return Response({"error": "Not found"}, status=404)
    if request.method == "DELETE":
        s.delete()
        return Response(status=204)
    s.exam_date = request.data.get("exam_date") or None
    s.save()
    return Response(tree(s))


@api_view(["POST"])
def upload(request):
    f, name = request.FILES.get("file"), (request.data.get("name") or "").strip()
    if not f or not name:
        return Response({"error": "Give the subject a name and choose a PDF or DOCX file."}, status=400)
    if not f.name.lower().endswith((".pdf", ".docx") + services.IMAGE_EXT):
        return Response({"error": "Only .pdf, .docx, .png or .jpg files are supported."}, status=400)
    if f.size > MAX_BYTES:
        return Response({"error": "File is larger than 20 MB."}, status=400)
    try:
        text = services.extract_text(f)
    except OCRUnavailable as e:
        return Response({"error": str(e)}, status=400)
    except Exception:
        return Response({"error": "Couldn't read that file. Is it a valid PDF/DOCX/image?"}, status=400)
    units = services.parse_units(text)
    note = ""
    if not units:
        return Response({"error": "No 'Unit 1 / Module 1' headings with topics were found. Check the file's layout."}, status=400)
    s = Subject.objects.create(user=request.user, name=name[:120])
    for i, u in enumerate(units):
        un = Unit.objects.create(subject=s, title=u["title"][:200], order=i)
        Topic.objects.bulk_create([Topic(unit=un, title=t[:200]) for t in u["topics"]])
    return Response(tree(s), status=201)


@api_view(["POST"])
def topics(request):
    u = Unit.objects.filter(pk=request.data.get("unit_id"), subject__user=request.user).first()
    title = (request.data.get("title") or "").strip()
    if not u or not title:
        return Response({"error": "Unit and topic title are required."}, status=400)
    Topic.objects.create(unit=u, title=title[:200])
    return Response(tree(u.subject), status=201)


@api_view(["PATCH", "DELETE"])
def topic_detail(request, pk):
    t = Topic.objects.filter(pk=pk, unit__subject__user=request.user).first()
    if not t:
        return Response({"error": "Not found"}, status=404)
    if request.method == "DELETE":
        t.delete()
        return Response(status=204)
    t.title = (request.data.get("title") or t.title)[:200]
    t.save()
    return Response({"ok": True})



@api_view(["POST"])
def quiz(request):
    t = Topic.objects.filter(
        pk=request.data.get("topic_id"),
        unit__subject__user=request.user
    ).select_related("unit__subject").first()

    if not t:
        return Response({"error": "Topic not found"}, status=404)

    # Generate a fresh question using Gemini and the uploaded notes.
    from .qbank import generate as generate_questions

    generated, error = generate_questions(
        user=request.user,
        subject=t.unit.subject,
        topic=t,
        kind="short",
        marks=5,
        count=1,
        basis="notes"
    )

    if error or not generated:
        return Response(
            {"error": error or "No questions could be generated from your notes."},
            status=503
        )

    # Convert Question model objects into the format expected by React.
    questions = [
        {
            "topic_id": t.id,
            "topic": t.title,
            "question": q.text
        }
        for q in generated
    ]

    return Response({
        "questions": questions,
        "mode": "ai"
    })



@api_view(["POST"])
def answer(request):
    t = Topic.objects.filter(pk=request.data.get("topic_id"), unit__subject__user=request.user).select_related("unit__subject").first()
    a = (request.data.get("answer") or "").strip()
    if not t or not a or len(a) > 5000:
        return Response({"error": "A topic and an answer (up to 5000 characters) are required."}, status=400)
    conf = request.data.get("confidence")
    conf = int(conf) if str(conf) in ("1", "2", "3") else None
    return Response(services.record_answer(request.user, t, request.data.get("question", ""), a, conf))


@api_view(["POST"])
def mock(request):
    ids = [p["topic_id"] for p in services.priorities(request.user, 200)
           if Subject.objects.filter(pk=request.data.get("subject_id"), user=request.user, units__topics__id=p["topic_id"]).exists()][:5]
    ts = list(Topic.objects.filter(id__in=ids).select_related("unit__subject"))
    if not ts:
        return Response({"error": "That subject has no topics yet."}, status=400)
    qs, mode = services.make_questions(ts, _depth(request))
    return Response({"questions": qs, "mode": mode})


@api_view(["GET"])
def revision(request):
    return Response({"priorities": services.priorities(request.user), "weak": services.weak_topics(request.user)})


from .models import Document
from .intelligence import daily_brief


@api_view(["GET"])
def brief(request):
    return Response(daily_brief(request.user))


@api_view(["GET", "POST"])
def docs(request):
    if request.method == "GET":
        return Response([{"id": d.id, "kind": d.kind, "title": d.title, "subject": d.subject.name if d.subject else "", "university": d.university, "year": d.year}
                         for d in Document.objects.filter(user=request.user).order_by("-created_at")])
    f, kind = request.FILES.get("file"), request.data.get("kind")
    if not f or kind not in ("notes", "pyq"):
        return Response({"error": "Choose a file and whether it is notes or a previous-year paper."}, status=400)
    if not f.name.lower().endswith((".pdf", ".docx", ".txt") + services.IMAGE_EXT) or f.size > MAX_BYTES:
        return Response({"error": "Only .pdf, .docx, .txt, .png or .jpg files up to 20 MB."}, status=400)
    try:
        text = services.extract_text(f)[:200000]
    except OCRUnavailable as e:
        return Response({"error": str(e)}, status=400)
    except Exception:
        return Response({"error": "Couldn't read that file."}, status=400)
    if len(text.strip()) < 20:
        return Response({"error": "No readable text found, even after OCR. Try a clearer, straighter scan."}, status=400)
    sub = Subject.objects.filter(pk=request.data.get("subject_id") or 0, user=request.user).first()
    Document.objects.create(user=request.user, subject=sub, kind=kind, title=(request.data.get("title") or f.name)[:200],
                            university=(request.data.get("university") or "")[:100], year=(request.data.get("year") or "")[:10], text=text)
    return Response({"ok": True}, status=201)


@api_view(["DELETE"])
def doc_delete(request, pk):
    Document.objects.filter(pk=pk, user=request.user).delete()
    return Response(status=204)


from django.http import HttpResponse
from . import export, flashcards, progress as prog


@api_view(["POST"])
def flashcards_view(request):
    n = _count(request.data.get("n"), 8)
    cards, mode = flashcards.make_cards(request.user, request.data.get("subject_id") or None, request.data.get("topic_id") or None, n)
    return Response({"cards": cards, "mode": mode, "requested": n})


@api_view(["GET"])
def progress_view(request):
    return Response(prog.progress(request.user))


@api_view(["GET"])
def reminders_view(request):
    return Response(prog.reminders(request.user))


@api_view(["GET"])
def export_ics(request):
    r = HttpResponse(export.ics(export.collect(request.user)[0]), content_type="text/calendar")
    r["Content-Disposition"] = 'attachment; filename="study-plan.ics"'
    return r


@api_view(["GET"])
def export_pdf(request):
    r = HttpResponse(export.pdf_bytes(export.collect(request.user)[1]), content_type="application/pdf")
    r["Content-Disposition"] = 'attachment; filename="study-plan.pdf"'
    return r


import csv, io


@api_view(["GET"])
def export_events(request):
    return Response([{"date": str(e["date"]), "title": e["title"]} for e in export.collect(request.user)[0]])


@api_view(["GET"])
def export_csv(request):
    """Google Calendar CSV import format (Subject, Start Date, All Day Event)."""
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["Subject", "Start Date", "All Day Event"])
    for e in export.collect(request.user)[0]: w.writerow([e["title"], e["date"].strftime("%m/%d/%Y"), "True"])
    r = HttpResponse(buf.getvalue(), content_type="text/csv")
    r["Content-Disposition"] = 'attachment; filename="study-plan.csv"'
    return r


def _count(v, default):
    try: return max(1, min(30, int(v)))
    except (TypeError, ValueError): return default


@api_view(["POST"])
def pyqs_view(request):
    from . import library
    n, sid, tid = _count(request.data.get("n"), 5), request.data.get("subject_id") or None, request.data.get("topic_id") or None
    topic = Topic.objects.filter(pk=tid, unit__subject__user=request.user).first() if tid else None
    qs, total = library.pyq_questions(request.user, topic.title if topic else "", sid, n)
    generated = []
    if len(qs) < n and request.data.get("fill"):
        titles = [topic.title] if topic else [p["topic"] for p in services.priorities(request.user, 5)]
        generated = library.ai_questions(titles, n - len(qs), qs)
    return Response({"questions": qs + generated, "requested": n, "available": total, "generated": len(generated)})


from . import explain as ex, insights as ins, mockpaper as mp


@api_view(["GET"])
def insights_view(request):
    return Response(ins.insights(request.user))


@api_view(["POST"])
def mockpaper_view(request):
    s = Subject.objects.filter(pk=request.data.get("subject_id") or 0, user=request.user).first()
    if not s: return Response({"error": "Choose a subject first."}, status=400)
    res = mp.build(request.user, s)
    return Response(res if res else {"error": "That subject has no topics yet."}, status=200 if res else 400)


@api_view(["POST"])
def mockpaper_grade(request):
    out, got, total = [], 0.0, 0
    for it in (request.data.get("answers") or [])[:10]:
        t = Topic.objects.filter(pk=it.get("topic_id"), unit__subject__user=request.user).select_related("unit__subject").first()
        marks = max(1, min(25, int(it.get("marks") or 1))); total += marks
        ans = (it.get("answer") or "").strip()[:5000]
        if not t or not ans:
            out.append({"topic": t.title if t else "?", "marks": marks, "got": 0, "feedback": "No answer.", "mistake": "", "mode": ""}); continue
        r = services.record_answer(request.user, t, it.get("question", ""), ans)
        g = round(r["score"] * marks, 1); got += g
        out.append({"topic": t.title, "marks": marks, "got": g, "feedback": r["feedback"], "mistake": r["mistake"], "mode": r["mode"]})
    return Response({"results": out, "got": round(got, 1), "total": total})


@api_view(["POST"])
def explain_view(request):
    t = Topic.objects.filter(pk=request.data.get("topic_id"), unit__subject__user=request.user).select_related("unit__subject").first()
    text = (request.data.get("explanation") or "").strip()
    if not t or len(text) < 20 or len(text) > 5000:
        return Response({"error": "Choose a topic and explain it in at least a couple of sentences."}, status=400)
    return Response(ex.explain_back(request.user, t, text))
