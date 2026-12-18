import { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, Layers, X } from "lucide-react";
import { api, errText } from "../api";

const G = ["linear-gradient(135deg,#4f46e5,#7c3aed)", "linear-gradient(135deg,#0891b2,#4f46e5)", "linear-gradient(135deg,#db2777,#7c3aed)",
  "linear-gradient(135deg,#059669,#0891b2)", "linear-gradient(135deg,#ea580c,#db2777)", "linear-gradient(135deg,#7c3aed,#2563eb)"];
const words = (s) => new Set(s.toLowerCase().match(/[a-z0-9]{3,}/g) || []);

export default function Flashcards() {
  const [subs, setSubs] = useState([]);
  const [f, setF] = useState({ subject_id: "", topic_id: "" });
  const [cards, setCards] = useState([]);
  const [mode, setMode] = useState("");
  const [i, setI] = useState(0);
  const [flip, setFlip] = useState(false);
  const [quiz, setQuiz] = useState(false);
  const [ans, setAns] = useState("");
  const [shown, setShown] = useState(false);
  const [rated, setRated] = useState({});
  const [msg, setMsg] = useState("");
  const [n, setN] = useState(8);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);

  const go = (n) => { setI(Math.max(0, Math.min(cards.length - 1, n))); setFlip(false); setAns(""); setShown(false); };
  useEffect(() => {
    const k = (e) => {
      if (["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName) || !cards.length) return;
      if (e.key === "ArrowRight") go(i + 1);
      if (e.key === "ArrowLeft") go(i - 1);
      if (e.key === " " && !quiz) { e.preventDefault(); setFlip((x) => !x); }
    };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  });
  const generate = async () => {
    setBusy(true); setMsg(""); setRated({});
    try {
      const r = await api.post("/study/flashcards/", { ...f, n });
      setCards(r.data.cards); setMode(r.data.mode); setI(0); setFlip(false); setAns(""); setShown(false);
      if (r.data.cards.length && r.data.cards.length < n) setMsg(`Only ${r.data.cards.length} card(s) could be made from your notes (you asked for ${n}). Upload more notes to get more.`);
      if (!r.data.cards.length) setMsg("No cards yet. Upload notes on the Library page, with a subject and topics on the Syllabus page, so I can find matching passages.");
    } catch (e) { setMsg(errText(e)); }
    setBusy(false);
  };
  const rate = (v) => { setRated({ ...rated, [i]: v }); setTimeout(() => go(i + 1), 250); };
  const c = cards[i];
  const a = words(c?.a || ""), b = words(ans);
  const ok = c && [...a].filter((w) => b.has(w)).length / Math.max(a.size, 1) >= 0.5;
  const topics = subs.filter((s) => !f.subject_id || String(s.id) === f.subject_id).flatMap((s) => s.units.flatMap((u) => u.topics));
  const known = Object.values(rated).filter(Boolean).length, again = Object.values(rated).filter((x) => !x).length;

  return (
    <div className="page fcpage">
      <h1>Flashcards & Quiz</h1>
      <p className="muted" style={{ marginTop: -10 }}>Cards come from your own notes, weakest topics first.</p>
      <div className="card practice rise">
        <select value={f.subject_id} onChange={(e) => setF({ subject_id: e.target.value, topic_id: "" })}><option value="">All subjects</option>{subs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        <select value={f.topic_id} onChange={(e) => setF({ ...f, topic_id: e.target.value })}><option value="">Any topic</option>{topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}</select>
        <label className="small">Cards <input type="number" min="1" max="30" value={n} style={{ width: 80 }} onChange={(e) => setN(Math.max(1, Math.min(30, +e.target.value || 1)))} /></label>
        <button className="primary" onClick={generate} disabled={busy}>{busy ? "Making cards…" : "Make cards"}</button>
        <label className="small"><input type="checkbox" style={{ width: "auto" }} checked={quiz} onChange={(e) => { setQuiz(e.target.checked); setFlip(false); setShown(false); }} /> Quiz mode</label>
      </div>
      {msg && <p className="muted">{msg}</p>}
      {mode === "cloze" && <p className="muted small">Fill-in-the-blank cards made without AI (no model connected).</p>}
      {!c && !busy && !msg && <div className="fcempty rise"><Layers size={44} /><p>Pick a subject and press <b>Make cards</b> to start.</p></div>}
      {c && (
        <div className="fcwrap">
          <div className="small muted">Card {i + 1} of {cards.length}{known + again > 0 && <> · <b style={{ color: "#059669" }}>{known} known</b> · <b style={{ color: "#ea580c" }}>{again} to review</b></>}</div>
          <div className="fcprog"><div style={{ width: `${((i + 1) / cards.length) * 100}%` }} /></div>
          <div className="scene fcin" key={i}>
            <div className={"flipper" + (flip && !quiz ? " flipped" : "")} onClick={() => !quiz && setFlip(!flip)}>
              <div className="face" style={{ background: G[i % 6] }}><span className="ftag">{c.topic}</span><span>{c.q}</span>{!quiz && <span className="hint">Click or press space to flip</span>}</div>
              <div className="face back" style={{ background: G[(i + 3) % 6] }}><span className="ftag">Answer</span><span>{c.a}</span><span className="hint">from {c.source}</span></div>
            </div>
          </div>
          {quiz && (
            <div className="rise">
              <div className="fcbtns"><input style={{ maxWidth: 320 }} placeholder="Type your answer" value={ans} onChange={(e) => setAns(e.target.value)} onKeyDown={(e) => e.key === "Enter" && setShown(true)} /><button className="primary" onClick={() => setShown(true)}>Check</button></div>
              {shown && <p>{ok ? "Looks right." : "Not quite."} Answer: <b>{c.a}</b> <span className="muted small">(simple word match, use your judgement)</span></p>}
            </div>
          )}
          <div className="fcbtns">
            <button className="fcnav" disabled={i === 0} onClick={() => go(i - 1)} aria-label="Previous"><ChevronLeft /></button>
            <button className="kn no" onClick={() => rate(false)}><X size={16} /> Review again</button>
            <button className="kn yes" onClick={() => rate(true)}><Check size={16} /> I knew it</button>
            <button className="fcnav" disabled={i === cards.length - 1} onClick={() => go(i + 1)} aria-label="Next"><ChevronRight /></button>
          </div>
        </div>
      )}
    </div>
  );
}
