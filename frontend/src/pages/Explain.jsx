import { useEffect, useState } from "react";
import { api, errText } from "../api";

export default function Explain() {
  const [subs, setSubs] = useState([]);
  const [topic, setTopic] = useState("");
  const [text, setText] = useState("");
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);
  const submit = async () => {
    setBusy(true); setErr(""); setRes(null);
    try { setRes((await api.post("/study/explain/", { topic_id: topic, explanation: text })).data); } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  return (
    <div className="page fcpage">
      <h1>Explain it back</h1>
      <p className="muted" style={{ marginTop: -10 }}>Teach the topic in your own words. I'll check it against your notes.</p>
      <div className="card rise" style={{ maxWidth: 720, margin: "0 auto", textAlign: "left" }}>
        <select value={topic} onChange={(e) => setTopic(e.target.value)}><option value="">Choose a topic…</option>
          {subs.map((s) => s.units.map((u) => <optgroup key={u.id} label={`${s.name} · ${u.title}`}>{u.topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}</optgroup>))}</select>
        <textarea rows={7} style={{ marginTop: 12 }} placeholder="Explain it as if you were teaching a friend…" value={text} onChange={(e) => setText(e.target.value)} />
        <button className="primary" style={{ marginTop: 12 }} onClick={submit} disabled={busy || !topic || text.trim().length < 20}>{busy ? "Checking…" : "Check my explanation"}</button>
        {err && <div className="error">{err}</div>}
        {res && (
          <div className="result rise" style={{ marginTop: 14 }}>
            <b>Coverage: {Math.round(res.score * 100)}%</b> <span className="tag">{res.mode === "ai" ? "AI-checked" : "Keyword check"}</span>
            <p>{res.feedback}</p>
            {res.covered.length > 0 && <div className="chipsrow"><span className="small muted">Covered:</span>{res.covered.map((c) => <span key={c} className="tchip good">{c}</span>)}</div>}
            {res.missing.length > 0 && <div className="chipsrow" style={{ marginTop: 8 }}><span className="small muted">Missing:</span>{res.missing.map((c) => <span key={c} className="tchip mid">{c}</span>)}</div>}
            {!res.has_notes && <p className="muted small">No notes found for this topic. Upload notes on the Library page for a better check.</p>}
          </div>)}
      </div>
    </div>
  );
}
