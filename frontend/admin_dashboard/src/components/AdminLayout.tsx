import {
  Activity,
  BarChart3,
  ChevronDown,
  ClipboardList,
  FileClock,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Shield,
  Sun,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/reports", label: "All reports", icon: FileText },
  { to: "/review-queue", label: "Review queue", icon: FileClock },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
];

const intelligenceItems = [
  { to: "/ai-analysis", label: "AI analysis", icon: Activity },
  { to: "/ocr-analysis", label: "OCR analysis", icon: ClipboardList },
  { to: "/rule-engine", label: "Rule engine", icon: Shield },
];

const unavailableItems = [
  { label: "Citizens", icon: Users },
];

export function AdminLayout({
  darkMode,
  onToggleTheme,
}: {
  darkMode: boolean;
  onToggleTheme: () => void;
}) {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const analysisLabels: Record<string, string> = {
    "/ai-analysis": "AI analysis",
    "/ocr-analysis": "OCR analysis",
    "/rule-engine": "Rule engine",
  };
  const currentLabel =
    location.pathname === "/"
      ? "Dashboard"
      : location.pathname.startsWith("/reports/")
        ? "Report details"
        : analysisLabels[location.pathname]
          ?? navItems.find((item) => item.to === location.pathname)?.label
          ?? "Admin";

  function signOut() {
    logout();
    navigate("/");
  }

  return (
    <div className="shell">
      {mobileOpen && <button className="mobile-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Shield size={22} strokeWidth={2.5} /></div>
          <div>
            <strong>TRAFFIC<span>AI</span></strong>
            <small>RTO CONTROL CENTER</small>
          </div>
          <button className="icon-button mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={18} /></button>
        </div>
        <div className="office-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setMobileOpen(false)}
            >
              <Icon size={18} />
              <span>{label}</span>
              {label === "Review queue" && <span className="nav-indicator" />}
            </NavLink>
          ))}
        </nav>
        <div className="office-label muted-label">INTELLIGENCE</div>
        <nav className="side-nav" aria-label="Intelligence analysis">
          {intelligenceItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setMobileOpen(false)}
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="office-label muted-label">OTHER MODULES</div>
        <nav className="side-nav" aria-label="Unavailable modules">
          {unavailableItems.map(({ label, icon: Icon }) => (
            <div className="nav-link nav-disabled" key={label} title="Not provided by the current backend">
              <Icon size={18} /><span>{label}</span><span className="soon-dot" />
            </div>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <div className="help-shield"><Shield size={18} /></div>
            <div><strong>Secure workspace</strong><small>Protected admin access</small></div>
          </div>
          <button className="nav-link logout-link" onClick={signOut}><LogOut size={18} /><span>Sign out</span></button>
          <div className="sidebar-foot">TRAFFICAI ADMIN <span>•</span> v1.0</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={21} /></button>
          <div className="breadcrumbs"><span>RTO Portal</span><span className="crumb-slash">/</span><strong>{currentLabel}</strong></div>
          <div className="topbar-actions">
            <button className="icon-button theme-toggle" onClick={onToggleTheme} aria-label={`Switch to ${darkMode ? "light" : "dark"} theme`}>
              {darkMode ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <div className="profile-wrap">
              <button className="profile-trigger" onClick={() => setProfileOpen((open) => !open)}>
                <span className="avatar">{initials(user?.full_name)}</span>
                <span className="profile-name"><strong>{user?.full_name || "Administrator"}</strong><small>RTO Administrator</small></span>
                <ChevronDown size={15} className={profileOpen ? "chevron-up" : ""} />
              </button>
              {profileOpen && (
                <div className="profile-menu">
                  <button onClick={() => { navigate("/profile"); setProfileOpen(false); }}>My profile</button>
                  <button onClick={signOut}>Sign out</button>
                </div>
              )}
            </div>
          </div>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
    </div>
  );
}

export function initials(name?: string | null): string {
  if (!name?.trim()) return "RA";
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}
