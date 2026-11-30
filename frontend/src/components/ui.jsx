// Small shared UI pieces: photo page header, avatar, price formatting.

export function PageHero({ image, eyebrow, title, children, actions, tall = false, className = "" }) {
  return (
    <section className={`page-hero${tall ? " tall" : ""} ${className}`}>
      {image && <img className="photo" src={image} alt="" />}
      <div className="shade" />
      <div className="ph-body">
        {eyebrow && <span className="eyebrow gold">{eyebrow}</span>}
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions && <div className="ph-actions">{actions}</div>}
    </section>
  );
}

const AVATAR_TONES = ["c1", "c2", "c3", "c4", "c5"];

export function Avatar({ name = "", size = "", className = "" }) {
  const initials = name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("") || "U";
  const tone = AVATAR_TONES[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % AVATAR_TONES.length];
  return <span className={`avatar ${size} ${tone} ${className}`}>{initials}</span>;
}

export function formatPrice(amount, currency = "USD") {
  try {
    return new Intl.NumberFormat("en", {
      style: "currency",
      currencyDisplay: "narrowSymbol",
      currency: (currency || "USD").toUpperCase(),
      maximumFractionDigits: amount % 1 === 0 ? 0 : 2,
    }).format(amount);
  } catch {
    return `${currency} ${Number(amount).toLocaleString()}`;
  }
}

export function timeAgo(iso) {
  const d = new Date(iso);
  const s = Math.max(0, (Date.now() - d.getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 86400 * 7) return `${Math.floor(s / 86400)}d ago`;
  return d.toLocaleDateString();
}
