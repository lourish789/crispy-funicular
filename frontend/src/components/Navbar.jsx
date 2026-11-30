import { useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Bot, Compass, Ellipsis, House, LogOut, Newspaper, ScanLine, Sprout, Store, UserRound, Users,
} from "lucide-react";
import { useAuth } from "../auth.jsx";
import { Avatar } from "./ui.jsx";

export const NAV = [
  { to: "/", label: "Dashboard", icon: House },
  { to: "/diagnosis", label: "Diagnose", icon: ScanLine },
  { to: "/advisory", label: "Advisory", icon: Compass },
  { to: "/marketplace", label: "Marketplace", icon: Store },
  { to: "/news", label: "Agri-News", icon: Newspaper },
  { to: "/community", label: "Community", icon: Users },
  { to: "/chat", label: "AI Expert", icon: Bot },
];

export function BrandMark({ size = 20 }) {
  return (
    <span className="brand-mark">
      <Sprout size={size} strokeWidth={2.2} />
    </span>
  );
}

export function Sidebar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  return (
    <aside className="sidebar">
      <div className="brand">
        <BrandMark />
        <div>
          <div className="brand-name">AgriTech Suite</div>
          <div className="brand-sub">Farm intelligence</div>
        </div>
      </div>
      <nav className="nav">
        <div className="nav-label">Workspace</div>
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}>
            <Icon size={19} strokeWidth={2} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-foot">
        <NavLink to="/profile" className="user-card">
          <Avatar name={user?.full_name} />
          <div className="user-meta">
            <div className="user-name truncate">{user?.full_name}</div>
            <div className="xs muted">{user?.role === "buyer" ? "Buyer account" : "Farmer account"}</div>
          </div>
        </NavLink>
        <button className="btn ghost sm block" onClick={() => { logout(); navigate("/login"); }}>
          <LogOut size={16} /> Log out
        </button>
      </div>
    </aside>
  );
}

export function Topbar() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const current = NAV.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to)));
  const title = pathname.startsWith("/profile") ? "Farm profile" : current?.label || "";
  return (
    <header className="topbar">
      <div className="topbar-brand row gap-sm">
        <BrandMark size={18} />
        <strong>AgriTech Suite</strong>
      </div>
      <div className="topbar-title">{title}</div>
      <div className="grow" />
      {user?.is_demo && <span className="badge gold">Demo account</span>}
      <NavLink to="/profile" aria-label="Profile"><Avatar name={user?.full_name} size="sm" /></NavLink>
    </header>
  );
}

const BOTTOM = [
  { to: "/", label: "Home", icon: House },
  { to: "/marketplace", label: "Market", icon: Store },
  { to: "/diagnosis", label: "Diagnose", icon: ScanLine, center: true },
  { to: "/chat", label: "AI Expert", icon: Bot },
];

export function BottomNav() {
  const [more, setMore] = useState(false);
  const { logout } = useAuth();
  const navigate = useNavigate();
  const go = (to) => { setMore(false); navigate(to); };
  return (
    <>
      <nav className="bottom-nav">
        {BOTTOM.map(({ to, label, icon: Icon, center }) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => "bn-item" + (isActive ? " active" : "") + (center ? " center" : "")}>
            <span className="bn-icon"><Icon size={center ? 24 : 20} /></span>
            {label}
          </NavLink>
        ))}
        <button className="bn-item" onClick={() => setMore(true)}>
          <span className="bn-icon"><Ellipsis size={20} /></span>
          More
        </button>
      </nav>
      {more && (
        <div className="overlay sheet-overlay" onClick={() => setMore(false)}>
          <div className="sheet" onClick={(e) => e.stopPropagation()}>
            <div className="sheet-handle" />
            {[
              { to: "/advisory", label: "Farm advisory", icon: Compass },
              { to: "/news", label: "Agri-News", icon: Newspaper },
              { to: "/community", label: "Community", icon: Users },
              { to: "/profile", label: "Farm profile", icon: UserRound },
            ].map(({ to, label, icon: Icon }) => (
              <button key={to} className="sheet-link" onClick={() => go(to)}>
                <span className="sheet-icon"><Icon size={19} /></span>
                {label}
              </button>
            ))}
            <button className="sheet-link" onClick={() => { setMore(false); logout(); navigate("/login"); }}>
              <span className="sheet-icon"><LogOut size={19} /></span>
              Log out
            </button>
          </div>
        </div>
      )}
    </>
  );
}
