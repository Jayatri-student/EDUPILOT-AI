import { useEffect, useState } from "react";
import { Trash2, Upload, X } from "lucide-react";
import { api, errText, mcls, mlabel } from "../api";

export default function Syllabus() {
  const [subs, setSubs] = useState([]);
  const [rev, setRev] = useState({ priorities: [], weak: [] });
  const [name, setName] = useState("");
  const [file, setFile] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [add, setAdd] = useState({});
  const load = () => {
    api.get("/study/subjects/").then((r) => setSubs(r.data));
    api.get("/study/revision/").then((r) => setRev(r.data));
  };
  useEffect(load, []);

  const upload = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    const fd = new FormData(); fd.append("name", name); fd.append("file", file);
    try { await api.post("/study/upload/", fd); setName(""); setFile(null); e.target.reset(); load(); } catch (x) { setErr(errText(x)); }
    setBusy(false);
  };
  const act = async (fn) => { await fn(); load(); };
  const addTopic = (u) => act(async () => { if (add[u]?.trim()) { await api.post("/study/topics/", { unit_id: u, title: add[u] }); setAdd({ ...add, [u]: "" }); } });

  return (
    <div className="page">
      <h1>Syllabus & Exams</h1>
      <form className="card upl" onSubmit={upload}>
        <input placeholder="Subject name (e.g. DBMS)" value={name} onChange={(e) => setName(e.target.value)} required />
        <input type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files[0])} required />
        <button className="primary" disabled={busy}><Upload size={16} /> {busy ? "Reading… scans can take a minute" : "Upload syllabus"}</button>
        {err && <div className="error">{err}</div>}
        <p className="muted small">PDF, DOCX or a clear scan/photo up to 20 MB, with headings like "Unit 1" or "Module 1". Extraction is rule-based, so check the topics below and fix any mistakes.</p>
      </form>

      {rev.priorities.length > 0 && (
        <section className="card" style={{ marginBottom: 16 }}>
          <h3>Revise next</h3>
          <p className="muted small">Ranked by gap in mastery and how close the exam is. This is a study order, not a prediction of exam questions.</p>
          {rev.priorities.slice(0, 5).map((p) => <div className="row" key={p.topic_id}><span><b>{p.topic}</b> <span className="muted">· {p.subject}</span></span><span className="muted small">{p.reason}</span></div>)}
        </section>
      )}

      {subs.length === 0 && <div className="card muted">No syllabus yet. Upload one above to get started.</div>}
      {subs.map((s) => (
        <section className="card subject" key={s.id}>
          <div className="row">
            <h3 style={{ margin: 0 }}>{s.name}</h3>
            <span className="small">Exam date <input type="date" className="dateinp" value={s.exam_date || ""} onChange={(e) => act(() => api.patch(`/study/subjects/${s.id}/`, { exam_date: e.target.value }))} /></span>
            <button className="icon" title="Delete subject" onClick={() => confirm(`Delete ${s.name}?`) && act(() => api.delete(`/study/subjects/${s.id}/`))}><Trash2 size={16} /></button>
          </div>
          {s.units.map((u) => (
            <div key={u.id} className="unit">
              <b>{u.title}</b>
              <div className="chipsrow">
                {u.topics.map((t) => (
                  <span key={t.id} className={"tchip " + mcls(t.mastery)} title={mlabel(t.mastery) + (t.mastery != null ? ` (${Math.round(t.mastery * 100)}%)` : "")}>
                    {t.title}<button onClick={() => act(() => api.delete(`/study/topics/${t.id}/`))}><X size={12} /></button>
                  </span>
                ))}
                <input className="addtopic" placeholder="+ add topic" value={add[u.id] || ""} onChange={(e) => setAdd({ ...add, [u.id]: e.target.value })} onKeyDown={(e) => e.key === "Enter" && addTopic(u.id)} />
              </div>
            </div>
          ))}
        </section>
      ))}
      <div className="legend small muted"><span className="tchip good">Strong</span><span className="tchip mid">Needs revision</span><span className="tchip weak">Weak</span><span className="tchip na">Not assessed</span></div>
    </div>
  );
}
