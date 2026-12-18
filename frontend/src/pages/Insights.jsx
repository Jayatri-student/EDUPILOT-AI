import { useEffect, useState } from "react";
import { api } from "../api";

const C = ["#ef4444", "#f59e0b", "#059669"];
export default function Insights() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/study/insights/").then((r) => setD(r.data)); }, []);
  if (!d) return <div className="page muted">Loading…</div>;
  const maxM = Math.max(1, ...d.mistakes.map((m) => m.count));
  return (
    <div className="page">
      <h1>Insights</h1>
      {d.total === 0 && <div className="card muted">Answer some questions on the Practice page first. Rate how sure you are before submitting to unlock the confidence check.</div>}
      <div className="grid2">
        <section className="card rise"><h3>Confidence check</h3>
          <p className="muted small">How often you were right at each confidence level. If "Very sure" is much lower than 100%, you have blind spots.</p>
          {d.levels.map((l, n) => (
            <div className="bar" key={l.level}><span className="bl" style={{ width: 90 }}>{l.label}</span>
              <div className="bt"><div className="bf" style={{ width: `${l.accuracy ?? 0}%`, "--c": C[n] }} /></div>
              <span className="bv" style={{ width: 90 }}>{l.accuracy == null ? "no data" : `${l.accuracy}% (${l.n})`}</span></div>))}
          <p className="muted small">{d.rated} of {d.total} answers were rated.</p>
        </section>
        <section className="card rise" style={{ "--i": 1 }}><h3>Blind spots</h3>
          <p className="muted small">Very sure, but wrong. These get revised first.</p>
          {d.blind_spots.length === 0 && <p className="muted">None so far.</p>}
          {d.blind_spots.map((b) => <div className="row" key={b.topic}><span>{b.topic}</span><span className="tag danger">{b.count}×</span></div>)}
        </section>
      </div>
      <section className="card rise" style={{ marginTop: 16, "--i": 2 }}><h3>Your mistake types</h3>
        <p className="muted small">Rule-based labels for weak answers. They're hints, not a diagnosis.</p>
        {d.mistakes.length === 0 && <p className="muted">No weak answers yet.</p>}
        {d.mistakes.map((m, n) => (
          <div className="bar" key={m.type}><span className="bl" style={{ width: 150 }}>{m.label}</span>
            <div className="bt"><div className="bf" style={{ width: `${(m.count / maxM) * 100}%`, "--c": ["#4f46e5", "#06b6d4", "#db2777"][n % 3] }} /></div><span className="bv">{m.count}</span></div>))}
      </section>
    </div>
  );
}
