import { useEffect, useState } from "react";
import { Globe, MapPin, RefreshCw } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api } from "../api.js";
import { PageHero, timeAgo } from "../components/ui.jsx";
import { Skeleton } from "./Dashboard.jsx";

// Rotate a few local photos for headlines that don't ship their own image.
const FALLBACKS = ["/img/hero-news.jpg", "/img/hero-profile.jpg", "/img/hero-advisory.jpg", "/img/cat-default.jpg", "/img/hero-home.jpg"];

export default function News() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loc, setLoc] = useState(user?.location || user?.country || "");
  const [busy, setBusy] = useState(true);

  function load(location) {
    setBusy(true);
    api.news(location).then(setData).catch(() => {}).finally(() => setBusy(false));
  }
  useEffect(() => load(loc), []);

  const items = (scope) => (data?.articles || []).filter((a) => a.scope === scope);

  return (
    <div className="fade-up">
      <PageHero image="/img/hero-news.jpg" eyebrow="Agri-News" title="What's moving in agriculture.">
        Hyper-local headlines for your region, alongside the global stories that shape prices and policy.
      </PageHero>

      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); load(loc); }}>
        <div className="input-wrap">
          <MapPin size={17} />
          <input className="input" placeholder="Filter by location, e.g. Kaduna or Nigeria" value={loc} onChange={(e) => setLoc(e.target.value)} />
        </div>
        <button className="btn primary" disabled={busy}><RefreshCw size={16} /> Update</button>
        {data?.cached && <span className="xs muted">Served from cache</span>}
      </form>

      {busy && !data && <div className="grid cols-3">{[0, 1, 2].map((i) => <div key={i} className="card"><Skeleton lines={4} /></div>)}</div>}

      {data && ["local", "global"].map((scope) => {
        const list = items(scope);
        if (!list.length) return null;
        return (
          <section key={scope} className="mb-3">
            <h2 className="section-title">
              {scope === "local" ? <><MapPin size={18} /> Local · {data.location || "your region"}</> : <><Globe size={18} /> Global</>}
            </h2>
            <div className="grid cols-3">
              {list.map((a, i) => (
                <a key={i} className="card hover pad-0" href={a.url || "#"} target="_blank" rel="noreferrer">
                  <img
                    className="news-img"
                    style={{ borderRadius: 0 }}
                    src={a.image_url || FALLBACKS[i % FALLBACKS.length]}
                    alt=""
                    loading="lazy"
                    onError={(e) => { e.currentTarget.src = FALLBACKS[i % FALLBACKS.length]; }}
                  />
                  <div className="news-card" style={{ padding: "14px 16px 16px" }}>
                    <div className="news-meta">
                      <span className={"badge " + (scope === "local" ? "gold" : "green")}>{a.source || "News"}</span>
                      {a.published_at && <span>{timeAgo(a.published_at)}</span>}
                    </div>
                    <h3 className="clamp-3">{a.title}</h3>
                    {a.description && <p className="small muted clamp-3">{a.description}</p>}
                  </div>
                </a>
              ))}
            </div>
          </section>
        );
      })}

      {data && !(data.articles || []).length && <div className="card empty"><h3>No headlines found</h3><p>Try a broader location, such as your country.</p></div>}
    </div>
  );
}
