import { useEffect, useState } from "react";
import { api, errText } from "../api";

export default function Pyqs() {
  const [subs, setSubs] = useState([]);
  const [f, setF] = useState({ subject_id: "", topic_id: "" });
  const [n, setN] = useState(5);
  const [fill, setFill] = useState(false);
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);
  const topics = subs.filter((s) => !f.subject_id || String(s.id) === f.subject_id).flatMap((s) => s.units.flatMap((u) => u.topics));
  const get = async () => {
    setBusy(true); setErr("");
    try { setRes((await api.post("/study/pyqs/", { ...f, n, fill })).data); } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  const real = res ? res.questions.length - res.generated : 0;
  return (
    <div className="page fcpage">
      <h1>Previous-year questions</h1>
      <p className="muted" style={{ marginTop: -10 }}>Questions come from the papers you uploaded in the Library.</p>
      <div className="card practice rise">
        <select value={f.subject_id} onChange={(e) => setF({ subject_id: e.target.value, topic_id: "" })}><option value="">All subjects</option>{subs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        <select value={f.topic_id} onChange={(e) => setF({ ...f, topic_id: e.target.value })}><option value="">Any topic</option>{topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}</select>
        <label className="small">How many <input type="number" min="1" max="30" value={n} style={{ width: 80 }} onChange={(e) => setN(Math.max(1, Math.min(30, +e.target.value || 1)))} /></label>
        <label className="small"><input type="checkbox" style={{ width: "auto" }} checked={fill} onChange={(e) => setFill(e.target.checked)} /> Fill the rest with AI practice questions</label>
        <button className="primary" onClick={get} disabled={busy}>{busy ? "Finding…" : "Get questions"}</button>
      </div>
      {err && <div className="error">{err}</div>}
      {res && (
        <div className="fcwrap" style={{ maxWidth: 720 }}>
          <p className="muted small">Showing {real} of {res.available} matching question(s) from your papers{res.requested > real && !res.generated ? `. You asked for ${res.requested}, and that is all your uploaded papers contain${fill ? " (AI top-up needs a working AI key)" : ". Tick the AI option to top up, or upload more papers"}.` : "."}{res.generated > 0 && ` ${res.generated} AI-generated practice question(s) added.`}</p>
          {res.questions.length === 0 && <div className="fcempty"><p>No questions found. Upload previous-year papers on the Library page first.</p></div>}
          {res.questions.map((q, i) => (
            <div key={i} className={"card pq rise" + (q.source === "generated" ? " gen" : "")} style={{ "--i": i }}>
              <b>{i + 1}.</b> <span className="pqt">{q.question}</span>
              <div className="muted small">{q.source === "generated" ? "AI-generated practice question (not from a real paper)" : `${q.paper}${q.year ? " · " + q.year : ""}${q.university ? " · " + q.university : ""}`}{q.marks ? ` · ${q.marks} marks` : ""}</div>
            </div>))}
        </div>
      )}
    </div>
  );
}
