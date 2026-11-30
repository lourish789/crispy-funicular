import { useEffect, useState } from "react";
import { Heart, MessageCircle, Plus, Send, Users, X } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api } from "../api.js";
import { Avatar, PageHero, timeAgo } from "../components/ui.jsx";

const TOPICS = ["all", "general", "crops", "livestock", "pests", "market", "weather", "finance"];

export default function Community() {
  const { user } = useAuth();
  const [posts, setPosts] = useState([]);
  const [topic, setTopic] = useState("all");
  const [showModal, setShowModal] = useState(false);

  function load() {
    api.posts(topic === "all" ? "" : topic).then(setPosts).catch(() => {});
  }
  useEffect(load, [topic]);

  return (
    <div className="fade-up">
      <PageHero
        image="/img/hero-community.jpg"
        eyebrow="Community"
        title="Learn from farmers who've been there."
        actions={<button className="btn accent" onClick={() => setShowModal(true)}><Plus size={17} /> New post</button>}
      >
        Ask questions, share what worked, and connect with buyers and growers near you.
      </PageHero>

      <div className="feed">
        <div className="card pad-sm composer-card mb-3" onClick={() => setShowModal(true)}>
          <Avatar name={user?.full_name} />
          <div className="fake-input">Share a question or tip with the community</div>
        </div>

        <div className="chips scroll mb-3">
          {TOPICS.map((t) => (
            <button key={t} className={"chip" + (topic === t ? " active" : "")} onClick={() => setTopic(t)}>{t}</button>
          ))}
        </div>

        {posts.length === 0 ? (
          <div className="card empty">
            <span className="empty-icon"><Users size={28} /></span>
            <h3>No posts in this topic yet</h3>
            <p>Start the conversation. Someone nearby probably has the same question.</p>
          </div>
        ) : (
          <div className="stack">
            {posts.map((p) => <PostCard key={p.id} post={p} onChange={load} />)}
          </div>
        )}
      </div>

      {showModal && <PostModal onClose={() => setShowModal(false)} onCreated={() => { setShowModal(false); load(); }} />}
    </div>
  );
}

function PostCard({ post, onChange }) {
  const [comment, setComment] = useState("");
  const [open, setOpen] = useState(false);

  async function addComment(e) {
    e.preventDefault();
    if (!comment.trim()) return;
    await api.comment(post.id, { body: comment });
    setComment("");
    onChange();
  }

  return (
    <article className="card post">
      <div className="row">
        <Avatar name={post.author_name} />
        <div className="grow">
          <div className="strong">{post.author_name || "Community member"}</div>
          <div className="xs muted">{post.author_role === "buyer" ? "Buyer" : "Farmer"} · {timeAgo(post.created_at)}</div>
        </div>
        <span className="badge green">{post.topic}</span>
      </div>
      <h3>{post.title}</h3>
      <p className="post-body">{post.body}</p>
      <div className="post-actions">
        <button className={"action-btn" + (post.liked_by_me ? " liked" : "")} onClick={() => api.like(post.id).then(onChange)}>
          <Heart size={17} /> {post.likes}
        </button>
        <button className="action-btn" onClick={() => setOpen(!open)}>
          <MessageCircle size={17} /> {post.comments?.length || 0} {post.comments?.length === 1 ? "reply" : "replies"}
        </button>
      </div>
      {open && (
        <div className="comments">
          {post.comments?.map((c) => (
            <div key={c.id} className="comment">
              <Avatar name={c.author_name} size="sm" />
              <div className="comment-bubble">
                <strong>{c.author_name}</strong> <span className="xs muted">· {c.author_role === "buyer" ? "Buyer" : "Farmer"}</span>
                <div>{c.body}</div>
              </div>
            </div>
          ))}
          <form className="ask-box" onSubmit={addComment}>
            <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Write a reply" />
            <button className="btn primary sm" aria-label="Send reply"><Send size={15} /></button>
          </form>
        </div>
      )}
    </article>
  );
}

function PostModal({ onClose, onCreated }) {
  const [form, setForm] = useState({ title: "", body: "", topic: "general" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try { await api.createPost(form); onCreated(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <div className="overlay" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <div className="modal-head">
          <div><h2>Create a post</h2><p>Visible to everyone in the community.</p></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <div className="modal-body">
          {error && <div className="alert danger mb-3">{error}</div>}
          <div className="field"><label>Title</label><input className="input" value={form.title} onChange={set("title")} required /></div>
          <div className="field"><label>Topic</label>
            <select className="select" value={form.topic} onChange={set("topic")}>
              {TOPICS.filter((t) => t !== "all").map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div className="field"><label>Details</label><textarea className="textarea" rows={4} value={form.body} onChange={set("body")} required /></div>
        </div>
        <div className="modal-foot">
          <button type="button" className="btn outline" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? <span className="spinner" /> : "Publish"}</button>
        </div>
      </form>
    </div>
  );
}
