import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight, Bot, Compass, Handshake, Lightbulb, MapPin, Newspaper, ScanLine, Sprout, Store, Users, Wheat, Wind, Droplets,
} from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api } from "../api.js";

const TILES = [
  { to: "/diagnosis", img: "/img/hero-diagnosis.jpg", icon: ScanLine, title: "Diagnose a crop or animal", sub: "Photo or video, answer in seconds" },
  { to: "/marketplace", img: "/img/hero-market.jpg", icon: Store, title: "Marketplace", sub: "Sell produce, find buyers" },
  { to: "/advisory", img: "/img/hero-advisory.jpg", icon: Compass, title: "Farm advisory", sub: "Expand, improve, or drop" },
  { to: "/chat", img: "/img/hero-chat.jpg", icon: Bot, title: "Ask the AI expert", sub: "It already knows your farm" },
  { to: "/news", img: "/img/hero-news.jpg", icon: Newspaper, title: "Agri-News", sub: "Local and global headlines" },
  { to: "/community", img: "/img/hero-community.jpg", icon: Users, title: "Community", sub: "Learn from other farmers" },
];

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState({ diagnoses: 0, listings: 0 });
  const [brief, setBrief] = useState(null);
  const [briefState, setBriefState] = useState("loading");

  useEffect(() => {
    Promise.all([api.diagnosisHistory(), api.myListings()])
      .then(([d, l]) => setStats({ diagnoses: d.length, listings: l.length }))
      .catch(() => {});
    api.briefing()
      .then((b) => { setBrief(b); setBriefState("ready"); })
      .catch(() => setBriefState("error"));
  }, []);

  const isBuyer = user?.role === "buyer";
  const crops = (user?.primary_crops || "").split(",").map((c) => c.trim()).filter(Boolean);
  const profileComplete = !!(user?.location && (isBuyer || crops.length));
  const wx = brief?.weather;

  return (
    <div className="fade-up">
      <section className="page-hero greet-hero">
        <img className="photo" src="/img/hero-home.jpg" alt="" />
        <div className="shade" />
        <div className="meta">
          {user?.location && <span className="badge glass"><MapPin size={13} /> {user.location}</span>}
          <span className="badge glass">{isBuyer ? "Buyer" : "Farmer"}</span>
        </div>
        <div className="ph-body">
          <span className="eyebrow gold">{greeting()}, {user?.full_name?.split(" ")[0]}</span>
          <h1>{brief?.headline || (isBuyer ? "Fresh produce, straight from the farm." : "Here is your farm at a glance.")}</h1>
          <div className="row wrap mt-3">
            {isBuyer ? (
              <button className="btn accent" onClick={() => navigate("/marketplace")}><Store size={17} /> Browse produce</button>
            ) : (
              <button className="btn accent" onClick={() => navigate("/diagnosis")}><ScanLine size={17} /> Diagnose a crop</button>
            )}
            <button className="btn glass" onClick={() => navigate("/chat")}><Bot size={17} /> Ask the AI expert</button>
          </div>
        </div>
      </section>

      {!profileComplete && (
        <div className="alert warn mb-3">
          <Sprout size={18} />
          <div className="grow">
            <strong>Complete your farm profile.</strong>{" "}
            <span className="alert-body">Add your location and crops so advice, news and the AI expert are tailored to you.</span>
          </div>
          <button className="btn sm primary" onClick={() => navigate("/profile")}>Complete profile</button>
        </div>
      )}

      <div className="stat-tiles mb-3">
        <Stat icon={ScanLine} num={stats.diagnoses} lbl="Diagnoses run" />
        <Stat icon={Store} num={stats.listings} lbl={isBuyer ? "My requests" : "My listings"} />
        <Stat icon={Handshake} num={brief?.market_matches ?? "–"} lbl={isBuyer ? "Farmers selling" : "Buyers looking"} gold />
        <Stat icon={Wheat} num={isBuyer ? "–" : crops.length} lbl="Crops tracked" gold />
      </div>

      <div className="grid cols-2 mb-3" style={{ alignItems: "start" }}>
        <div className="card">
          <div className="card-head">
            <h2>Today's focus</h2>
            {brief?.generated_by && <span className="badge">AI brief</span>}
          </div>
          {briefState === "loading" && <Skeleton lines={4} />}
          {briefState === "error" && <p className="muted">The morning brief is unavailable right now.</p>}
          {brief && (
            <>
              <ol className="focus-list">
                {(brief.focus_today || []).map((t, i) => (
                  <li key={i}><span className="n">{i + 1}</span><span>{typeof t === "string" ? t : t.task || t.title}</span></li>
                ))}
              </ol>
              {brief.farm_tip && (
                <div className="tip"><Lightbulb size={18} /><span><strong>Tip.</strong> {brief.farm_tip}</span></div>
              )}
            </>
          )}
        </div>

        <div className="stack">
          {wx && (
            <div className="card">
              <div className="wx-card">
                <div className="wx-temp">{Math.round(wx.current.temp_c)}°</div>
                <div className="grow">
                  <strong>{wx.current.condition}</strong>
                  <div className="xs muted">{wx.location}</div>
                </div>
                <div className="stack gap-xs xs muted">
                  <span className="row gap-xs"><Droplets size={13} /> {wx.current.humidity}%</span>
                  <span className="row gap-xs"><Wind size={13} /> {Math.round(wx.current.wind_kmh)} km/h</span>
                </div>
              </div>
              <div className={"alert mt-2 " + (wx.spray_window.ok ? "success" : "warn")}>
                <div><strong>{wx.spray_window.label}.</strong> <span className="alert-body">{wx.spray_window.reason}</span></div>
              </div>
            </div>
          )}

          <div className="card">
            <div className="card-head">
              <h2>Headlines that matter to you</h2>
              <a className="card-link" onClick={() => navigate("/news")} style={{ cursor: "pointer" }}>All news <ArrowRight size={14} /></a>
            </div>
            {briefState === "loading" && <Skeleton lines={3} />}
            {brief && (brief.highlights || []).length === 0 && <p className="muted">No headlines yet.</p>}
            {brief && (brief.highlights || []).slice(0, 3).map((h, i) => (
              <div key={i} className="headline-item">
                <div className="grow">
                  <h4><a href={h.url} target="_blank" rel="noreferrer">{h.title}</a></h4>
                  <div className="news-meta mt-1">{h.source}</div>
                  {h.why_it_matters && <div className="why"><Lightbulb size={14} /> {h.why_it_matters}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <h2 className="section-title">Explore</h2>
      <div className="grid cols-3">
        {TILES.map(({ to, img, icon: Icon, title, sub }) => (
          <div key={to} className="tile" onClick={() => navigate(to)}>
            <img className="photo" src={img} alt="" loading="lazy" />
            <div className="shade up" />
            <span className="t-icon"><Icon size={19} /></span>
            <strong>{title}</strong>
            <span>{sub}</span>
          </div>
        ))}
      </div>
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

export function Skeleton({ lines = 3 }) {
  return (
    <div>
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="skeleton sk-line" style={{ width: `${92 - i * 12}%` }} />
      ))}
    </div>
  );
}
