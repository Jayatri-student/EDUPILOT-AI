import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errText } from "../api";

const List = ({ title, items, cls }) => items?.length > 0 && <div className="evl"><b className="small">{title}</b><div className="chipsrow">{items.map((x, i) => <span key={i} className={"tchip " + cls}>{x}</span>)}</div></div>;

export default function Evaluate() {
  const [sp] = useSearchParams();
  const [qs, setQs] = useState([]);
  const [q, setQ] = useState(null);
  const [answer, setAnswer] = useState("");
  const [res, setRes] = useState(null);
  const [hist, setHist] = useState([]);
  const [prev, setPrev] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const t0 = useRef(Date.now());
  const pick = async (x) => {
    setQ(x); setAnswer(""); setRes(null); setPrev(null); setErr(""); t0.current = Date.now();
    setHist((await api.get("/study/evaluations/", { params: { question_id: x.id } })).data);
  };
  useEffect(() => {
    api.get("/study/questions/", { params: { limit: 60 } }).then((r) => setQs(r.data.questions));
    if (sp.get("q")) api.get("/study/questions/", { params: { id: sp.get("q") } }).then((r) => r.data.questions[0] && pick(r.data.questions[0]));
  }, []);
  const submit = async () => {
    setBusy(true); setErr(""); setRes(null);
    try {
      const r = (await api.post("/study/evaluate/", { question_id: q.id, answer, previous_id: prev, time_taken: Math.round((Date.now() - t0.current) / 1000) })).data;
      setRes(r); setHist((await api.get("/study/evaluations/", { params: { question_id: q.id } })).data);
    } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  const improve = () => { setPrev(res.id); setAnswer(res.answer); setRes(null); t0.current = Date.now(); };
  const d = res?.details;
  return (
    <div className="page">
      <h1>Answer evaluation</h1>
      <div className="evgrid">
        <div className="card evlist">
          <h3>Questions</h3>
          {qs.length === 0 && <p className="muted small">No questions yet. Add some on the Question bank page.</p>}
          {qs.map((x) => <button key={x.id} className={"conv" + (q?.id === x.id ? " active" : "")} onClick={() => pick(x)}>{x.marks}m · {x.text}</button>)}
        </div>
        <div>
          {!q && <div className="card muted">Pick a question on the left.</div>}
          {q && (
            <div className="card rise">
              <span className="tag">{q.marks} marks</span> <span className="muted small">{q.source_label}</span>
              <p><b>{q.text}</b></p>
              <textarea rows={q.marks >= 10 ? 12 : 7} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type your answer…" disabled={busy} />
              <div className="row" style={{ border: 0 }}>
                <span className="muted small">{prev ? "Improved attempt: your earlier marks are kept for comparison." : `${answer.trim().split(/\s+/).filter(Boolean).length} words`}</span>
                <button className="primary" onClick={submit} disabled={busy || answer.trim().length < 5}>{busy ? "Evaluating… this can take a few seconds" : "Evaluate my answer"}</button>
              </div>
              {err && <div className="error">{err}</div>}
            </div>)}
          {res && (
            <div className="card rise" style={{ marginTop: 14 }}>
              <div className="evhead">
                <div className="ring big" style={{ "--p": res.percent }}><b>{res.marks}/{res.max}</b></div>
                <div><h3 style={{ margin: 0 }}>{res.percent}%</h3>
                  <span className="tag">{res.mode === "ai" ? "AI evaluation (meaning-based)" : "Keyword estimate (no AI)"}</span>
                  {res.previous && <p className="small" style={{ margin: "6px 0 0" }}>Attempt {res.attempt} vs attempt {res.previous.attempt}: <b style={{ color: res.previous.delta >= 0 ? "#059669" : "#dc2626" }}>{res.previous.delta >= 0 ? "+" : ""}{res.previous.delta} marks</b> ({res.previous.marks} → {res.marks})</p>}</div>
              </div>
              <h4>How the marks were awarded</h4>
              {Object.values(d.rubric).map((r) => <div className="bar" key={r.name}><span className="bl" style={{ width: 170 }}>{r.name} ({Math.round(r.weight * 100)}%)</span><div className="bt"><div className="bf" style={{ width: `${r.score * 10}%` }} /></div><span className="bv">{r.score.toFixed(1)}/10</span></div>)}
              <p className="muted small">{d.reasoning}</p>
              <List title="Correct concepts" items={d.correct} cls="good" /><List title="Missing concepts" items={d.missing} cls="mid" />
              <List title="Incorrect information" items={d.incorrect} cls="weak" /><List title="Keywords missed" items={d.keywords} cls="na" />
              {d.suggestions.length > 0 && <><h4>Suggestions</h4><ul>{d.suggestions.map((s, i) => <li key={i}>{s}</li>)}</ul></>}
              {res.model_answer && <details><summary><b>Model answer</b></summary><p style={{ whiteSpace: "pre-wrap" }}>{res.model_answer}</p></details>}
              <button className="primary" style={{ marginTop: 12 }} onClick={improve}>Improve my answer and resubmit</button>
            </div>)}
          {hist.length > 0 && (
            <div className="card" style={{ marginTop: 14 }}><h3>Your attempts on this question</h3>
              {hist.map((h) => <div className="row" key={h.id}><span>Attempt {h.attempt}</span><span className="muted small">{new Date(h.created_at).toLocaleString()}{h.time_taken != null && ` · ${h.time_taken}s`}</span><b>{h.marks}/{h.max} ({h.percent}%)</b></div>)}</div>)}
        </div>
      </div>
    </div>
  );
}
