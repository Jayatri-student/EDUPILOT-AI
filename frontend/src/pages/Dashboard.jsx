import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import { AlertTriangle, BellRing, Clock, Flame, ListTodo, MessageSquare, Target } from "lucide-react";
import { api } from "../api";

const COLORS = ["#4f46e5", "#06b6d4", "#db2777", "#059669", "#ea580c", "#7c3aed"];
function Bars({ items, unit, max }) {
  return items.map((it, n) => (
    <div className="bar" key={it.label}><span className="bl">{it.label}</span>
      <div className="bt"><div className="bf" style={{ width: `${Math.min(100, (it.value / max) * 100)}%`, "--c": COLORS[n % 6] }} /></div><span className="bv">{it.value}{unit}</span></div>));
}

export default function Dashboard({ user }) {
  const [d, setD] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [b, setB] = useState(null);
  const [subs, setSubs] = useState([]);
  const [pg, setPg] = useState(null);
  const [rem, setRem] = useState({ items: [] });
  useEffect(() => {
    api.get("/study/subjects/").then((r) => setSubs(r.data));
    api.get("/study/progress/").then((r) => setPg(r.data));
    api.get("/study/reminders/").then((r) => setRem(r.data));
    api.get("/study/brief/").then((r) => setB(r.data));
    api.get("/planner/analysis/").then((r) => setD(r.data));
    api.get("/planner/tasks/").then((r) => setTasks(r.data.filter((t) => t.status === "pending").slice(0, 5)));
  }, []);
  const a = d?.analysis;
  const mastery = subs.map((s) => { const t = s.units.flatMap((u) => u.topics).filter((x) => x.mastery != null); return t.length ? { label: s.name, value: Math.round(t.reduce((n, x) => n + x.mastery, 0) / t.length * 100) } : null; }).filter(Boolean);
  const avg = b?.coverage.avg_mastery;
  const kpi = (n, g, Icon, label, value) => <div className="kpi rise" style={{ "--i": n, "--g": g }}><div className="ico"><Icon size={20} /></div><b>{value}</b><span>{label}</span></div>;

  return (
    <div className="page">
      <section className="hero rise">
        <div>
          <h1>Hi{user?.first_name ? `, ${user.first_name}` : ""}</h1>
          <p>{a ? (a.pending ? `You have ${a.pending} pending task${a.pending === 1 ? "" : "s"} and about ${a.total_hours}h of work left.` : "Nothing pending. A good day to revise.") : "Loading your day…"}</p>
          <div className="heroact"><Link to="/chat">Ask the assistant</Link><Link to="/practice">Start practice</Link><Link to="/flashcards">Flashcards</Link></div>
        </div>
        {pg && <div className="streak"><Flame size={26} /><b>{pg.streak}</b><span>day streak</span></div>}
      </section>

      <div className="kpis">
        {kpi(1, "linear-gradient(135deg,#4f46e5,#7c3aed)", ListTodo, "Pending tasks", a?.pending ?? "–")}
        {kpi(2, "linear-gradient(135deg,#0891b2,#06b6d4)", Clock, "Hours of work left", a?.total_hours ?? "–")}
        {kpi(3, "linear-gradient(135deg,#ea580c,#db2777)", AlertTriangle, "Tasks at risk", a?.at_risk.length ?? "–")}
        <div className="kpi rise" style={{ "--i": 4, "--g": "linear-gradient(135deg,#059669,#0891b2)" }}>
          <div className="ico"><Target size={20} /></div><b>{b ? `${b.coverage.assessed}/${b.coverage.total}` : "–"}</b><span>Topics assessed</span>
          {avg != null && <div className="ring" style={{ "--p": avg }} title="Average mastery"><b>{avg}%</b></div>}
        </div>
      </div>

      {rem.items.length > 0 && (
        <section className="card rise remind" style={{ "--i": 5 }}><h3><BellRing size={16} /> Reminders</h3>
          <div className="chipsrow">{rem.items.map((x, n) => <span key={n} className={"rchip " + x.level}>{x.text}</span>)}</div></section>)}

      {b && <section className="card rise brief" style={{ "--i": 6 }}><h3>Today's brief</h3><ReactMarkdown>{b.markdown}</ReactMarkdown></section>}

      <div className="grid2" style={{ marginBottom: 16 }}>
        <section className="card rise" style={{ "--i": 7 }}><h3>Mastery by subject</h3>
          {mastery.length ? <Bars items={mastery} unit="%" max={100} /> : <p className="muted">Answer some practice questions to see mastery here.</p>}</section>
        <section className="card rise" style={{ "--i": 8 }}><h3>Planned study load (next 7 days)</h3>
          {d && d.plan.some((p) => p.slots.length) ? <Bars max={Math.max(a.daily_hours_assumed, 1)} unit="h" items={d.plan.map((p) => ({ label: p.date.slice(5), value: Math.round(p.slots.reduce((s, x) => s + x.hours, 0) * 10) / 10 }))} /> : <p className="muted">No pending work to plan.</p>}</section>
      </div>

      <div className="grid2">
        <section className="card rise" style={{ "--i": 9 }}>
          <h3>Next deadlines</h3>
          {tasks.length === 0 && <p className="muted">No pending tasks yet. Add one in the Planner or ask the assistant.</p>}
          {tasks.map((t) => <div className={"row task p-" + t.priority} key={t.id}><span>{t.title}</span><span className="muted">{t.deadline}</span></div>)}
        </section>
        <section className="card rise" style={{ "--i": 10 }}>
          <h3>Heads-up</h3>
          {a?.at_risk.map((c, n) => <div className="alert" key={n}><AlertTriangle size={16} /> <div><b>{c.task}</b><br />{c.reason}</div></div>)}
          {a && !a.at_risk.length && <p className="muted">No tasks look at risk with {a.daily_hours_assumed}h of study per day.</p>}
          <Link to="/chat" className="primary inline"><MessageSquare size={16} /> Ask the assistant</Link>
        </section>
      </div>
    </div>
  );
}
