import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Copy, Plus, Send, Sparkles, Trash2, User } from "lucide-react";
import { api, errText } from "../api";

const QUICK = ["What should I do today?", "Plan my week", "Make 10 flashcards from my notes", "Give me 5 PYQs on normalization", "Show my study streak", "Any exam reminders?"];
const time = (s) => new Date(s || Date.now()).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export default function Chat() {
  const [convs, setConvs] = useState([]);
  const [cid, setCid] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef();
  const loadList = () => api.get("/chat/conversations/").then((r) => setConvs(r.data));
  useEffect(() => { loadList(); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const open = async (id) => { setCid(id); setMsgs((await api.get(`/chat/conversations/${id}/`)).data); };
  const fresh = () => { setCid(null); setMsgs([]); };
  const remove = async () => { if (cid) { await api.delete(`/chat/conversations/${cid}/`); fresh(); loadList(); } };

  const send = async (m = text) => {
    m = m.trim(); if (!m || busy) return;
    setText(""); setBusy(true);
    setMsgs((x) => [...x, { role: "user", content: m, created_at: new Date() }]);
    try {
      const r = await api.post("/chat/send/", { message: m, conversation_id: cid });
      setCid(r.data.conversation_id); setMsgs((x) => [...x, { ...r.data.reply, ms: r.data.ms }]); loadList();
    } catch (e) { setMsgs((x) => [...x, { role: "assistant", content: errText(e), created_at: new Date() }]); }
    setBusy(false);
  };
  const onKey = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } };

  return (
    <div className="chat">
      <div className="convs">
        <button className="primary" onClick={fresh}><Plus size={16} /> New chat</button>
        {convs.map((c) => <button key={c.id} className={"conv" + (c.id === cid ? " active" : "")} onClick={() => open(c.id)}>{c.title}</button>)}
      </div>
      <div className="thread">
        <div className="msgs">
          {msgs.length === 0 && (
            <div className="empty"><Sparkles size={28} /><h2>What are we working on?</h2>
              <div className="chips">{QUICK.map((q) => <button key={q} onClick={() => send(q)}>{q}</button>)}</div></div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={"msg " + m.role}>
              <div className="avatar">{m.role === "user" ? <User size={16} /> : <Sparkles size={16} />}</div>
              <div className="bubble">
                <ReactMarkdown>{m.content}</ReactMarkdown>
                <div className="meta">{time(m.created_at)}{m.technique && <span className="tech">{m.technique}{m.ms != null && ` · ${m.ms} ms`}</span>}
                  {m.role === "assistant" && <button className="icon" title="Copy" onClick={() => navigator.clipboard.writeText(m.content)}><Copy size={13} /></button>}</div>
              </div>
            </div>
          ))}
          {busy && <div className="msg assistant"><div className="avatar"><Sparkles size={16} /></div><div className="bubble typing"><i /><i /><i /></div></div>}
          <div ref={end} />
        </div>
        <div className="composer">
          <textarea rows={1} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKey} placeholder="Message EduPilot…  (Enter to send, Shift+Enter for a new line)" />
          {cid && <button className="icon" title="Delete conversation" onClick={remove}><Trash2 size={18} /></button>}
          <button className="send" onClick={() => send()} disabled={busy || !text.trim()}><Send size={18} /></button>
        </div>
      </div>
    </div>
  );
}
