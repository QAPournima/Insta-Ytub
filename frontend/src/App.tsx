import { useEffect, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { Clapperboard, Menu, X } from "lucide-react";
import { api } from "./api";
import { NAV_ITEMS } from "./nav";
import { LoginPage } from "./pages/LoginPage";
import { ChannelsPage } from "./pages/ChannelsPage";
import { InputPage } from "./pages/InputPage";
import { OverviewPage } from "./pages/OverviewPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { ShortsPage } from "./pages/ShortsPage";
import { BinPage } from "./pages/BinPage";
import {
  ActivityPage,
  CalendarPage,
  EditingPage,
  IntelligencePage,
  LibraryPage,
  ProductionPage,
  PublishingPage,
  ResearchPage,
  ReviewPage,
  SettingsPage,
  StoryPage,
  WorkspacePage,
} from "./pages/StudioPages";

const GROUPS = ["Studio", "Create", "Publish", "Learn", "Workspace"];

export default function App() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const [loggedIn, setLoggedIn] = useState(false);

  useEffect(() => {
    api.workspace()
      .then(() => setLoggedIn(true))
      .catch(() => setLoggedIn(false))
      .finally(() => setReady(true));
  }, []);

  if (!ready) return <div className="login-shell"><p className="muted">Loading studio…</p></div>;
  if (!loggedIn) return <LoginPage onLoggedIn={() => setLoggedIn(true)} />;

  return (
    <div className="app-shell">
      <aside className={`sidebar${menuOpen ? " open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Clapperboard size={20} /></div>
          <div>
            <strong>AI Video Studio</strong>
            <span>Creator workspace</span>
          </div>
        </div>
        {GROUPS.map((group) => (
          <div className="nav-group" key={group}>
            <p>{group}</p>
            {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
                  onClick={() => setMenuOpen(false)}
                >
                  <Icon size={16} />
                  {item.label}
                </NavLink>
              );
            })}
          </div>
        ))}
      </aside>
      <main className="main">
        <button className="btn secondary menu-toggle" type="button" onClick={() => setMenuOpen((open) => !open)}>
          {menuOpen ? <X size={16} /> : <Menu size={16} />}
          {menuOpen ? "Close menu" : "Open menu"}
        </button>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/channels" element={<ChannelsPage />} />
          <Route path="/monitoring" element={<MonitoringPage />} />
          <Route path="/shorts" element={<ShortsPage />} />
          <Route path="/input" element={<InputPage />} />
          <Route path="/research" element={<ResearchPage />} />
          <Route path="/story" element={<StoryPage />} />
          <Route path="/production" element={<ProductionPage />} />
          <Route path="/editing" element={<EditingPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/calendar" element={<CalendarPage />} />
          <Route path="/publishing" element={<PublishingPage />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/bin" element={<BinPage />} />
          <Route path="/analytics" element={<MonitoringPage />} />
          <Route path="/intelligence" element={<IntelligencePage />} />
          <Route path="/activity" element={<ActivityPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/workspace" element={<WorkspacePage />} />
        </Routes>
      </main>
    </div>
  );
}
