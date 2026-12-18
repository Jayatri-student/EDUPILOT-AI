import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { BarChart3, Lightbulb, Timer, ScrollText, Layers, Settings as Cog, FileText, BookOpen, GraduationCap, CalendarDays, LayoutDashboard, LogOut, MessageSquare, Compass } from "lucide-react";
import { api } from "./api";
import Auth from "./pages/Auth.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Chat from "./pages/Chat.jsx";
import Planner from "./pages/Planner.jsx";
import Syllabus from "./pages/Syllabus.jsx";
import Practice from "./pages/Practice.jsx";
import Library from "./pages/Library.jsx";
import Settings from "./pages/Settings.jsx";
import Flashcards from "./pages/Flashcards.jsx";
import Pyqs from "./pages/Pyqs.jsx";
import Insights from "./pages/Insights.jsx";
import MockPaper from "./pages/MockPaper.jsx";
import Explain from "./pages/Explain.jsx";

function Shell() {
  const [user, setUser] = useState(null);
  const nav = useNavigate();
  useEffect(() => { api.get("/auth/me/").then((r) => setUser(r.data)).catch(() => {}); }, []);
  useEffect(() => { api.get("/auth/profile/").then((r) => { document.documentElement.dataset.theme = r.data.theme; localStorage.setItem("theme", r.data.theme); }).catch(() => {}); }, []);
  const logout = () => { localStorage.removeItem("token"); nav("/login"); };
  const link = ({ isActive }) => "nav" + (isActive ? " active" : "");
  return (
    <div className="shell">
      <aside>
        <div className="brand"><Compass size={22} /> EduPilot AI</div>
        <NavLink to="/" end className={link}><LayoutDashboard size={18} /> Dashboard</NavLink>
        <NavLink to="/chat" className={link}><MessageSquare size={18} /> Assistant</NavLink>
        <NavLink to="/planner" className={link}><CalendarDays size={18} /> Planner</NavLink>
        <NavLink to="/syllabus" className={link}><BookOpen size={18} /> Syllabus</NavLink>
        <NavLink to="/practice" className={link}><GraduationCap size={18} /> Practice</NavLink>
        <NavLink to="/flashcards" className={link}><Layers size={18} /> Flashcards</NavLink>
        <NavLink to="/pyqs" className={link}><ScrollText size={18} /> PYQs</NavLink>
        <NavLink to="/mockpaper" className={link}><Timer size={18} /> Mock paper</NavLink>
        <NavLink to="/explain" className={link}><Lightbulb size={18} /> Explain it back</NavLink>
        <NavLink to="/insights" className={link}><BarChart3 size={18} /> Insights</NavLink>
        <NavLink to="/library" className={link}><FileText size={18} /> Library</NavLink>
        <NavLink to="/settings" className={link}><Cog size={18} /> Settings</NavLink>
        <button className="nav logout" onClick={logout}><LogOut size={18} /> Log out</button>
      </aside>
      <main>
        <Routes>
          <Route index element={<Dashboard user={user} />} />
          <Route path="chat" element={<Chat />} />
          <Route path="planner" element={<Planner />} />
          <Route path="syllabus" element={<Syllabus />} />
          <Route path="practice" element={<Practice />} />
          <Route path="flashcards" element={<Flashcards />} />
          <Route path="pyqs" element={<Pyqs />} />
          <Route path="mockpaper" element={<MockPaper />} />
          <Route path="explain" element={<Explain />} />
          <Route path="insights" element={<Insights />} />
          <Route path="library" element={<Library />} />
          <Route path="settings" element={<Settings />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  const authed = !!localStorage.getItem("token");
  return (
    <Routes>
      <Route path="/login" element={<Auth />} />
      <Route path="/*" element={authed ? <Shell /> : <Navigate to="/login" />} />
    </Routes>
  );
}
