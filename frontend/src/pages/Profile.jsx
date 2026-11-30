import { useState } from "react";
import { CircleCheck, ShoppingBasket, Sprout } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api } from "../api.js";
import { PageHero } from "../components/ui.jsx";

const ROLES = [
  { key: "farmer", icon: Sprout, title: "Farmer", sub: "I grow and sell produce" },
  { key: "buyer", icon: ShoppingBasket, title: "Buyer", sub: "I source produce from farms" },
];

export default function Profile() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({
    full_name: user?.full_name || "",
    role: user?.role || "farmer",
    location: user?.location || "",
    country: user?.country || "",
    farm_size_hectares: user?.farm_size_hectares || "",
    primary_crops: user?.primary_crops || "",
    livestock: user?.livestock || "",
    farming_experience_years: user?.farming_experience_years || "",
    soil_type: user?.soil_type || "",
    irrigation: user?.irrigation || "",
    goals: user?.goals || "",
  });
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => { setSaved(false); setForm({ ...form, [k]: e.target.value }); };

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setSaved(false);
    setError("");
    const payload = {
      ...form,
      farm_size_hectares: form.farm_size_hectares ? parseFloat(form.farm_size_hectares) : null,
      farming_experience_years: form.farming_experience_years ? parseInt(form.farming_experience_years, 10) : null,
    };
    try {
      setUser(await api.updateProfile(payload));
      setSaved(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const Field = ({ k, label, ...rest }) => (
    <div className="field"><label>{label}</label><input className="input" value={form[k]} onChange={set(k)} {...rest} /></div>
  );

  return (
    <div className="fade-up">
      <PageHero image="/img/hero-profile.jpg" eyebrow="Farm profile" title="Tell us about your farm.">
        Everything here shapes your advisory, news, morning brief and the AI expert's answers.
      </PageHero>

      <form className="card settings" onSubmit={save}>
        {saved && <div className="alert success mb-3"><CircleCheck size={18} /> Profile saved.</div>}
        {error && <div className="alert danger mb-3">{error}</div>}

        <section className="settings-section">
          <div><h3>Account</h3><p>How you use the platform.</p></div>
          <div>
            <div className="role-cards mb-3">
              {ROLES.map(({ key, icon: Icon, title, sub }) => (
                <button type="button" key={key} className={"role-card" + (form.role === key ? " active" : "")} onClick={() => { setSaved(false); setForm({ ...form, role: key }); }}>
                  <span className="r-icon"><Icon size={18} /></span>
                  <strong>{title}</strong>
                  <span>{sub}</span>
                </button>
              ))}
            </div>
            {Field({ k: "full_name", label: "Full name" })}
          </div>
        </section>

        <section className="settings-section">
          <div><h3>Location</h3><p>Used for local news, weather and nearby buyers.</p></div>
          <div className="field-row">
            {Field({ k: "location", label: "Town or state", placeholder: "Ibadan, Oyo" })}
            {Field({ k: "country", label: "Country", placeholder: "Nigeria" })}
          </div>
        </section>

        <section className="settings-section">
          <div><h3>Farm</h3><p>What you grow and raise.</p></div>
          <div>
            <div className="field-row">
              {Field({ k: "primary_crops", label: "Main crops", placeholder: "maize, tomato, cassava" })}
              {Field({ k: "livestock", label: "Livestock", placeholder: "poultry, goats" })}
            </div>
            <div className="field-row three">
              {Field({ k: "farm_size_hectares", label: "Farm size (ha)", type: "number", step: "0.1" })}
              {Field({ k: "farming_experience_years", label: "Experience (years)", type: "number" })}
              {Field({ k: "soil_type", label: "Soil type", placeholder: "loamy" })}
            </div>
            {Field({ k: "irrigation", label: "Irrigation", placeholder: "drip, pump, rain-fed" })}
          </div>
        </section>

        <section className="settings-section">
          <div><h3>Goals</h3><p>What you want to achieve this year.</p></div>
          <div>
            <div className="field">
              <textarea className="textarea" rows={3} value={form.goals} onChange={set("goals")} placeholder="e.g. cut tomato losses and sell directly to Lagos buyers" />
            </div>
            <button className="btn primary" disabled={busy}>{busy ? <span className="spinner" /> : "Save profile"}</button>
          </div>
        </section>
      </form>
    </div>
  );
}
