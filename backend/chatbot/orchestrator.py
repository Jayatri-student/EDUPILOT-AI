"""Academic Intelligence Orchestrator: detect intent -> fetch the student's data -> call a service -> reply."""
import re
from datetime import date, timedelta
from planner.models import AcademicTask
from accounts.models import get_daily_hours
from planner.services import analyse, build_plan
from .llm import get_provider, FALLBACK_NOTE

# Intents for modules not built yet are detected so the bot can say so honestly.
RULES = [
    ("ADD_TASK", r"\b(add|create|new)\b.*\b(assignment|task|record|project|exam|lab|deadline)\b"),
    ("FLASHCARDS", r"flash ?cards?"),
    ("PROGRESS", r"streak|weekly (progress|summary)|my progress|how am i doing"),
    ("INSIGHTS", r"blind spots?|overconfident|calibrat|confident but wrong|mistake types?|types of mistakes|what mistakes|my mistakes"),
    ("FIND_PYQ", r"\b(pyqs?|previous[- ]year|past papers?|question papers?|old papers?|vtu)\b"),
    ("EXPORT", r"\bexport\b|download my plan|calendar file|\.ics|\bpdf\b"),
    ("NOTES_QA", r"\bnotes?\b|my material"),
    ("ROOT_CAUSE", r"root[- ]?cause|underlying (gap|concept|weakness)|why am i (weak|failing|struggling|bad)|trace my"),
    ("REMINDERS", r"remind|countdown|days left|how many days"),
    ("EXPLAIN_REASONING", r"\bwhy\b|explain (your )?(reasoning|recommendation)|how did you"),
    ("CHECK_CONFLICTS", r"conflict|overload|too much|at risk|clash"),
    ("GENERATE_MOCK_TEST", r"mock|practice (test|questions)|quiz"),
    ("IDENTIFY_WEAK_TOPICS", r"weak|gap|misunderstand"),
    ("EXAM_PREP_STEPS", r"how (do|can|should) i prepare|roadmap|steps to"),
    ("FIND_TOPIC", r"\b(where|locate|find|search)\b"),
    ("DAILY_BRIEF", r"what should i (do|study|work on) today|today'?s plan|daily brief|my recommendations?"),
    ("REVISION", r"\b(study|revise|revision|not revised|syllabus topics)\b"),
    ("CREATE_STUDY_PLAN", r"plan|schedule|what should i (do|complete|start)|which .* first|today"),
    ("VIEW_TASKS", r"\b(show|list|view|my)\b.*\b(tasks|deadlines|assignments)\b|upcoming"),
    ("UPLOAD_SYLLABUS", r"syllabus"),
]


def detect_intent(text):
    t = text.lower()
    for name, pattern in RULES:
        if re.search(pattern, t):
            return name
    return "GENERAL_ACADEMIC_QUERY"


def _parse_date(text):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    t = text.lower()
    if "tomorrow" in t:
        return date.today() + timedelta(days=1)
    if "today" in t:
        return date.today()
    m = re.search(r"in (\d+) days?", t)
    return date.today() + timedelta(days=int(m[1])) if m else None


def _add_task(user, text):
    deadline = _parse_date(text)
    if not deadline:
        return ("I can add that. What's the deadline? Reply with something like "
                "`Add DBMS assignment due 2026-12-20, 3h` (date as YYYY-MM-DD, or say \"tomorrow\" / \"in 3 days\").")
    h = re.search(r"(\d+(?:\.\d+)?)\s*(h|hr|hrs|hours?)\b", text.lower())
    title = re.split(r"\b(due|by|deadline|on)\b", re.sub(r"^\s*(please\s+)?(add|create|new)\s+(my\s+)?", "", text, flags=re.I), flags=re.I)[0].strip(" ,.") or "Untitled task"
    prio = "high" if "high" in text.lower() or "urgent" in text.lower() else "medium"
    AcademicTask.objects.create(user=user, title=title[:200], deadline=deadline, est_hours=float(h[1]) if h else 2, priority=prio)
    note = "" if h else " I assumed **2 hours** since you didn't say; edit it in the Planner."
    return f"Added **{title}** due **{deadline}** (priority: {prio}).{note}"


def _format_plan(tasks, dh=4):
    plan = build_plan(tasks, daily_hours=dh)
    lines = []
    for d in plan:
        if d["slots"]:
            lines.append(f"**{d['date']}**: " + "; ".join(f"{s['task']} ({s['hours']}h)" for s in d["slots"]))
    return "\n\n".join(lines) or "You have no pending tasks. Nothing to schedule."


def _ai_error(e):
    n = type(e).__name__
    tips = {"RateLimitError": "The AI service is limiting requests (free-tier limit). Wait about a minute and try again. Questions about tasks, plans, conflicts, weak topics and reminders don't use the AI, so they still work instantly. You can also set `LLM_MODEL=gemini-flash-lite-latest` in `backend/.env`.",
            "AuthenticationError": "The AI key was rejected. Check `OPENAI_API_KEY` in `backend/.env`.",
            "PermissionDeniedError": "The AI key was rejected. Check `OPENAI_API_KEY` in `backend/.env`.",
            "NotFoundError": "The AI model name wasn't found. Check `LLM_MODEL` in `backend/.env`."}
    return tips.get(n, f"The AI provider returned an error (`{n}`). Try again in a moment.") + FALLBACK_NOTE


def respond(user, text, history):
    if len(history) >= 2 and history[-1].role == "assistant" and history[-1].intent == "ADD_TASK_NEEDS_DATE" and _parse_date(text):
        text = history[-2].content + " " + text  # CO1 context: complete the task we asked a follow-up about
    intent = detect_intent(text)
    tasks = list(AcademicTask.objects.filter(user=user))
    dh = get_daily_hours(user)
    if intent == "ADD_TASK":
        reply = _add_task(user, text)
        return ("ADD_TASK_NEEDS_DATE" if reply.startswith("I can add that") else intent), reply
    if intent == "VIEW_TASKS":
        pend = [t for t in tasks if t.status == "pending"]
        if not pend:
            return intent, "You have no pending tasks. Say *Add DBMS assignment due tomorrow, 3h* to create one."
        return intent, "**Your pending tasks**\n\n" + "\n".join(f"- {t.title} — due {t.deadline}, {t.est_hours:g}h, {t.priority}" for t in pend)
    if intent == "CHECK_CONFLICTS":
        a = analyse(tasks, daily_hours=dh)
        if not a["at_risk"] and not a["overdue"] and not a["same_day_deadlines"]:
            return intent, f"No conflicts found across {a['pending']} pending tasks (assuming {a['daily_hours_assumed']}h of study per day)."
        out = []
        out += [f"- **At risk:** {c['task']} (due {c['deadline']}). {c['reason']}" for c in a["at_risk"]]
        out += [f"- **Overdue:** {n}" for n in a["overdue"]]
        out += [f"- **Same-day deadlines on {c['date']}:** {', '.join(c['tasks'])}" for c in a["same_day_deadlines"]]
        return intent, "**Deadline check**\n\n" + "\n".join(out)
    if intent == "INSIGHTS":
        from study.insights import insights, MISTAKE_LABELS
        i = insights(user)
        if not i["total"]: return intent, "I have no practice answers from you yet. Answer some questions on the **Practice** page, and rate how sure you are, to see this."
        parts = []
        top = i["levels"][2]
        parts.append(f"**Confidence check:** when you chose *Very sure*, you were right {top['accuracy']}% of the time ({top['n']} answers)." if top["n"] else "**Confidence check:** rate your confidence on the Practice page to see how well it matches your results.")
        if i["blind_spots"]: parts.append("**Blind spots** (very sure but wrong; I revise these first)\n\n" + "\n".join(f"- {b['topic']}: {b['count']} time(s)" for b in i["blind_spots"]))
        if i["mistakes"]: parts.append("**Your mistake types** (rule-based labels)\n\n" + "\n".join(f"- {MISTAKE_LABELS[m['type']]}: {m['count']}" for m in i["mistakes"]))
        return intent, "\n\n".join(parts)
    if intent == "FLASHCARDS":
        from study.flashcards import make_cards
        m = re.search(r"(\d{1,2})", text); cards, mode = make_cards(user, n=min(max(int(m[1]), 1), 30) if m else 5)
        if not cards: return intent, "I need notes to make flashcards from. Upload them on the **Library** page (and add a syllabus so I can pick topics)."
        tag = "" if mode == "ai" else "\n\n> *Fill-in-the-blank cards (no AI connected).*"
        return intent, "**Flashcards from your notes**\n\n" + "\n\n".join(f"**{i+1}.** {c['q']}\n\n*Answer:* {c['a']}" for i, c in enumerate(cards)) + tag + "\n\nOpen the **Flashcards** page to flip through them or take a quiz."
    if intent == "PROGRESS":
        from study.progress import progress
        p = progress(user)
        return intent, (f"**Study streak:** {p['streak']} day(s) (best {p['best_streak']}). A day counts when you answer at least one practice question.\n\n"
                        f"**Last 7 days:** {p['answers_week']} answers on {p['topics_week']} topics across {p['active_days_week']} active days"
                        + (f", average score {p['avg_score']}%" if p["avg_score"] is not None else "") + f".\n\n**Tasks:** {p['tasks_done']} done in total, {p['tasks_pending']} pending.")
    if intent == "REMINDERS":
        from study.progress import reminders
        r = reminders(user)
        if not r["enabled"]: return intent, "Reminders are turned off in **Settings**."
        return intent, ("**Reminders**\n\n" + "\n".join(f"- {i['text']}" for i in r["items"])) if r["items"] else "No exams within 14 days and nothing due in the next 2 days."
    if intent == "EXPORT":
        return intent, "Open the **Planner** page and use **Export PDF** or **Export calendar** (.ics works with Google Calendar, Outlook and Apple Calendar). I can't send files through chat."
    if intent == "ROOT_CAUSE":
        from study.reasoning import trace_gaps
        g = trace_gaps(user)
        if not g: return intent, "I found no weak topic caused by a weak prerequisite. This needs a syllabus and some practice answers first."
        return intent, "**Root-cause trace** (backward chaining through prerequisites; prerequisites are assumed from syllabus order)\n\n" + "\n\n".join(
            f"**{x['weak']}** is weak mainly because **{x['root']}** is weak. Revise *{x['root']}* first.\n" + "\n".join(f"- {l}" for l in x["proof"]) for x in g)
    if intent == "CREATE_STUDY_PLAN":
        from study.joint import joint_plan, format_joint
        jp = joint_plan(user)
        if jp: return intent, format_joint(jp)
        from study.reasoning import astar_schedule
        r = astar_schedule(tasks, daily=dh)
        if not r:
            return intent, "**Suggested 7-day plan** (greedy earliest-deadline-first)\n\n" + _format_plan(tasks, dh)
        plan, cost, n, greedy = r
        body = "\n\n".join(f"**{d}**: " + "; ".join(f"{t} ({h}h)" for t, h in s) for d, s in plan)
        return intent, (f"**A\\* study plan** ({dh:g}h/day, priority-weighted lateness)\n\n{body}\n\n"
                        f"*A\\* expanded {n} states. Weighted lateness: {cost} (greedy deadline-order baseline: {greedy}).*")
    if intent == "DAILY_BRIEF":
        from study.intelligence import daily_brief
        return intent, "**Your plan for today** (deadlines, exams, mastery, your notes and papers combined)\n\n" + daily_brief(user)["markdown"]
    if intent == "FIND_PYQ":
        from urllib.parse import quote_plus
        from study import library
        from study.models import Document
        if not Document.objects.filter(user=user, kind="pyq").exists():
            uni = "VTU" if "vtu" in text.lower() else "your university"
            url = "https://www.google.com/search?q=" + quote_plus(re.sub(r"[^\w ]", " ", text) + " question paper pdf")
            return intent, (f"I don't have any previous-year papers from you yet. I can't browse the web or download papers myself, so I won't make any up.\n\n"
                            f"1. Download papers from {uni}'s official website" + (" (vtu.ac.in)" if uni == "VTU" else "") + " or your department.\n"
                            f"2. Upload them on the **Library** page, choosing *Previous-year paper*.\n3. Ask me again and I'll search them and show which topics appear most.\n\n"
                            f"[Search the web for these papers]({url})\n\n*Papers on third-party sites can be unofficial or copyrighted, so check the source.*")
        m = re.search(r"(\d{1,2})\s*(?:pyqs?|previous|past|questions?)", text.lower()); n = min(int(m[1]), 30) if m else 5
        qs, total = library.pyq_questions(user, query=text, n=n)
        if qs:
            body = "\n\n".join(f"**{i+1}.** {q['question'][:350]}\n\n*{q['paper']}{' ' + q['year'] if q['year'] else ''}{' · ' + str(q['marks']) + ' marks' if q['marks'] else ''}*" for i, q in enumerate(qs))
            more = f" You asked for {n}, and that is all I found in your uploaded papers." if len(qs) < n else ""
            return intent, f"**{len(qs)} question(s) from your uploaded papers** ({total} match){more}\n\n" + body
        fr = sorted([(n, tot, tid) for tid, (n, tot) in library.pyq_freq(user).items() if n], reverse=True)[:6]
        from study.models import Topic
        names = {t.id: t.title for t in Topic.objects.filter(id__in=[x[2] for x in fr])}
        return intent, ("No paper text matched that keyword. Topics mentioned most in your uploaded papers:\n\n" + "\n".join(f"- {names[i]}: {n} of {tot} papers" for n, tot, i in fr)
                        + "\n\n*This describes your uploaded papers only. It doesn't predict what will be asked.*") if fr else "No paper text matched that keyword."
    if intent == "NOTES_QA":
        from study import library
        hits = library.search(user, text, "notes")
        if not hits: return intent, "I couldn't find that in your notes. Upload notes on the **Library** page, or try a keyword from the topic."
        excerpt = "\n\n".join(f"[{t}] {c}" for _, t, c in hits)
        p = get_provider()
        if p:
            try:
                return intent, p.complete("Answer ONLY from the student's notes below. If they don't cover it, say so. Mention the note title.\n\n" + excerpt, [{"role": "user", "content": text}])
            except Exception:
                pass
        return intent, "**From your notes** (no AI connected, showing the best-matching passages)\n\n" + "\n\n".join(f"> {c[:400]}\n\n*{t}*" for _, t, c in hits)
    if intent == "EXPLAIN_REASONING":
        from study.reasoning import explain
        ex = explain(user)
        if not ex: return intent, "I have no recommendation to explain yet. Upload a syllabus and answer some practice questions first."
        return intent, "**How I derived these recommendations** (backward chaining over rules)\n\n" + "\n\n".join(
            f"**Recommend: {e['topic']}**\n" + "\n".join(f"- {l}" for l in e["proof"]) for e in ex)
    if intent == "EXAM_PREP_STEPS":
        from study.reasoning import exam_plan
        return intent, "**Your preparation plan** (steps come from what the Ready goal still needs)\n\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(exam_plan(user)))
    if intent == "FIND_TOPIC":
        from study.reasoning import find_path_bfs, astar_find
        b, a = find_path_bfs(user, text), astar_find(user, text)
        if not b: return intent, "I couldn't find that in your syllabus. Try a keyword from the topic name."
        return intent, f"**BFS** (first match, shallowest): {' > '.join(b)}\n\n**A\\*** (best-matching topic): {' > '.join(a[0])} (match {a[1]})"
    if intent == "UPLOAD_SYLLABUS":
        return intent, "Upload your syllabus (PDF or DOCX) on the **Syllabus** page. I'll extract units and topics, and you can correct them there."
    if intent in ("IDENTIFY_WEAK_TOPICS", "REVISION", "GENERATE_MOCK_TEST"):
        from study import services
        from study.models import Subject
        if not Subject.objects.filter(user=user).exists():
            return intent, "I don't have a syllabus for you yet. Upload one on the **Syllabus** page, then ask again."
        if intent == "IDENTIFY_WEAK_TOPICS":
            w = services.weak_topics(user)
            if not w:
                return intent, "No weak topics yet. I only judge from answers you've given, so take a short quiz on the **Practice** page first."
            return intent, "**Topics that need work** (based on your answers)\n\n" + "\n".join(
                f"- **{x['topic']}** ({x['subject']}): mastery {round(x['mastery']*100)}%" + (f". Last answer missed: {x['missing']}" if x["missing"] else "") for x in w)
        if intent == "REVISION":
            p = services.priorities(user, 6)
            return intent, "**What to study next** (weak or unassessed topics first, nearer exams weigh more)\n\n" + "\n".join(f"- **{x['topic']}** ({x['subject']}): {x['reason']}" for x in p)
        sub = Subject.objects.filter(user=user).order_by("exam_date", "id").first()
        ids = [p["topic_id"] for p in services.priorities(user, 200)][:5]
        from study.models import Topic
        qs, mode = services.make_questions(list(Topic.objects.filter(id__in=ids, unit__subject=sub).select_related("unit__subject")) or list(Topic.objects.filter(unit__subject=sub).select_related("unit__subject")[:5]))
        tag = "" if mode == "ai" else "\n\n> *Template questions (no AI connected).*"
        return intent, f"**Mock test: {sub.name}**\n\n" + "\n".join(f"{i+1}. {q['question']}" for i, q in enumerate(qs)) + "\n\nAnswer them on the **Practice** page to update your mastery." + tag
    # General query: LLM with the student's real context, or labelled fallback.
    provider = get_provider()
    from study import library
    nh = library.search(user, text, "notes", 2)
    ctx = ("Relevant passages from the student's notes:\n" + "\n".join(c for _, _, c in nh) + "\n") if nh else ""
    ctx += "Pending tasks: " + ("; ".join(f"{t.title} due {t.deadline} ({t.est_hours:g}h)" for t in tasks if t.status == "pending") or "none")
    if provider:
        system = ("You are EduPilot AI, a study assistant for university students. Use only the student context below; "
                  "never invent deadlines, syllabus or results. Answer in under 150 words unless asked for more.\n" + ctx)
        try:
            msgs = [{"role": m.role, "content": m.content} for m in history[-6:]] + [{"role": "user", "content": text}]
            return intent, provider.complete(system, msgs)
        except Exception as e:  # bad key, network, quota...
            return intent, _ai_error(e)
    return intent, ("I can manage tasks, check deadline conflicts and plan your week. Try *Add DBMS assignment due tomorrow, 3h*, "
                    "*Do I have any conflicts?* or *Plan my week*. For open-ended questions I need an AI key." + FALLBACK_NOTE)
