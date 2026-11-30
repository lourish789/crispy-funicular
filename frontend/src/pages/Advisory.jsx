import { useEffect, useState } from "react";
import { Bug, Clock, RefreshCw, Scissors, Settings2, Store, TrendingUp, Wheat, Wrench } from "lucide-react";
import { api } from "../api.js";
import { PageHero } from "../components/ui.jsx";
import { Skeleton } from "./Dashboard.jsx";

const SECTIONS = [
  { key: "expand", icon: TrendingUp, title: "How to expand" },
  { key: "optimize", icon: Settings2, title: "Optimise operations" },
  { key: "improve", icon: Wrench, title: "Things to improve" },
  { key: "give_up", icon: Scissors, title: "Consider dropping" },
];

export default function Advisory() {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  function load() {
    setBusy(true);
    setError("");
    api.advisory().then(setData).catch((e) => setError(e.message)).finally(() => setBusy(false));
  }
  useEffect(load, []);

  const m = data?.metrics || {};

  return (
    <div className="fade-up">
      <PageHero
        image="/img/hero-advisory.jpg"
        eyebrow="Farm advisory"
        title="A growth plan built from your own farm."
        actions={
          <button className="btn glass" onClick={load} disabled={busy}>
            <RefreshCw size={16} className={busy ? "spin" : ""} /> {busy ? "Generating" : "Refresh"}
          </button>
        }
      >
        Recommendations that combine your profile, diagnoses and marketplace activity.
      </PageHero>

      {error && <div className="alert danger mb-3">{error}</div>}

      {busy && !data && <div className="card"><Skeleton lines={5} /></div>}

      {data && (
        <>
          <div className="card summary-card mb-3">
            <span className="eyebrow">Summary</span>
            <p className="mt-1" style={{ fontSize: 17, lineHeight: 1.6 }}>{data.summary}</p>
          </div>

          <div className="stat-tiles mb-3">
            <Stat icon={Wheat} num={m.crops_count ?? 0} lbl="Crops" />
            <Stat icon={Bug} num={m.disease_incidents ?? 0} lbl="Disease incidents" gold />
            <Stat icon={Store} num={m.active_listings ?? 0} lbl="Active listings" />
            <Stat icon={Clock} num={`${m.experience_years ?? 0}y`} lbl="Experience" gold />
          </div>

          <div className="grid cols-2">
            {SECTIONS.map(({ key, icon: Icon, title }) => (
              <div key={key} className={"card advice-card " + key}>
                <div className="row">
                  <span className="a-icon"><Icon size={20} /></span>
                  <h3>{title}</h3>
                </div>
                <ol className="advice-list">
                  {(data[key] || []).map((item, i) => <li key={i}>{item}</li>)}
                </ol>
                {(data[key] || []).length === 0 && <p className="muted mt-2">Nothing flagged here.</p>}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function Stat({ icon: Icon, num, lbl, gold }) {
  return (
    <div className="stat">
      <div className={"stat-icon" + (gold ? " gold" : "")}><Icon size={18} /></div>
      <div className="num">{num}</div>
      <div className="lbl">{lbl}</div>
    </div>
  );
}
