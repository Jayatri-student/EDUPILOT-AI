"""Classical AI toolkit used by the chatbot (no ML, fully explainable).
CO2: bfs / dfs over the syllabus graph.   CO3: astar_find (retrieval) and astar_schedule (planning).
CO4: terms, unify, KB facts + Horn rules (incl. a quantified builtin).  CO5: backward chaining + exam_plan."""
import heapq, itertools, math, re
from collections import deque
from datetime import date
from .models import StudentAnswer, Subject, Topic

# ---------- CO4: first-order terms, unification ----------
def is_var(t): return isinstance(t, str) and t.startswith("?")
def walk(t, th):
    while is_var(t) and t in th: t = th[t]
    return t
def unify(a, b, th):
    if th is None: return None
    a, b = walk(a, th), walk(b, th)
    if a == b: return th
    if is_var(a): return {**th, a: b}
    if is_var(b): return {**th, b: a}
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        for x, y in zip(a, b):
            th = unify(x, y, th)
            if th is None: return None
        return th
    return None
def subst(t, th):
    t = walk(t, th)
    return tuple(subst(x, th) for x in t) if isinstance(t, tuple) else t


class KB:
    """Facts + Horn rules. prove() is backward chaining (SLD resolution) and records the proof steps."""
    def __init__(self): self.facts, self.rules, self.builtins, self.names, self.n = set(), [], {}, {}, 0
    def fact(self, *t): self.facts.add(t)
    def rule(self, head, *body): self.rules.append((head, body))
    def _rename(self, head, body):
        self.n += 1
        m = lambda t: tuple(m(x) for x in t) if isinstance(t, tuple) else (f"{t}_{self.n}" if is_var(t) else t)
        return m(head), [m(b) for b in body]
    def prove(self, goals, th, depth=0):
        if not goals or depth > 30:
            if not goals: yield th, []
            return
        g, rest = subst(goals[0], th), goals[1:]
        if g[0] in self.builtins:  # quantified conditions (forall) are computed in Python
            for th2 in self.builtins[g[0]](g, th):
                for th3, p in self.prove(rest, th2, depth):
                    yield th3, [(g, "builtin")] + p
            return
        for f in list(self.facts):
            th2 = unify(g, f, th)
            if th2 is not None:
                for th3, p in self.prove(rest, th2, depth): yield th3, [(g, "fact")] + p
        for head, body in self.rules:
            h, b = self._rename(head, body)
            th2 = unify(g, h, th)
            if th2 is not None:
                for th3, p in self.prove(list(b) + list(rest), th2, depth + 1): yield th3, [(g, "rule")] + p
    def fmt(self, t):
        if isinstance(t, tuple): return f"{t[0]}({', '.join(self.fmt(x) for x in t[1:])})"
        return self.names.get(t, t)


def build_kb(user, today=None):
    today, kb, by_subject = today or date.today(), KB(), {}
    for s in Subject.objects.filter(user=user).prefetch_related("units__topics"):
        sid = f"s{s.id}"; kb.names[sid] = s.name; kb.fact("HasSyllabus", sid); by_subject[sid] = []
        if s.exam_date:
            kb.fact("HasExamDate", sid)
            if 0 <= (s.exam_date - today).days <= 7: kb.fact("ExamSoon", sid)
        for u in s.units.all():
            prev = None
            for t in sorted(u.topics.all(), key=lambda x: x.id):
                tid = f"t{t.id}"; kb.names[tid] = t.title; kb.fact("TopicOf", tid, sid); by_subject[sid].append((tid, t))
                if prev: kb.fact("Prereq", prev, tid)  # ASSUMPTION: earlier topic in the same unit is a prerequisite
                prev = tid
                if t.attempts == 0: kb.fact("Unassessed", tid)
                elif t.mastery < 0.5: kb.fact("Weak", tid)
    def forall(cond):
        def b(g, th):
            for sid in ([g[1]] if not is_var(g[1]) else by_subject):
                if sid in by_subject and all(cond(t) for _, t in by_subject[sid]):
                    th2 = unify(g[1], sid, th)
                    if th2 is not None: yield th2
        return b
    for tid in set(StudentAnswer.objects.filter(user=user, confidence=3, score__lt=0.5).values_list("topic_id", flat=True)):
        if f"t{tid}" in kb.names: kb.fact("BlindSpot", f"t{tid}")  # very sure but wrong
    def ancestors(r):
        seen, stack = set(), [r]
        while stack:
            x = stack.pop()
            for f in kb.facts:
                if f[0] == "Prereq" and f[2] == x and f[1] not in seen: seen.add(f[1]); stack.append(f[1])
        return seen
    def root(g, th):  # Root(r): r is weak and none of its prerequisites is weak
        for r in ([g[1]] if not is_var(g[1]) else [f[1] for f in list(kb.facts) if f[0] == "Weak"]):
            if ("Weak", r) in kb.facts and not any(("Weak", z) in kb.facts for z in ancestors(r)):
                th2 = unify(g[1], r, th)
                if th2 is not None: yield th2
    kb.builtins["Root"] = root
    kb.builtins["AllAssessed"] = forall(lambda t: t.attempts > 0)          # ∀t∈S: Assessed(t)
    kb.builtins["NoWeak"] = forall(lambda t: t.attempts == 0 or t.mastery >= 0.5)  # ∀t∈S: ¬Weak(t)
    kb.rule(("Requires", "?x", "?y"), ("Prereq", "?y", "?x"))
    kb.rule(("Requires", "?x", "?z"), ("Prereq", "?y", "?x"), ("Requires", "?y", "?z"))
    kb.rule(("NotReady", "?x"), ("Requires", "?x", "?y"), ("Weak", "?y"))          # ∃y prerequisite of x that is weak
    kb.rule(("Urgent", "?x"), ("Weak", "?x"), ("TopicOf", "?x", "?s"), ("ExamSoon", "?s"))
    kb.rule(("ReviseFirst", "?y", "?x"), ("NotReady", "?x"), ("Requires", "?x", "?y"), ("Weak", "?y"))
    kb.rule(("RootCause", "?r", "?x"), ("Weak", "?x"), ("Requires", "?x", "?r"), ("Root", "?r"))
    kb.rule(("RootCause", "?x", "?x"), ("Weak", "?x"), ("Root", "?x"))
    kb.rule(("Recommend", "?x"), ("Urgent", "?x"))
    kb.rule(("Recommend", "?x"), ("BlindSpot", "?x"))
    kb.rule(("Recommend", "?y"), ("ReviseFirst", "?y", "?x"))
    kb.rule(("Ready", "?s"), ("HasSyllabus", "?s"), ("HasExamDate", "?s"), ("AllAssessed", "?s"), ("NoWeak", "?s"))
    return kb


def explain(user, limit=4):
    kb, seen, out = build_kb(user), set(), []
    for th, proof in kb.prove([("Recommend", "?q")], {}):
        tid = walk("?q", th)
        if tid in seen: continue
        seen.add(tid)
        steps, lines = set(), []
        for g, kind in proof:
            txt = kb.fmt(subst(g, th))
            if txt not in steps:
                steps.add(txt); lines.append(f"{txt} ({'known from your data' if kind in ('fact', 'builtin') else 'derived by a rule'})")
        out.append({"topic": kb.names.get(tid, tid), "proof": lines})
        if len(out) >= limit: break
    return out


def trace_gaps(user, limit=5):
    """Backward-chains from each weak topic to the earliest weak prerequisite (the root cause)."""
    kb, seen, out = build_kb(user), set(), []
    for th, proof in kb.prove([("RootCause", "?r", "?x")], {}):
        r, x = walk("?r", th), walk("?x", th)
        if r == x or (r, x) in seen: continue
        seen.add((r, x))
        lines, done = [], set()
        for g, kind in proof:
            t = kb.fmt(subst(g, th))
            if t not in done: done.add(t); lines.append(f"{t} ({'known from your data' if kind in ('fact', 'builtin') else 'derived by a rule'})")
        out.append({"weak": kb.names[x], "root": kb.names[r], "proof": lines})
        if len(out) >= limit: break
    return out


def exam_plan(user):
    """CO5 planning: ordered steps whose preconditions come from the Ready(s) rule; backward chaining checks the goal."""
    kb = build_kb(user)
    subs = [k for k in kb.names if k.startswith("s")]
    if not subs: return ["Upload your syllabus on the **Syllabus** page (needed before anything else)."]
    steps = []
    for sid in subs:
        name = kb.names[sid]
        if next(kb.prove([("Ready", sid)], {}), None): steps.append(f"**{name}**: goal *Ready* is satisfied. Take a mock test to confirm."); continue
        if ("HasExamDate", sid) not in kb.facts: steps.append(f"**{name}**: set the exam date (urgency can't be computed without it).")
        ts = sorted(t for t in kb.names if t.startswith("t") and ("TopicOf", t, sid) in kb.facts)
        steps += [f"**{name}**: take a quiz on *{kb.names[t]}* (not assessed yet)." for t in ts if ("Unassessed", t) in kb.facts]
        steps += [f"**{name}**: revise *{kb.names[t]}* (weak), then retake its quiz." for t in ts if ("Weak", t) in kb.facts]
        steps.append(f"**{name}**: take a mock test and re-check the weak list.")
    return steps


# ---------- CO2: uninformed search on the syllabus graph ----------
def bfs(graph, start, goal):
    q, seen = deque([[start]]), {start}
    while q:
        p = q.popleft()
        if goal(p[-1]): return p
        for c in graph.get(p[-1], []):
            if c not in seen: seen.add(c); q.append(p + [c])
def dfs(graph, start, goal):
    st, seen = [[start]], set()
    while st:
        p = st.pop()
        if p[-1] in seen: continue
        seen.add(p[-1])
        if goal(p[-1]): return p
        st.extend(p + [c] for c in reversed(graph.get(p[-1], [])))

STOP = {"where", "find", "search", "locate", "look", "the", "what", "which", "unit", "topic", "syllabus", "is", "in", "of", "for", "about", "me"}
def toks(s): return {w for w in re.findall(r"[a-z]{3,}", s.lower()) if w not in STOP}
def syllabus_graph(user):
    g, label, level = {"ROOT": []}, {"ROOT": "Syllabus"}, {"ROOT": 0}
    for s in Subject.objects.filter(user=user).prefetch_related("units__topics"):
        sid = f"S{s.id}"; g["ROOT"].append(sid); g[sid] = []; label[sid] = s.name; level[sid] = 1
        for u in s.units.all():
            uid = f"U{u.id}"; g[sid].append(uid); g[uid] = []; label[uid] = u.title; level[uid] = 2
            for t in u.topics.all():
                tid = f"T{t.id}"; g[uid].append(tid); label[tid] = t.title; level[tid] = 3
    return g, label, level
def find_path_bfs(user, query):
    g, label, _ = syllabus_graph(user); q = toks(query)
    p = bfs(g, "ROOT", lambda n: n != "ROOT" and bool(q & toks(label[n]))) if q else None
    return [label[n] for n in p[1:]] if p else None


# ---------- CO3: A* ----------
def astar_find(user, query):
    """A* from ROOT to the best-matching topic. Edge cost 1 (+ dissimilarity on the final topic edge);
    h(n) = levels left to reach a topic, which never overestimates (every edge costs >= 1), so the result is optimal."""
    g, label, level = syllabus_graph(user); q = toks(query)
    if not q: return None
    sim = lambda n: len(q & toks(label[n])) / len(q)
    c, heap = itertools.count(), [(3, 0, 0, "ROOT", ["ROOT"])]
    done = set()
    while heap:
        f, gc, _, n, path = heapq.heappop(heap)
        if level[n] == 3 and sim(n) > 0: return [label[x] for x in path[1:]], round(sim(n), 2)
        if n in done: continue
        done.add(n)
        for ch in g.get(n, []):
            cost = 1 + ((1 - sim(ch)) if level[ch] == 3 else 0)
            heapq.heappush(heap, (gc + cost + (3 - level[ch]), gc + cost, next(c), ch, path + [ch]))


W = {"high": 3, "medium": 2, "low": 1}
def astar_schedule(tasks, today=None, daily=4, cap=50000):
    """Plan 1-hour slots. g = priority-weighted lateness so far. h = lateness the remaining hours would already
    incur if they all ran in the next slot (admissible and consistent). Returns (plan, weighted_lateness, expanded, greedy_cost)."""
    today = today or date.today()
    daily = max(1, int(daily))  # whole 1-hour slots per day
    P = [(t.title, max(1, math.ceil(t.est_hours)), (t.deadline - today).days, W[t.priority]) for t in tasks if t.status == "pending"]
    if not P or sum(p[1] for p in P) > 60: return None
    tard = lambda i, k: P[i][3] * max(0, k // daily - P[i][2])
    h = lambda k, rem: sum(r * tard(i, k) for i, r in enumerate(rem))
    start, c, expanded = (0, tuple(p[1] for p in P)), itertools.count(), 0
    heap, best, goal = [(h(*start), 0, next(c), start, None)], {}, None
    parents = {}
    while heap and expanded < cap:
        f, g, _, s, par = heapq.heappop(heap)
        if s in best and best[s] <= g: continue
        best[s] = g; parents[s] = par; expanded += 1
        k, rem = s
        if not any(rem): goal = (s, g); break
        for i, r in enumerate(rem):
            if r:
                ns = (k + 1, rem[:i] + (r - 1,) + rem[i + 1:]); ng = g + tard(i, k)
                if ns not in best or best[ns] > ng: heapq.heappush(heap, (ng + h(*ns), ng, next(c), ns, (s, i)))
    if not goal: return None
    seq, s = [], goal[0]
    while parents[s]: s, i = parents[s]; seq.append(i)
    seq.reverse()
    days = {}
    for k, i in enumerate(seq): days.setdefault(k // daily, {}).setdefault(P[i][0], 0); days[k // daily][P[i][0]] += 1
    order = sorted(range(len(P)), key=lambda i: (P[i][2], -P[i][3])); gcost = 0; k = 0
    for i in order:
        for _ in range(P[i][1]): gcost += tard(i, k); k += 1
    plan = [(today.toordinal() + d, [(n, h_) for n, h_ in v.items()]) for d, v in sorted(days.items())]
    return [(date.fromordinal(o), s) for o, s in plan], goal[1], expanded, gcost
