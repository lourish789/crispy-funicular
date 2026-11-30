import { useEffect, useState } from "react";
import { MapPin, Plus, Search, ShoppingBasket, Trash2, X } from "lucide-react";
import { useAuth } from "../auth.jsx";
import { api } from "../api.js";
import { Avatar, PageHero, formatPrice, timeAgo } from "../components/ui.jsx";

const CATEGORIES = ["all", "produce", "seeds", "fertilizers", "livestock", "tools", "machinery"];
const catImg = (c) => (CATEGORIES.includes(c) && c !== "all" ? `/img/cat-${c}.jpg` : "/img/cat-default.jpg");

// Match a photo to what's actually being sold; order matters ("poultry manure" is fertiliser).
const KEYWORD_IMG = [
  [/manure|compost|fertili[sz]er|npk|urea/i, "/img/cat-fertilizers.jpg"],
  [/sprayer|hoe|cutlass|tool/i, "/img/cat-tools.jpg"],
  [/tractor|harvester|machine/i, "/img/cat-machinery.jpg"],
  [/stem|seedling|seed/i, "/img/cat-default.jpg"],
  [/tomato/i, "/img/p-tomato.jpg"],
  [/pepper|tatashe|chil+i/i, "/img/p-pepper.jpg"],
  [/maize|corn/i, "/img/p-maize.jpg"],
  [/chicken|broiler|poultry|layer|hen|egg/i, "/img/p-poultry.jpg"],
  [/goat|sheep|ram/i, "/img/p-goat.jpg"],
  [/cattle|cow|bull/i, "/img/cat-livestock.jpg"],
  [/vegetable|okra|spinach|ugwu|cabbage|onion/i, "/img/p-vegetables.jpg"],
];
const listingImg = (l) => KEYWORD_IMG.find(([re]) => re.test(l.title))?.[1] || catImg(l.category);

export default function Marketplace() {
  const { user } = useAuth();
  const isFarmer = user?.role !== "buyer";
  const [listings, setListings] = useState([]);
  const [feed, setFeed] = useState([]);
  const [cat, setCat] = useState("all");
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);

  function load() {
    const parts = [];
    if (cat !== "all") parts.push(`category=${cat}`);
    if (search) parts.push(`search=${encodeURIComponent(search)}`);
    api.listings(parts.length ? `?${parts.join("&")}` : "").then(setListings).catch(() => {});
    api.marketFeed().then(setFeed).catch(() => {});
  }
  useEffect(load, [cat]);

  return (
    <div className="fade-up">
      <PageHero
        image="/img/hero-market.jpg"
        eyebrow="Marketplace"
        title={isFarmer ? "Sell straight to the people who buy." : "Buy straight from the farm."}
        actions={
          <button className="btn accent" onClick={() => setShowModal(true)}>
            <Plus size={17} /> {isFarmer ? "Sell something" : "Post a request"}
          </button>
        }
      >
        {isFarmer
          ? "List your produce and inputs, and see exactly what buyers are asking for."
          : "Browse produce and inputs from farmers, and post what you need to source."}
      </PageHero>

      {feed.length > 0 && (
        <section className="mb-3">
          <h2 className="section-title">{isFarmer ? "Buyers looking for produce" : "Fresh from farmers"}</h2>
          <div className="grid cols-3">
            {feed.slice(0, 3).map((l) => <ListingCard key={l.id} l={l} />)}
          </div>
        </section>
      )}

      <h2 className="section-title">All listings</h2>
      <form className="toolbar" onSubmit={(e) => { e.preventDefault(); load(); }}>
        <div className="input-wrap">
          <Search size={17} />
          <input className="input" placeholder="Search tomatoes, maize, sprayers" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <button className="btn outline">Search</button>
      </form>
      <div className="chips scroll mb-3">
        {CATEGORIES.map((c) => (
          <button key={c} className={"chip" + (cat === c ? " active" : "")} onClick={() => setCat(c)}>{c}</button>
        ))}
      </div>

      {listings.length === 0 ? (
        <div className="card empty">
          <span className="empty-icon"><ShoppingBasket size={28} /></span>
          <h3>No listings here yet</h3>
          <p>Try another category, or be the first to post.</p>
        </div>
      ) : (
        <div className="grid cols-3">
          {listings.map((l) => (
            <ListingCard key={l.id} l={l} mine={l.seller_id === user?.id} onDelete={() => api.deleteListing(l.id).then(load)} />
          ))}
        </div>
      )}

      {showModal && <ListingModal isFarmer={isFarmer} onClose={() => setShowModal(false)} onCreated={() => { setShowModal(false); load(); }} />}
    </div>
  );
}

function ListingCard({ l, mine, onDelete }) {
  const wanted = l.listing_type === "buy";
  return (
    <div className="card pad-0 hover listing">
      <div className="listing-img">
        <img src={l.image_url || listingImg(l)} alt="" loading="lazy" onError={(e) => { e.currentTarget.src = listingImg(l); }} />
        <span className={"badge " + (wanted ? "gold" : "solid")}>{wanted ? "Wanted" : l.category}</span>
      </div>
      <div className="listing-body">
        <h3>{l.title}</h3>
        <p className="small muted clamp-2">{l.description}</p>
        <div className="price">
          {formatPrice(l.price, l.currency)} <small>per {l.unit}</small>
        </div>
        <div className="listing-foot">
          <span className="row gap-xs truncate"><MapPin size={13} /> {l.location || "Location not set"}</span>
          {mine ? (
            <button className="btn ghost sm" onClick={onDelete}><Trash2 size={14} /> Delete</button>
          ) : (
            <span className="row gap-xs">
              <Avatar name={l.seller_name || "?"} size="sm" /> {timeAgo(l.created_at)}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

function ListingModal({ isFarmer, onClose, onCreated }) {
  const [form, setForm] = useState({
    title: "", description: "", category: "produce",
    price: "", currency: "NGN", unit: "kg", quantity: 1, location: "", image_url: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.createListing({ ...form, price: parseFloat(form.price), quantity: parseFloat(form.quantity) || 1 });
      onCreated();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <div className="overlay" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <div className="modal-head">
          <div>
            <h2>{isFarmer ? "Sell a product" : "Post a buy request"}</h2>
            <p>{isFarmer ? "Buyers will see this in their feed." : "Farmers will see this in their feed."}</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <div className="modal-body">
          {error && <div className="alert danger mb-3">{error}</div>}
          <div className="field"><label>Title</label><input className="input" value={form.title} onChange={set("title")} required placeholder={isFarmer ? "Fresh Roma tomatoes" : "Looking for 500 kg of maize"} /></div>
          <div className="field"><label>Description</label><textarea className="textarea" rows={3} value={form.description} onChange={set("description")} required /></div>
          <div className="field-row">
            <div className="field"><label>Category</label>
              <select className="select" value={form.category} onChange={set("category")}>
                {CATEGORIES.filter((c) => c !== "all").map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            <div className="field"><label>Quantity</label><input className="input" type="number" min="1" value={form.quantity} onChange={set("quantity")} /></div>
          </div>
          <div className="field-row three">
            <div className="field"><label>Price</label><input className="input" type="number" step="0.01" value={form.price} onChange={set("price")} required /></div>
            <div className="field"><label>Currency</label><input className="input" value={form.currency} onChange={set("currency")} /></div>
            <div className="field"><label>Unit</label><input className="input" value={form.unit} onChange={set("unit")} placeholder="kg, bag, basket" /></div>
          </div>
          <div className="field"><label>Image URL (optional)</label><input className="input" value={form.image_url} onChange={set("image_url")} placeholder="https://" /></div>
        </div>
        <div className="modal-foot">
          <button type="button" className="btn outline" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? <span className="spinner" /> : "Post listing"}</button>
        </div>
      </form>
    </div>
  );
}
