import time
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import ChatMessage, Conversation
from .orchestrator import respond


TECH = {
    "ADD_TASK": "Rule-based intent + date parsing", "ADD_TASK_NEEDS_DATE": "Agent follow-up question (context)", "CREATE_STUDY_PLAN": "A* search (joint planner)",
    "CHECK_CONFLICTS": "Capacity vs deadline check", "EXPLAIN_REASONING": "Backward chaining over FOL rules", "ROOT_CAUSE": "Backward chaining + prerequisite graph",
    "FIND_TOPIC": "BFS + A* over the syllabus graph", "EXAM_PREP_STEPS": "Goal-based planning", "REVISION": "Heuristic topic ranking",
    "DAILY_BRIEF": "A* plan + rule inference", "FIND_PYQ": "Retrieval from your uploaded papers", "NOTES_QA": "Retrieval from your notes + LLM",
    "FLASHCARDS": "Retrieval from notes + LLM or cloze", "INSIGHTS": "Confidence calibration analysis", "PROGRESS": "Activity analysis",
    "REMINDERS": "Date-based rules", "IDENTIFY_WEAK_TOPICS": "Mastery model", "GENERAL_ACADEMIC_QUERY": "LLM with your stored context",
}


def _msg(m):
    return {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at, "technique": TECH.get(m.intent, "") if m.role == "assistant" else ""}


@api_view(["GET"])
def conversations(request):
    qs = Conversation.objects.filter(user=request.user).order_by("-created_at")
    return Response([{"id": c.id, "title": c.title} for c in qs])


@api_view(["GET", "DELETE"])
def conversation_detail(request, pk):
    try:
        c = Conversation.objects.get(pk=pk, user=request.user)
    except Conversation.DoesNotExist:
        return Response({"error": "Not found"}, status=404)
    if request.method == "DELETE":
        c.delete()
        return Response(status=204)
    return Response([_msg(m) for m in c.messages.all()])


@api_view(["POST"])
def send(request):
    text = (request.data.get("message") or "").strip()
    if not text or len(text) > 4000:
        return Response({"error": "Message must be 1-4000 characters."}, status=400)
    cid = request.data.get("conversation_id")
    conv = Conversation.objects.filter(pk=cid, user=request.user).first() if cid else None
    if not conv:
        conv = Conversation.objects.create(user=request.user, title=text[:60])
    history = list(conv.messages.all())
    ChatMessage.objects.create(conversation=conv, role="user", content=text)
    t0 = time.perf_counter()
    intent, reply = respond(request.user, text, history)
    ms = int((time.perf_counter() - t0) * 1000)
    m = ChatMessage.objects.create(conversation=conv, role="assistant", content=reply, intent=intent)
    return Response({"conversation_id": conv.id, "title": conv.title, "reply": _msg(m), "intent": intent, "ms": ms})
