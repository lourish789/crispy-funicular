import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, Lightbulb, Send } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api, getToken } from "../api.js";

const SUGGESTIONS = [
  "How do I improve my maize yield this season?",
  "My tomato leaves have brown spots. What should I do?",
  "Which crops should I diversify into?",
  "How can I reduce post-harvest losses?",
];

const mdComponents = {
  table: (props) => <div className="table-wrap"><table {...props} /></div>,
  a: (props) => <a {...props} target="_blank" rel="noreferrer" />,
};

export default function Chat() {
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const scrollRef = useRef();
  const session = "default";

  useEffect(() => {
    api.chatHistory(session)
      .then((h) => setMessages(h.map((m) => ({ role: m.role, content: m.content }))))
      .catch(() => {});
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send(text) {
    const message = (text ?? input).trim();
    if (!message || streaming) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: message }, { role: "assistant", content: "" }]);
    setStreaming(true);

    try {
      const res = await fetch(`${api.base}/api/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` },
        body: JSON.stringify({ message, session_id: session }),
      });
      if (!res.ok || !res.body) throw new Error("Stream failed");

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";
        for (const evt of events) {
          if (!evt.includes("event: token")) continue;
          const line = evt.split("\n").find((l) => l.startsWith("data:"));
          if (!line) continue;
          try {
            const data = JSON.parse(line.slice(5).trim());
            if (data.t) appendToLast(data.t);
          } catch { /* ignore partial frames */ }
        }
      }
    } catch {
      appendToLast("\n\n_The assistant is temporarily unavailable. Please try again._");
    } finally {
      setStreaming(false);
    }
  }

  function appendToLast(chunk) {
    setMessages((m) => {
      const copy = [...m];
      copy[copy.length - 1] = { role: "assistant", content: copy[copy.length - 1].content + chunk };
      return copy;
    });
  }

  const context = [user?.location, user?.primary_crops].filter(Boolean);

  return (
    <div className="card chat-card fade-up mt-2">
      <div className="chat-head">
        <span className="avatar agro"><Bot size={18} /></span>
        <div className="grow">
          <strong>AI farm expert</strong>
          <div className="xs muted">Answers use your farm profile and history</div>
        </div>
        <div className="context-chips">
          {context.map((c) => <span key={c} className="badge truncate" style={{ maxWidth: 200 }}>{c}</span>)}
        </div>
      </div>

      <div className="chat-scroll" ref={scrollRef}>
        {messages.length === 0 ? (
          <div className="chat-empty">
            <span className="empty-icon"><Bot size={28} /></span>
            <h2 className="display">Ask anything about your farm</h2>
            <p className="muted">Disease, soil, prices, planning. I already know your crops and location.</p>
            <div className="suggest-grid">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="suggest" onClick={() => send(s)}><Lightbulb size={16} /> {s}</button>
              ))}
            </div>
          </div>
        ) : (
          <div className="chat-thread">
            {messages.map((m, i) => (
              <div key={i} className={"msg " + (m.role === "user" ? "user" : "bot")}>
                {m.role !== "user" && <span className="avatar agro"><Bot size={16} /></span>}
                <div className="bubble">
                  {m.role === "user" ? m.content : m.content ? (
                    <div className={"md" + (streaming && i === messages.length - 1 ? " caret" : "")}>
                      <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>{m.content}</ReactMarkdown>
                    </div>
                  ) : (
                    <div className="typing"><span /><span /><span /></div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="composer-wrap">
        <form className="composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder="Ask a farming question"
            disabled={streaming}
          />
          <button className="btn primary icon" disabled={streaming || !input.trim()} aria-label="Send">
            {streaming ? <span className="spinner" /> : <Send size={18} />}
          </button>
        </form>
        <div className="composer-note">AI advice can be wrong. Confirm treatments with a local extension officer or vet.</div>
      </div>
    </div>
  );
}
