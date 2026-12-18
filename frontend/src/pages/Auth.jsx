import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Eye, EyeOff, Compass } from "lucide-react";
import { api, errText } from "../api";

export default function Auth() {
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ username: "", password: "", first_name: "" });
  const [show, setShow] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      if (mode === "register") await api.post("/auth/register/", f);
      const r = await api.post("/auth/login/", { username: f.username, password: f.password });
      localStorage.setItem("token", r.data.access);
      location.href = "/";
    } catch (x) {
      setErr(x.response?.status === 401 ? "Wrong username or password." : errText(x));
    } finally { setBusy(false); }
  };
  return (
    <div className="auth">
      <div className="auth-art">
        <Compass size={40} />
        <h1>Know what to study, and when.</h1>
        <p>Plan deadlines, find knowledge gaps and prepare for exams in one conversation.</p>
      </div>
      <form className="auth-form" onSubmit={submit}>
        <h2>{mode === "login" ? "Log in" : "Create your account"}</h2>
        {mode === "register" && <input placeholder="Your name" value={f.first_name} onChange={set("first_name")} />}
        <input placeholder="Username" value={f.username} onChange={set("username")} required minLength={3} />
        <div className="pw">
          <input placeholder="Password" type={show ? "text" : "password"} value={f.password} onChange={set("password")} required />
          <button type="button" className="icon" onClick={() => setShow(!show)} aria-label="Toggle password">{show ? <EyeOff size={18} /> : <Eye size={18} />}</button>
        </div>
        {err && <div className="error">{err}</div>}
        <button className="primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Sign up"}</button>
        <button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>
          {mode === "login" ? "New here? Create an account" : "Have an account? Log in"}
        </button>
      </form>
    </div>
  );
}
