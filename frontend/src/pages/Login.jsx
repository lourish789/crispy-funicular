import { useState } from "react";
import { Bot, Compass, Lock, Mail, ScanLine, ShoppingBasket, Sparkles, Sprout, Store, UserRound } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { firebaseConfigured } from "../firebase.js";
import { BrandMark } from "../components/Navbar.jsx";

const ROLES = [
  { key: "farmer", icon: Sprout, title: "Farmer", sub: "I grow and sell produce" },
  { key: "buyer", icon: ShoppingBasket, title: "Buyer", sub: "I source produce from farms" },
];

const FEATURES = [
  { icon: ScanLine, title: "Disease diagnosis", sub: "Photo or video of a crop or animal, answer in seconds" },
  { icon: Compass, title: "Personal farm advisory", sub: "What to expand, improve, or drop" },
  { icon: Store, title: "Direct marketplace", sub: "Farmers and buyers, no middlemen" },
  { icon: Bot, title: "AI farm expert", sub: "Answers that know your farm" },
];

const wakeMessage = (err) =>
  err.message === "Failed to fetch"
    ? "The server is waking up (this takes up to a minute). Please try again."
    : err.message;

export default function Login() {
  const { login, register, demoLogin, firebaseLogin } = useAuth();
  const [mode, setMode] = useState("login");
  const [role, setRole] = useState("farmer");
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function run(kind, fn) {
    setError("");
    setBusy(kind);
    try {
      await fn();
    } catch (err) {
      setError(wakeMessage(err));
    } finally {
      setBusy("");
    }
  }

  const submit = (e) => {
    e.preventDefault();
    run("form", () =>
      mode === "login"
        ? login(form.email, form.password)
        : register(form.full_name, form.email, form.password, role)
    );
  };

  return (
    <div className="auth">
      <section className="auth-hero">
        <img className="photo" src="/img/hero-login.jpg" alt="" />
        <div className="shade" />
        <div className="auth-brand"><BrandMark /> AgriTech Suite</div>
        <div>
          <span className="eyebrow gold">Built for African farmers</span>
          <h1 style={{ marginTop: 12 }}>Diagnose, decide and sell, all from one phone.</h1>
          <p className="lede">
            Catch crop and livestock disease early, get advice shaped by your own farm,
            and reach buyers directly when the harvest is in.
          </p>
        </div>
        <div className="auth-features">
          {FEATURES.map(({ icon: Icon, title, sub }) => (
            <div key={title} className="auth-feature">
              <span className="f-icon"><Icon size={19} /></span>
              <div><strong>{title}</strong><span>{sub}</span></div>
            </div>
          ))}
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="demo-panel">
            <div className="demo-title"><Sparkles size={17} /> Try the demo</div>
            <div className="demo-sub">No sign-up needed. You get your own sandbox with sample data.</div>
            <div className="demo-buttons">
              <button type="button" className="btn primary" disabled={!!busy} onClick={() => run("farmer", () => demoLogin("farmer"))}>
                {busy === "farmer" ? <span className="spinner" /> : <Sprout size={17} />} Explore as farmer
              </button>
              <button type="button" className="btn outline" disabled={!!busy} onClick={() => run("buyer", () => demoLogin("buyer"))}>
                {busy === "buyer" ? <span className="spinner" /> : <ShoppingBasket size={17} />} Explore as buyer
              </button>
            </div>
          </div>

          <div className="divider"><span>or use your account</span></div>

          <form onSubmit={submit}>
            <h2>{mode === "login" ? "Welcome back" : "Create your account"}</h2>
            <p className="muted mt-1 mb-3">
              {mode === "login" ? "Log in to your farm dashboard." : "Join as a farmer or a buyer."}
            </p>

            {error && <div className="alert danger mb-3">{error}</div>}

            {mode === "register" && (
              <div className="field">
                <label>I am joining as</label>
                <div className="role-cards">
                  {ROLES.map(({ key, icon: Icon, title, sub }) => (
                    <button type="button" key={key} className={"role-card" + (role === key ? " active" : "")} onClick={() => setRole(key)}>
                      <span className="r-icon"><Icon size={18} /></span>
                      <strong>{title}</strong>
                      <span>{sub}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {mode === "register" && (
              <div className="field">
                <label>Full name</label>
                <div className="input-wrap">
                  <UserRound size={17} />
                  <input className="input" value={form.full_name} onChange={set("full_name")} required placeholder="Ada Okonkwo" />
                </div>
              </div>
            )}
            <div className="field">
              <label>Email</label>
              <div className="input-wrap">
                <Mail size={17} />
                <input className="input" type="email" value={form.email} onChange={set("email")} required placeholder="you@farm.com" />
              </div>
            </div>
            <div className="field">
              <label>Password</label>
              <div className="input-wrap">
                <Lock size={17} />
                <input className="input" type="password" value={form.password} onChange={set("password")} required minLength={6} placeholder="At least 6 characters" />
              </div>
            </div>
            <button className="btn primary lg block" disabled={!!busy}>
              {busy === "form" ? <span className="spinner" /> : mode === "login" ? "Log in" : "Create account"}
            </button>

            {firebaseConfigured && (
              <button type="button" className="btn outline block mt-2" disabled={!!busy} onClick={() => run("google", () => firebaseLogin(role))}>
                Continue with Google
              </button>
            )}
          </form>

          <p className="auth-switch">
            {mode === "login" ? "New here?" : "Already have an account?"}{" "}
            <button className="link-btn" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
              {mode === "login" ? "Create an account" : "Log in"}
            </button>
          </p>
        </div>
      </section>
    </div>
  );
}
