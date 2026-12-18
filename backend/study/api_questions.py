
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import evaluation, qbank
from .models import Evaluation, Question, Subject, Topic


LABEL = {
    "pyq": "Previous Year Question",
    "notes_ai": "AI Generated from Notes",
    "pattern_ai": "AI Generated from PYQ Pattern",
}

def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def qdict(q):
    """Serialize a question, including its model answer."""

    return {
        "id": q.id,
        "text": q.text,
        "marks": q.marks,
        "marks_known": q.marks_known,
        "qtype": q.qtype,
        "source": q.source,
        "source_label": LABEL.get(q.source, q.source),
        "year": q.year,
        "difficulty": q.difficulty,

        "topic": q.topic.title if q.topic else "",
        "topic_id": q.topic_id,

        "subject": q.subject.name if q.subject else "",
        "subject_id": q.subject_id,

        "paper": q.document.title if q.document else "",

        "options": q.options,
        "reference_answer": q.reference_answer,

        "duplicate": bool(q.duplicate_of_id),
    }


def edict(e):
    return {
        "id": e.id,
        "question_id": e.question_id,
        "attempt": e.attempt,
        "marks": e.marks,
        "max": e.max_marks,
        "percent": (
            round(100 * e.marks / e.max_marks)
            if e.max_marks else 0
        ),
        "mode": e.mode,
        "details": e.details,
        "model_answer": e.model_answer,
        "time_taken": e.time_taken,
        "created_at": e.created_at,
        "answer": e.answer,
    }


@api_view(["GET"])
def questions(request):

    mine = Question.objects.filter(user=request.user)

    qs = mine.select_related(
        "topic",
        "subject",
        "document"
    )

    params = request.query_params

    filters = (
        ("id", "id"),
        ("subject", "subject_id"),
        ("topic", "topic_id"),
        ("marks", "marks"),
        ("year", "year"),
        ("source", "source"),
    )

    for key, field in filters:
        if params.get(key):
            qs = qs.filter(**{field: params[key]})

    if params.get("q"):
        qs = qs.filter(text__icontains=params["q"])

    if params.get("duplicates") != "1":
        qs = qs.filter(duplicate_of__isnull=True)

    limit = _int(params.get("limit"), 1, 200, 50)

    return Response({
        "total": qs.count(),

        "questions": [
            qdict(q)
            for q in qs.order_by(
                "-source",
                "-year",
                "id"
            )[:limit]
        ],

        "facets": {
            "years": sorted(
                {
                    y for y in mine.values_list(
                        "year",
                        flat=True
                    ) if y
                },
                reverse=True
            ),

            "marks": sorted(
                set(mine.values_list("marks", flat=True))
            ),

            "counts": {
                source: mine.filter(
                    source=source,
                    duplicate_of__isnull=True
                ).count()
                for source in LABEL
            },

            "duplicates": mine.filter(
                duplicate_of__isnull=False
            ).count(),
        }
    })


@api_view(["PATCH"])
def question_detail(request, pk):

    q = Question.objects.filter(
        pk=pk,
        user=request.user
    ).select_related("topic", "subject").first()

    if not q:
        return Response(
            {"error": "Question not found."},
            status=404
        )

    if "topic_id" in request.data:

        topic_id = request.data["topic_id"]

        if topic_id:
            topic = Topic.objects.filter(
                pk=topic_id,
                unit__subject__user=request.user
            ).select_related("unit__subject").first()

            if not topic:
                return Response(
                    {"error": "Invalid topic."},
                    status=400
                )

            q.topic = topic
            q.subject = topic.unit.subject

        else:
            q.topic = None

    if "marks" in request.data:

        q.marks = _int(
            request.data["marks"],
            1,
            25,
            q.marks
        )

        q.marks_known = True

    q.save()

    return Response(qdict(q))


@api_view(["POST"])
def rescan(request):

    added = qbank.import_pyqs(request.user)

    return Response({
        "added": added,
        "message": f"{added} new PYQ questions imported."
    })


@api_view(["POST"])
def generate(request):

    data = request.data

    subject = Subject.objects.filter(
        pk=data.get("subject_id") or 0,
        user=request.user
    ).first()

    if not subject:
        return Response(
            {"error": "Please select a valid subject."},
            status=400
        )

    topic = None

    if data.get("topic_id"):

        topic = Topic.objects.filter(
            pk=data.get("topic_id"),
            unit__subject__user=request.user
        ).select_related("unit__subject").first()

        if not topic:
            return Response(
                {"error": "Please select a valid topic."},
                status=400
            )

        if topic.unit.subject_id != subject.id:
            return Response(
                {
                    "error": (
                        "The selected topic does not "
                        "belong to the selected subject."
                    )
                },
                status=400
            )

    kind = data.get("kind", "short")
    basis = data.get("basis", "notes")

    if kind not in qbank.KINDS:
        return Response(
            {"error": "Invalid question type."},
            status=400
        )

    if basis not in ("notes", "pattern"):
        return Response(
            {"error": "Invalid generation basis."},
            status=400
        )

    marks = _int(data.get("marks"), 1, 25, 5)
    count = _int(data.get("count"), 1, 20, 10)

    generated, error = qbank.generate(
        user=request.user,
        subject=subject,
        topic=topic,
        kind=kind,
        marks=marks,
        count=count,
        basis=basis
    )

    return Response(
        {
            "questions": [
                qdict(q) for q in generated
            ],
            "generated_count": len(generated),
            "requested_count": count,
            "error": error,
        },
        status=200 if generated else 400
    )


@api_view(["POST"])
def evaluate(request):

    question = Question.objects.filter(
        pk=request.data.get("question_id") or 0,
        user=request.user
    ).select_related(
        "topic",
        "subject"
    ).first()

    answer = (
        request.data.get("answer") or ""
    ).strip()

    if not question or not 5 <= len(answer) <= 6000:
        return Response(
            {
                "error": (
                    "Choose a question and write an answer "
                    "(5 to 6000 characters)."
                )
            },
            status=400
        )

    previous = Evaluation.objects.filter(
        pk=request.data.get("previous_id") or 0,
        user=request.user,
        question=question
    ).first()

    ev = evaluation.evaluate_answer(
        request.user,
        question,
        answer,
        _int(
            request.data.get("time_taken"),
            0,
            36000,
            None
        ),
        previous
    )

    output = edict(ev)

    if previous:
        output["previous"] = {
            "marks": previous.marks,
            "max": previous.max_marks,
            "attempt": previous.attempt,
            "delta": round(
                ev.marks - previous.marks,
                1
            ),
        }

    return Response(output)


@api_view(["GET"])
def evaluations(request):

    qs = Evaluation.objects.filter(
        user=request.user
    )

    question_id = request.query_params.get("question_id")

    if question_id:
        return Response([
            edict(e)
            for e in qs.filter(
                question_id=question_id
            ).order_by("attempt")
        ])

    return Response([
        {
            **edict(e),
            "question": e.question.text[:120]
        }
        for e in qs.select_related(
            "question"
        ).order_by("-created_at")[:30]
    ])
