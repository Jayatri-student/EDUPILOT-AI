import { useEffect, useState } from "react";
import { Trash2, Upload } from "lucide-react";
import { api, errText } from "../api";

export default function Library() {
  const [docs, setDocs] = useState([]);
  const [subs, setSubs] = useState([]);
  const [f, setF] = useState({ kind: "notes", title: "", subject_id: "", university: "", year: "" });
  const [file, setFile] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/study/docs/").then((r) => setDocs(r.data));
  useEffect(() => { load(); api.get("/study/subjects/").then((r) => setSubs(r.data)); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    const fd = new FormData(); Object.entries(f).forEach(([k, v]) => fd.append(k, v)); fd.append("file", file);
    try { await api.post("/study/docs/", fd); setFile(null); setF({ ...f, title: "", year: "" }); e.target.reset(); load(); } catch (x) { setErr(errText(x)); }
    setBusy(false);
  };
  return (
    <div className="page">
      <h1>Library</h1>
      <form className="card libform" onSubmit={submit}>
        <select value={f.kind} onChange={set("kind")}><option value="notes">My notes</option><option value="pyq">Previous-year paper</option></select>
        <select value={f.subject_id} onChange={set("subject_id")}><option value="">Subject (optional)</option>{subs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        <input placeholder="Title (e.g. DBMS Unit 2 notes)" value={f.title} onChange={set("title")} />
        {f.kind === "pyq" && <><input placeholder="University (e.g. VTU)" value={f.university} onChange={set("university")} /><input placeholder="Year (e.g. 2023)" value={f.year} onChange={set("year")} /></>}
        <input type="file" accept=".pdf,.docx,.txt,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files[0])} required />
        <button className="primary" disabled={busy}><Upload size={16} /> {busy ? "Reading… scans can take a minute" : "Add to library"}</button>
        {err && <div className="error">{err}</div>}
        <p className="muted small">PDF, DOCX, TXT or a PNG/JPG photo up to 20 MB. Scanned pages are read with OCR (needs a one-time install, see README), so use clear, straight scans. Only the extracted text is stored, and only you can see it. Download papers from your university's official site, then upload them here.</p>
      </form>
      <section className="card">
        <h3>Your documents</h3>
        {docs.length === 0 && <p className="muted">Nothing uploaded yet.</p>}
        {docs.map((d) => (
          <div className="row" key={d.id}>
            <div className="grow"><b>{d.title}</b><div className="muted small">{[d.subject, d.university, d.year].filter(Boolean).join(" · ") || "No subject"}</div></div>
            <span className={"tag " + (d.kind === "pyq" ? "low" : "")}>{d.kind === "pyq" ? "paper" : "notes"}</span>
            <button className="icon" title="Delete" onClick={async () => { await api.delete(`/study/docs/${d.id}/`); load(); }}><Trash2 size={16} /></button>
          </div>
        ))}
      </section>
    </div>
  );
}
