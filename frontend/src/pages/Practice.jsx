import { useEffect, useState } from "react";
import { api, errText } from "../api";

function QA({ q }) {
  const [a, setA] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [conf, setConf] = useState(null);
  const submit = async () => {
    setBusy(true);
    try { setRes((await api.post("/study/answer/", { topic_id: q.topic_id, question: q.question, answer: a, confidence: conf })).data); } catch (e) { setRes({ error: errText(e) }); }
    setBusy(false);
  };
  return (
    <div className="card qa">
      <span className="tag">{q.topic}</span>
      <p><b>{q.question}</b></p>
      <textarea rows={4} value={a} onChange={(e) => setA(e.target.value)} placeholder="Type your answer…" disabled={!!res && !res.error} />
      {!res && <div className="confrow small muted">How sure are you?
        {[[1, "Guessing"], [2, "Fairly sure"], [3, "Very sure"]].map(([v, l]) => <button key={v} className={"chipbtn" + (conf === v ? " picked" : "")} onClick={() => setConf(conf === v ? null : v)}>{l}</button>)}</div>}
      {!res || res.error ? <button className="primary" onClick={submit} disabled={busy || !a.trim()}>{busy ? "Checking…" : "Submit answer"}</button> : null}
      {res?.error && <div className="error">{res.error}</div>}
      {res && !res.error && (
        <div className="result">
          <b>Score: {Math.round(res.score * 100)}%</b> · topic mastery now {Math.round(res.mastery * 100)}%
          <span className="tag">{res.mode === "ai" ? "AI-graded" : "Fallback estimate"}</span>
          <p>{res.feedback}</p>
          {res.mistake && <p className="muted small">Mistake type: {({ incomplete: "Incomplete answer", missing_concept: "Missing concept", wrong_terminology: "Wrong terminology" })[res.mistake]} (rule-based label)</p>}
          {res.blind_spot && <p className="error">Blind spot: you were very sure, but this answer needs work. I'll bring this topic up sooner.</p>}
          {res.missing.length > 0 && <p className="muted small">Possibly missing: {res.missing.join(", ")}</p>}
        </div>
      )}
    </div>
  );
}

export default function Practice() {
  const [subs, setSubs] = useState([]);
  const [topic, setTopic] = useState("");
  const [qs, setQs] = useState([]);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [depth, setDepth] = useState("deep");
  useEffect(() => { api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);

  const run = async (url, body) => {
    setErr(""); setBusy(true); setQs([]);
    try {
      const r = await api.post(url, { ...body, depth });
      setQs(r.data.questions.map((q) => ({ ...q, key: Math.random() })));
      setNote(r.data.mode === "ai" ? "" : "Template questions (no AI connected).");
    } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  return (
    <div className="page">
      <h1>Practice</h1>
      {subs.length === 0 && <div className="card muted">Upload a syllabus first on the Syllabus page.</div>}
      {subs.length > 0 && (
        <div className="card practice">
          <select value={topic} onChange={(e) => setTopic(e.target.value)}>
            <option value="">Choose a topic…</option>
            {subs.map((s) => s.units.map((u) => (
              <optgroup key={u.id} label={`${s.name} · ${u.title}`}>{u.topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}</optgroup>
            )))}
          </select>
          <select value={depth} onChange={(e) => setDepth(e.target.value)} style={{ width: 190 }}><option value="deep">Deeper questions</option><option value="basic">Basic questions</option></select>
          <button className="primary" disabled={!topic || busy} onClick={() => run("/study/quiz/", { topic_id: topic })}>Get a question</button>
          <span className="muted">or mock test:</span>
          {subs.map((s) => <button key={s.id} className="chipbtn" disabled={busy} onClick={() => run("/study/mock/", { subject_id: s.id })}>{s.name}</button>)}
        </div>
      )}
      {err && <div className="error">{err}</div>}
      {note && <p className="muted small">{note}</p>}
      {busy && <p className="muted">Preparing questions…</p>}
      {qs.map((q) => <QA key={q.key} q={q} />)}
    </div>
  );
}
