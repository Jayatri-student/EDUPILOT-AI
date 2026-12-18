import { useEffect, useState } from "react";
import { CalendarDays, Check, List, Plus, Trash2 } from "lucide-react";
import { api, download, errText } from "../api";

const blank = { title: "", subject: "", deadline: "", est_hours: 2, priority: "medium" };

export default function Planner() {
  const [tasks, setTasks] = useState([]);
  const [d, setD] = useState(null);
  const [f, setF] = useState(blank);
  const [err, setErr] = useState("");
  const [view, setView] = useState("list");
  const [ev, setEv] = useState(null);
  const load = () => {
    api.get("/planner/tasks/").then((r) => setTasks(r.data));
    api.get("/planner/analysis/").then((r) => setD(r.data));
  };
  useEffect(load, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const add = async (e) => {
    e.preventDefault(); setErr("");
    try { await api.post("/planner/tasks/", f); setF(blank); load(); } catch (x) { setErr(errText(x) || JSON.stringify(x.response?.data)); }
  };
  const toggle = async (t) => { await api.patch(`/planner/tasks/${t.id}/`, { status: t.status === "done" ? "pending" : "done" }); load(); };
  const del = async (t) => { await api.delete(`/planner/tasks/${t.id}/`); load(); };
  const atRisk = new Set(d?.analysis.at_risk.map((c) => c.task));

  return (
    <div className="page">
      <div className="row"><h1>Planner</h1><span className="grow" /><button className="chipbtn" onClick={() => download("/study/export/pdf/", "study-plan.pdf")}>Export PDF</button><button className="chipbtn" onClick={async () => setEv(ev ? null : (await api.get("/study/export/events/")).data)}>Add to calendar</button><div className="seg"><button className={view === "list" ? "on" : ""} onClick={() => setView("list")}><List size={14} /> List</button><button className={view === "cal" ? "on" : ""} onClick={() => setView("cal")}><CalendarDays size={14} /> Calendar</button></div></div>
      {ev && (
        <section className="card" style={{ marginBottom: 16 }}>
          <h3>Add to your calendar</h3>
          <p className="muted small">Pick what suits you. The Google Calendar links work in any browser and don't need Outlook.</p>
          <div className="row" style={{ border: 0, justifyContent: "flex-start" }}>
            <button className="chipbtn" onClick={() => download("/study/export/csv/", "study-plan.csv")}>Download CSV (Google Calendar import)</button>
            <button className="chipbtn" onClick={() => download("/study/export/ics/", "study-plan.ics")}>Download .ics (Google, Apple, Outlook)</button>
          </div>
          <div className="evlist">
            {ev.length === 0 && <p className="muted">Nothing to export yet.</p>}
            {ev.map((e, i) => <div className="row" key={i}><span>{e.date} · {e.title}</span><a href={gcal(e)} target="_blank" rel="noreferrer">Add to Google Calendar</a></div>)}
          </div>
        </section>
      )}
      <form className="card taskform" onSubmit={add}>
        <input placeholder="Task (e.g. DBMS assignment)" value={f.title} onChange={set("title")} required />
        <input placeholder="Subject" value={f.subject} onChange={set("subject")} />
        <input type="date" value={f.deadline} onChange={set("deadline")} required />
        <input type="number" min="0.5" step="0.5" value={f.est_hours} onChange={set("est_hours")} title="Estimated hours" />
        <select value={f.priority} onChange={set("priority")}><option>low</option><option>medium</option><option>high</option></select>
        <button className="primary"><Plus size={16} /> Add task</button>
        {err && <div className="error">{err}</div>}
      </form>
      {view === "cal" && <Cal tasks={tasks} atRisk={atRisk} />}
      <div className="grid2" style={{ display: view === "cal" ? "none" : undefined }}>
        <section className="card">
          <h3>Tasks</h3>
          {tasks.length === 0 && <p className="muted">Nothing here yet. Add your first task above.</p>}
          {tasks.map((t) => (
            <div className={"row task p-" + t.priority + " " + t.status} key={t.id}>
              <button className="icon" onClick={() => toggle(t)} title="Mark done"><Check size={16} /></button>
              <div className="grow"><b>{t.title}</b> {atRisk.has(t.title) && <span className="tag danger">at risk</span>}
                <div className="muted small">{t.subject || "No subject"} · due {t.deadline} · {t.est_hours}h</div></div>
              <span className={"tag " + t.priority}>{t.priority}</span>
              <button className="icon" onClick={() => del(t)} title="Delete"><Trash2 size={16} /></button>
            </div>
          ))}
        </section>
        <section className="card">
          <h3>Suggested schedule</h3>
          <p className="muted small">Rule-based: earliest deadline first, {d?.analysis.daily_hours_assumed ?? 4}h of study per day.</p>
          {d?.plan.filter((p) => p.slots.length).map((p) => (
            <div key={p.date} className="day"><b>{p.date}</b>{p.slots.map((s, i) => <div key={i} className="row"><span>{s.task}</span><span className="muted">{s.hours}h</span></div>)}</div>
          ))}
          {d && !d.plan.some((p) => p.slots.length) && <p className="muted">No pending work to schedule.</p>}
        </section>
      </div>
    </div>
  );
}

function Cal({ tasks, atRisk }) {
  const [m, setM] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const first = m.getDay(), n = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
  const key = (d) => `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  const now = new Date();
  const isToday = (d) => d && now.getFullYear() === m.getFullYear() && now.getMonth() === m.getMonth() && now.getDate() === d;
  const cells = [...Array(first).fill(null), ...Array.from({ length: n }, (_, i) => i + 1)];
  return (
    <section className="card cal">
      <div className="row"><button className="icon" onClick={() => setM(new Date(m.getFullYear(), m.getMonth() - 1, 1))}>‹</button>
        <b>{m.toLocaleString("default", { month: "long", year: "numeric" })}</b>
        <button className="icon" onClick={() => setM(new Date(m.getFullYear(), m.getMonth() + 1, 1))}>›</button></div>
      <div className="calgrid">{["S", "M", "T", "W", "T", "F", "S"].map((x, i) => <div key={i} className="calhead">{x}</div>)}
        {cells.map((d, i) => (
          <div key={i} className={"calcell" + (d ? "" : " empty") + (isToday(d) ? " today" : "")}>{d && <span className="dn">{d}</span>}
            {d && tasks.filter((t) => t.deadline === key(d)).map((t) => (
              <div key={t.id} className={"calt " + t.priority + (t.status === "done" ? " done" : "") + (atRisk.has(t.title) ? " risk" : "")} title={t.title}>{t.title}</div>))}
          </div>))}
      </div>
      <div className="callegend"><span><i className="dot" style={{ background: "#ef4444" }} />High</span><span><i className="dot" style={{ background: "#f59e0b" }} />Medium</span><span><i className="dot" style={{ background: "#06b6d4" }} />Low</span><span>Red outline = at risk</span></div>
    </section>
  );
}

function gcal(e) {
  const d = new Date(e.date + "T00:00:00"), n = new Date(d.getTime() + 86400000);
  const f = (x) => `${x.getFullYear()}${String(x.getMonth() + 1).padStart(2, "0")}${String(x.getDate()).padStart(2, "0")}`;
  return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent(e.title)}&dates=${f(d)}/${f(n)}`;
}
