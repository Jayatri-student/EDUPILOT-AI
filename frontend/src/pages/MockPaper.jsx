import { useEffect, useRef, useState } from "react";
import { api, errText } from "../api";

const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
const LABEL = { incomplete: "Incomplete answer", missing_concept: "Missing concept", wrong_terminology: "Wrong terminology" };

export default function MockPaper() {
  const [subs, setSubs] = useState([]);
  const [sid, setSid] = useState("");
  const [paper, setPaper] = useState(null);
  const [ans, setAns] = useState({});
  const [left, setLeft] = useState(0);
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const sent = useRef(false);
  useEffect(() => { api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);
  useEffect(() => {
    if (!paper || res) return;
    const t = setInterval(() => setLeft((x) => x - 1), 1000);
    return () => clearInterval(t);
  }, [paper, res]);
  useEffect(() => { if (paper && !res && left <= 0 && !sent.current) submit(); });

  const start = async () => {
    setErr(""); setBusy(true); setRes(null); sent.current = false;
    try { const r = (await api.post("/study/mockpaper/", { subject_id: sid })).data; setPaper(r); setAns({}); setLeft(r.minutes * 60); } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  const submit = async () => {
    sent.current = true; setBusy(true);
    try { setRes((await api.post("/study/mockpaper/grade/", { answers: paper.questions.map((q, i) => ({ ...q, answer: ans[i] || "" })) })).data); } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  return (
    <div className="page">
      <h1>Mock paper</h1>
      {!paper && (
        <div className="card practice rise">
          <select value={sid} onChange={(e) => setSid(e.target.value)}><option value="">Choose a subject…</option>{subs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
          <button className="primary" disabled={!sid || busy} onClick={start}>{busy ? "Building…" : "Build mock paper"}</button>
          <span className="muted small">Copies the marks pattern of your uploaded papers, with weak topics first.</span>
        </div>)}
      {err && <div className="error">{err}</div>}
      {paper && (
        <>
          <div className="card mphead">
            <div><b>{paper.total} marks</b> · {paper.questions.length} questions<div className="muted small">Pattern from {paper.source}: {Object.entries(paper.blueprint).map(([m, c]) => `${c}×${m}`).join(", ")}{paper.mode === "template" && " · template questions (no AI connected)"}</div></div>
            {!res && <div className={"timer" + (left < 120 ? " low" : "")}>{fmt(Math.max(0, left))}</div>}
            {res && <div className="timer done">{res.got} / {res.total}</div>}
          </div>
          {paper.questions.map((q, i) => (
            <div className="card pq rise" key={i} style={{ "--i": i }}>
              <b>Q{i + 1}.</b> {q.question} <span className="tag">{q.marks} marks</span> <span className="muted small">{q.topic}</span>
              <textarea rows={q.marks >= 10 ? 7 : 3} style={{ marginTop: 8 }} disabled={!!res} value={ans[i] || ""} onChange={(e) => setAns({ ...ans, [i]: e.target.value })} />
              {res && <div className="result" style={{ marginTop: 8 }}><b>{res.results[i].got} / {res.results[i].marks}</b> <span className="muted small">{res.results[i].mode === "ai" ? "AI-graded" : res.results[i].mode ? "fallback estimate" : ""}</span>
                <p style={{ margin: "4px 0" }}>{res.results[i].feedback}</p>{res.results[i].mistake && <span className="muted small">Mistake type: {LABEL[res.results[i].mistake]}</span>}</div>}
            </div>))}
          {!res && <button className="primary" onClick={submit} disabled={busy}>{busy ? "Grading… (may take a minute)" : "Submit paper"}</button>}
          {res && <button className="chipbtn" onClick={() => setPaper(null)}>New paper</button>}
        </>)}
    </div>
  );
}
