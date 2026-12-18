import { useEffect, useState } from "react";
import { api, errText } from "../api";

export default function Settings() {
  const [p, setP] = useState(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { api.get("/auth/profile/").then((r) => setP(r.data)); }, []);
  if (!p) return <div className="page muted">Loading…</div>;
  const set = (k) => (e) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const save = async (e) => {
    e.preventDefault(); setMsg("");
    try {
      const r = await api.patch("/auth/profile/", p);
      document.documentElement.dataset.theme = r.data.theme; localStorage.setItem("theme", r.data.theme);
      setMsg("Saved. Your planner and chatbot now use these settings.");
    } catch (x) { setMsg(errText(x)); }
  };
  return (
    <div className="page">
      <h1>Profile & Settings</h1>
      <form className="card setform" onSubmit={save}>
        <label>College<input value={p.college} onChange={set("college")} /></label>
        <label>University<input value={p.university} onChange={set("university")} placeholder="e.g. VTU" /></label>
        <label>Semester<input value={p.semester} onChange={set("semester")} /></label>
        <label>Academic year<input value={p.academic_year} onChange={set("academic_year")} placeholder="2026-27" /></label>
        <label>Study hours available per day<input type="number" min="1" max="12" step="0.5" value={p.daily_hours} onChange={set("daily_hours")} /></label>
        <label>Theme<select value={p.theme} onChange={set("theme")}><option value="light">Light</option><option value="dark">Dark</option></select></label>
        <label className="chk"><input type="checkbox" checked={p.notify_deadlines} onChange={set("notify_deadlines")} /> Deadline reminders (stored for a future notification feature; nothing is sent yet)</label>
        <button className="primary">Save</button>
        {msg && <div className={msg.startsWith("Saved") ? "muted" : "error"}>{msg}</div>}
      </form>
    </div>
  );
}
