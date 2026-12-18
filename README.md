# EduPilot AI (All phases: auth, chat, planner, syllabus, learning, exams, library, settings)

## 1. Requirements
Python 3.10+, Node.js 18+ (https://nodejs.org).

## 2. Backend (Terminal 1)
```
cd backend
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
python manage.py migrate
python manage.py runserver
```
## 3. Frontend (Terminal 2)
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173, click "New here?", create an account.

## 4. Where to put your API key
Open `backend/.env` and set `ANTHROPIC_API_KEY=your-key`. Restart the backend.
Never put keys in the frontend folder. Without a key the chatbot still works in labelled fallback mode
(tasks, conflicts, planning); only open-ended questions need the key.

## 5. Try these in the chat
`Add DBMS assignment due tomorrow, 3h` · `Do I have any deadline conflicts?` · `Plan my week` · `Show my tasks`

## 6. Folders
backend/planner = tasks + scheduling rules (services.py) · backend/chatbot = intent routing (orchestrator.py), LLM provider (llm.py)
frontend/src/pages = Auth, Dashboard, Chat, Planner

## 7. Not built yet
Cross-module recommendations (phase 8), profile/settings, dark mode, calendar view, charts, previous-paper analysis, semantic-similarity grading.

## 8. Basic-AI components (course outcomes)
- CO1 agent/context: chatbot/orchestrator.py (intent rules, remembers an unfinished 'add task' follow-up)
- CO2 BFS/DFS: study/reasoning.py (bfs, dfs over the syllabus graph)
- CO3 A*: astar_find (topic retrieval) and astar_schedule (study plan, compared with a greedy baseline)
- CO4 FOL: facts, Horn rules, unification, quantified conditions (AllAssessed, NoWeak) in build_kb
- CO5 backward chaining + planning: KB.prove, explain(), exam_plan()
Run `python manage.py test study` to check them.

## 9. Library: notes and previous-year papers
Upload your own notes and papers (Library page). The chatbot searches them ("show pyq on normalization", "from my notes, what is ...")
and the daily brief ("What should I do today?") uses them. The app cannot download papers from the internet; it only analyses files you upload.
After updating, run: python manage.py migrate

## 10. Settings, themes, deployment
Settings page controls study hours/day (feeds all planners) and dark mode. After updating run: python manage.py migrate
See DEPLOYMENT.md for PostgreSQL and hosting.

## 11. Advanced features
- Joint A* planner (study/joint.py): tasks + revision + spaced reviews, root-cause-first, marks-weighted, overload-aware.
- Root-cause tracing (study/reasoning.py trace_gaps). Marks per topic read from uploaded papers (study/library.py).
- Evaluate on synthetic data: python manage.py evaluate_planner --n 50
- No migration needed for this update.

## 12. Flashcards, streak, reminders, export
- Flashcards/quiz from your notes (Flashcards page, or ask the chatbot). AI cards need a key; otherwise fill-in-the-blank cards.
- Streak = days with at least one practice answer. Reminders are in-app only (Dashboard and chat); no emails or push notifications.
- Planner page: Export PDF / Export calendar (.ics). No migration needed.

## 13. Scanned documents (OCR)
Optional one-time install (pure pip, no Tesseract): python -m pip install -r requirements-ocr.txt  (in backend), then restart.
Then scanned PDFs and PNG/JPG photos work for syllabus, notes and previous-year papers (first 30 pages, about 2-3 s per page).
OCR reads printed text well; handwriting and skewed or blurry scans work poorly. Always check extracted syllabus topics.

## 14. Calendar options and OCR speed
Planner > Add to calendar: Google Calendar links per event, a CSV for Google Calendar import, or a .ics file. OCR runs at 150 dpi without the rotation check and warms up when the server starts.

## 15. Choose how many
Flashcards page and PYQs page have a number box (1-30). Chat understands "make 12 flashcards" and "give me 8 pyqs on normalization". PYQs are only ever taken from papers you uploaded; AI top-up questions are labelled as generated.

## 16. Calibration, mistake types, mock paper, explain-it-back
- Rate "How sure are you?" before submitting a practice answer. Very sure + wrong = blind spot, revised first (also a logic rule: BlindSpot -> Recommend).
- Mistake types are rule-based labels (incomplete / missing concept / wrong terminology): hints, not diagnoses.
- Mock paper copies the marks pattern of your uploaded papers (or a labelled default), with a timer and grading.
- Explain it back grades your own explanation against your notes. Insights page summarises it all.
- After updating run: python manage.py migrate

## 17. Switching AI providers
Any OpenAI-compatible API works: change OPENAI_API_KEY, OPENAI_BASE_URL and LLM_MODEL in backend/.env, then restart. Practice page has a Deeper/Basic questions switch.
