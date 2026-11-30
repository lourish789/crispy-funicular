import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Info } from "lucide-react";
import { useAuth } from "./auth.jsx";
import { BottomNav, BrandMark, Sidebar, Topbar } from "./components/Navbar.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Diagnosis from "./pages/Diagnosis.jsx";
import Advisory from "./pages/Advisory.jsx";
import News from "./pages/News.jsx";
import Marketplace from "./pages/Marketplace.jsx";
import Community from "./pages/Community.jsx";
import Chat from "./pages/Chat.jsx";
import Profile from "./pages/Profile.jsx";

function WakeBanner() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const on = (e) => setSlow(e.detail);
    window.addEventListener("api-slow", on);
    return () => window.removeEventListener("api-slow", on);
  }, []);
  if (!slow) return null;
  return (
    <div className="wake-banner" role="status">
      <span className="spinner" />
      Waking up the server. The first request can take up to a minute.
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return <div className="page-loader"><BrandMark size={26} /></div>;
  }

  if (!user) {
    return (
      <>
        <WakeBanner />
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </>
    );
  }

  return (
    <div className="shell">
      <WakeBanner />
      <Sidebar />
      <div className="main">
        <Topbar />
        <main className="content">
          {user.is_demo && (
            <div className="demo-banner">
              <Info size={17} />
              <span>
                <strong>Demo account.</strong> Marketplace and community posts are sample data.
                <span className="hide-sm"> Log out and create an account to save your own farm.</span>
              </span>
            </div>
          )}
          <Routes>
            <Route path="/login" element={<Navigate to="/" replace />} />
            <Route path="/" element={<Dashboard />} />
            <Route path="/diagnosis" element={<Diagnosis />} />
            <Route path="/advisory" element={<Advisory />} />
            <Route path="/news" element={<News />} />
            <Route path="/marketplace" element={<Marketplace />} />
            <Route path="/community" element={<Community />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
