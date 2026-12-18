from datetime import date, timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from planner.models import AcademicTask
from .models import Subject, Topic, Unit
from .reasoning import astar_find, astar_schedule, exam_plan, explain, find_path_bfs, unify


class ReasoningTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("a", password="x")
        s = Subject.objects.create(user=self.u, name="DBMS", exam_date=date.today() + timedelta(days=5))
        un = Unit.objects.create(subject=s, title="Unit 2")
        self.fd = Topic.objects.create(unit=un, title="Functional dependencies", mastery=0.2, attempts=2)
        self.norm = Topic.objects.create(unit=un, title="Normalization", mastery=0.9, attempts=1)

    def test_unify(self):
        self.assertEqual(unify(("P", "?x", "b"), ("P", "a", "?y"), {}), {"?x": "a", "?y": "b"})
        self.assertIsNone(unify(("P", "a"), ("P", "b"), {}))

    def test_backward_chaining_finds_prerequisite(self):
        names = [e["topic"] for e in explain(self.u)]
        self.assertIn("Functional dependencies", names)

    def test_search(self):
        self.assertEqual(find_path_bfs(self.u, "where is normalization")[-1], "Normalization")
        self.assertEqual(astar_find(self.u, "normalization")[0][-1], "Normalization")

    def test_plan_steps_exist(self):
        self.assertTrue(any("revise" in s for s in exam_plan(self.u)))

    def test_astar_not_worse_than_greedy(self):
        for t, d, h, p in [("A", 1, 6, "low"), ("B", 1, 3, "high"), ("C", 2, 4, "medium")]:
            AcademicTask.objects.create(user=self.u, title=t, deadline=date.today() + timedelta(days=d), est_hours=h, priority=p)
        plan, cost, n, greedy = astar_schedule(list(AcademicTask.objects.filter(user=self.u)))
        self.assertLessEqual(cost, greedy)


from .models import Document
from .library import pyq_freq, search
from .intelligence import daily_brief


class LibraryTests(TestCase):
    setUp = ReasoningTests.setUp
    def test_pyq_frequency_and_search(self):
        Document.objects.create(user=self.u, kind="pyq", title="VTU 2023", text="Q1. Explain normalization with example.\nQ2. Define transactions.")
        Document.objects.create(user=self.u, kind="pyq", title="VTU 2022", text="Q1. What is a join?")
        self.assertEqual(pyq_freq(self.u)[self.norm.id], (1, 2))
        self.assertTrue(search(self.u, "pyq on normalization", "pyq"))

    def test_brief_mentions_pyq(self):
        Document.objects.create(user=self.u, kind="pyq", title="P", text="Explain functional dependencies.")
        self.assertIn("1 of 1 papers", daily_brief(self.u)["markdown"])


from accounts.models import Profile
from planner.services import analyse


class ProfileTests(TestCase):
    def test_study_hours_change_conflicts(self):
        u = User.objects.create_user("p", password="x")
        AcademicTask.objects.create(user=u, title="Big", deadline=date.today() + timedelta(days=1), est_hours=9)
        tasks = list(AcademicTask.objects.filter(user=u))
        self.assertEqual(len(analyse(tasks, daily_hours=4)["at_risk"]), 1)
        self.assertEqual(len(analyse(tasks, daily_hours=6)["at_risk"]), 0)


from datetime import datetime
from django.core.management import call_command
from .joint import due_reviews, joint_plan
from .library import marks_by_topic
from .reasoning import trace_gaps


class AdvancedTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("q", password="x")
        s = Subject.objects.create(user=self.u, name="DBMS", exam_date=date.today() + timedelta(days=4))
        un = Unit.objects.create(subject=s, title="U2")
        self.fd = Topic.objects.create(unit=un, title="Functional dependencies", mastery=0.2, attempts=1)
        self.bcnf = Topic.objects.create(unit=un, title="BCNF form", mastery=0.3, attempts=1)
        AcademicTask.objects.create(user=self.u, title="Lab record", deadline=date.today() + timedelta(days=1), est_hours=3, priority="high")
        Profile.objects.create(user=self.u, daily_hours=4.5)  # fractional hours must not crash

    def test_root_cause(self):
        g = trace_gaps(self.u)
        self.assertEqual((g[0]["weak"], g[0]["root"]), ("BCNF form", "Functional dependencies"))

    def test_marks(self):
        Document.objects.create(user=self.u, kind="pyq", title="P", text="Q1. Explain functional dependencies (10 marks)\nQ2. Define BCNF form [5M]")
        m = marks_by_topic(self.u)
        self.assertEqual((m[self.fd.id], m[self.bcnf.id]), (10, 5))

    def test_joint_plan_beats_or_ties_baselines(self):
        jp = joint_plan(self.u)
        self.assertLessEqual(jp["cost"], min(jp["edf"], jp["tasks_first"]))
        self.assertIn("root cause", str(jp["days"]))

    def test_brief_and_reviews(self):
        self.assertIn("Root causes", daily_brief(self.u)["markdown"])
        self.assertIsInstance(due_reviews(self.u), list)

    def test_eval_command(self):
        call_command("evaluate_planner", n=5)


from rest_framework.test import APIClient
from . import export
from .flashcards import make_cards
from .progress import progress, reminders
from .models import StudentAnswer


class FeatureTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("f", password="x")
        s = Subject.objects.create(user=self.u, name="DBMS", exam_date=date.today() + timedelta(days=3))
        un = Unit.objects.create(subject=s, title="U")
        self.t = Topic.objects.create(unit=un, title="Normalization", mastery=0.3, attempts=1)
        Document.objects.create(user=self.u, kind="notes", title="N", text="Normalization is the process of organizing tables to reduce redundancy and improve integrity.")

    def test_flashcards_cloze(self):
        cards, mode = make_cards(self.u)
        self.assertEqual(mode, "cloze"); self.assertIn("_____", cards[0]["q"])

    def test_streak_and_reminders(self):
        StudentAnswer.objects.create(user=self.u, topic=self.t, question="q", answer="a", score=0.5)
        self.assertEqual(progress(self.u)["streak"], 1)
        self.assertIn("3 days", reminders(self.u)["items"][0]["text"])

    def test_exports(self):
        ev, lines = export.collect(self.u)
        self.assertIn("BEGIN:VEVENT", export.ics(ev))
        self.assertTrue(export.pdf_bytes(lines).startswith(b"%PDF"))
        c = APIClient(); c.force_authenticate(self.u)
        self.assertEqual(c.get("/api/study/export/pdf/").status_code, 200)
        self.assertEqual(c.post("/api/study/flashcards/", {}, format="json").status_code, 200)


import unittest
from django.core.files.uploadedfile import SimpleUploadedFile
from .services import extract_text

try:
    import rapidocr_onnxruntime  # noqa
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


class OCRTests(TestCase):
    @unittest.skipUnless(HAS_OCR, "rapidocr not installed")
    def test_scanned_pdf_and_image(self):
        import fitz
        d = fitz.open(); p = d.new_page(); p.insert_text((60, 100), "Q1. Explain normalization (10 marks)", fontsize=16)
        png = p.get_pixmap(dpi=200).tobytes("png")
        s = fitz.open(); s.new_page().insert_image(fitz.Rect(0, 0, 595, 842), stream=png)
        self.assertIn("normalization", extract_text(SimpleUploadedFile("a.pdf", s.tobytes())).lower())
        self.assertIn("10 marks", extract_text(SimpleUploadedFile("a.png", png)).lower())


class CalendarExportTests(TestCase):
    def test_csv_and_events(self):
        u = User.objects.create_user("c", password="x")
        AcademicTask.objects.create(user=u, title="Lab", deadline=date(2026, 12, 20), est_hours=2)
        c = APIClient(); c.force_authenticate(u)
        self.assertIn("12/20/2026", c.get("/api/study/export/csv/").content.decode())
        self.assertEqual(c.get("/api/study/export/events/").data[0]["title"], "Due: Lab")


class CountTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("n", password="x")
        s = Subject.objects.create(user=self.u, name="DBMS"); un = Unit.objects.create(subject=s, title="U")
        Topic.objects.create(unit=un, title="Normalization")
        Document.objects.create(user=self.u, kind="notes", title="N", text="\n".join(
            f"Normalization step {i} is the process of organizing tables to reduce redundancy and improve integrity number {i}." for i in range(8)))
        Document.objects.create(user=self.u, kind="pyq", title="VTU 2023", year="2023", text="Q1. Explain normalization with example (10 marks)\nQ2. What is normalization up to BCNF? (5 marks)\nQ3. Define transactions (4 marks)")

    def test_card_count_follows_request(self):
        self.assertLessEqual(len(make_cards(self.u, n=3)[0]), 3)
        self.assertGreater(len(make_cards(self.u, n=12)[0]), len(make_cards(self.u, n=2)[0]))

    def test_pyq_count_and_shortfall(self):
        qs, total = __import__("study.library", fromlist=["x"]).pyq_questions(self.u, "normalization", n=5)
        self.assertEqual((len(qs), total), (2, 2)); self.assertEqual(qs[0]["marks"] in (10, 5), True)
        c = APIClient(); c.force_authenticate(self.u)
        r = c.post("/api/study/pyqs/", {"n": 10}, format="json").data
        self.assertEqual((r["requested"], r["available"], len(r["questions"])), (10, 3, 3))
        from chatbot.orchestrator import respond
        self.assertIn("all I found", respond(self.u, "give me 10 pyqs on normalization", [])[1])


from .insights import insights
from .mockpaper import blueprint, build
from .explain import explain_back
from .services import classify_mistake, priorities, record_answer


class CalibrationTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("k", password="x")
        s = Subject.objects.create(user=self.u, name="DBMS", exam_date=date.today() + timedelta(days=30)); self.s = s
        un = Unit.objects.create(subject=s, title="U")
        self.a = Topic.objects.create(unit=un, title="Normalization", mastery=0.5, attempts=1)
        self.b = Topic.objects.create(unit=un, title="Transactions", mastery=0.5, attempts=1)
        Document.objects.create(user=self.u, kind="notes", title="N", text="Normalization organizes relational tables, reducing redundancy with functional dependencies and decomposition.")

    def test_blind_spot_boosts_and_is_a_rule(self):
        base = {p["topic"]: p["score"] for p in priorities(self.u)}
        record_answer(self.u, self.a, "q", "short", 3)  # very sure, weak answer
        after = {p["topic"]: p["score"] for p in priorities(self.u)}
        self.assertGreater(after["Normalization"], base["Normalization"])
        self.assertIn("Normalization", [e["topic"] for e in explain(self.u)])
        self.assertEqual(insights(self.u)["blind_spots"][0]["topic"], "Normalization")
        self.assertEqual(insights(self.u)["levels"][2]["accuracy"], 0)

    def test_mistake_labels(self):
        self.assertEqual(classify_mistake(0.2, "too short", [], "fallback", self.a), "incomplete")
        self.assertEqual(classify_mistake(0.2, "word " * 30, [], "fallback", self.a), "missing_concept")
        self.assertEqual(classify_mistake(0.8, "x", [], "ai", self.a), "")

    def test_blueprint_and_mock_paper(self):
        Document.objects.create(user=self.u, kind="pyq", title="P", text="Q1. Explain normalization (10 marks)\nQ2. Define transactions (5 marks)\nQ3. What is a key? (5 marks)")
        marks, src = blueprint(self.u, self.s)
        self.assertEqual(sorted(marks), [5, 5, 10]); self.assertIn("uploaded", src)
        paper = build(self.u, self.s)
        self.assertEqual(paper["total"], 20); self.assertEqual(len(paper["questions"]), 3)
        c = APIClient(); c.force_authenticate(self.u)
        r = c.post("/api/study/mockpaper/grade/", {"answers": [{"topic_id": self.a.id, "marks": 10, "question": "q", "answer": "Normalization reduces redundancy " * 5}]}, format="json").data
        self.assertEqual(r["total"], 10); self.assertGreater(r["got"], 0)

    def test_explain_back(self):
        r = explain_back(self.u, self.a, "Normalization organizes tables to reduce redundancy using functional dependencies.")
        self.assertGreater(r["score"], 0); self.assertTrue(r["has_notes"]); self.assertIn("covered", r)


class ChatMetaTests(TestCase):
    def test_reply_has_technique_and_time(self):
        u = User.objects.create_user("m", password="x"); c = APIClient(); c.force_authenticate(u)
        r = c.post("/api/chat/send/", {"message": "Do I have any deadline conflicts?"}, format="json").data
        self.assertEqual(r["reply"]["technique"], "Capacity vs deadline check"); self.assertIn("ms", r)


class AIErrorTests(TestCase):
    def test_messages(self):
        from chatbot.orchestrator import _ai_error
        class RateLimitError(Exception): pass
        class AuthenticationError(Exception): pass
        self.assertIn("limiting requests", _ai_error(RateLimitError()))
        self.assertIn("key was rejected", _ai_error(AuthenticationError()))


from .services import make_questions


class DepthTests(TestCase):
    def test_template_questions_are_not_plain_definitions(self):
        u = User.objects.create_user("d", password="x")
        s = Subject.objects.create(user=u, name="S"); un = Unit.objects.create(subject=s, title="U")
        ts = [Topic.objects.create(unit=un, title=f"Topic{i}") for i in range(3)]
        deep, _ = make_questions(ts, "deep"); basic, _ = make_questions(ts, "basic")
        self.assertEqual(len({q["question"].split()[0] for q in deep}), 3)  # three different levels (A / Compare / Explain...)
        self.assertTrue(all("Explain why" in q["question"] for q in basic))
