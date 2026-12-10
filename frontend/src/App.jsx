import { useCallback, useEffect, useState } from "react";
import {
  LayoutDashboard,
  Clock,
  Users,
  Video,
  LifeBuoy,
  Building2,
  Shield,
  UserCircle,
  BookOpen,
  LogOut,
  Menu,
  RefreshCw,
  Target,
  Trophy,
} from "lucide-react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";
import AuthPage from "./components/AuthPage";
import DashboardPage from "./components/DashboardPage";
import CheckinsPage from "./components/CheckinsPage";
import PodsPage from "./components/PodsPage";
import PledgesPage from "./components/PledgesPage";
import MeetingsPage from "./components/MeetingsPage";
import RescuesPage from "./components/RescuesPage";
import LeaderboardDigestPage from "./components/LeaderboardDigestPage";
import DirectoryPage from "./components/DirectoryPage";
import AdminPage from "./components/AdminPage";
import ProfilePage from "./components/ProfilePage";

const BASE_NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", subtitle: "Overview & daily sprint progress", icon: LayoutDashboard },
  { id: "checkins", label: "Check-ins", subtitle: "Log study sprints & react to podmates", icon: Clock },
  { id: "pods", label: "Study Pods", subtitle: "Create, join & manage your pods", icon: Users },
  { id: "pledges", label: "Weekly Pledges", subtitle: "Set targets & track prorated progress", icon: Target },
  { id: "meetings", label: "Google Meet", subtitle: "Live peer study video rooms", icon: Video },
  { id: "rescues", label: "Peer Rescues", subtitle: "Request help & rescue podmates", icon: LifeBuoy },
  { id: "leaderboard", label: "Leaderboard & Digest", subtitle: "Pod streaks, top helpers & weekly digests", icon: Trophy },
  { id: "directory", label: "Campuses & Subjects", subtitle: "Browse or manage campuses & subjects", icon: Building2 },
  { id: "profile", label: "Profile", subtitle: "Your account details & settings", icon: UserCircle },
];

const ADMIN_NAV_ITEM = {
  id: "admin",
  label: "Admin & Moderation",
  subtitle: "Users, roles, catalog & anomaly moderation",
  icon: Shield,
};

export default function App() {
  const [user, setUser] = useState(null);
  const [bootstrapping, setBootstrapping] = useState(true);
  const [page, setPage] = useState(() => {
    const hash = window.location.hash.replace("#", "");
    const valid = [...BASE_NAV_ITEMS, ADMIN_NAV_ITEM].some((n) => n.id === hash);
    return valid ? hash : "dashboard";
  });
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [pods, setPods] = useState([]);
  const [checkins, setCheckins] = useState([]);
  const [checkinScope, setCheckinScope] = useState("all");
  const [campuses, setCampuses] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [openRescuesCount, setOpenRescuesCount] = useState(0);
  const [pendingInvitesCount, setPendingInvitesCount] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const [toasts, setToasts] = useState([]);

  const notify = useCallback((message, type = "default") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3400);
  }, []);

  const handleLogout = useCallback(() => {
    setToken(null);
    setUser(null);
    setPods([]);
    setCheckins([]);
    setCampuses([]);
    setSubjects([]);
    setOpenRescuesCount(0);
    setPendingInvitesCount(0);
    setPage("dashboard");
    window.location.hash = "dashboard";
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      handleLogout();
      notify("Session expired. Please sign in again.", "error");
    });
  }, [handleLogout, notify]);

  const loadWorkspaceData = useCallback(
    async (scope = checkinScope) => {
      setRefreshing(true);
      try {
        const [podsData, checkinsData, campusesData, subjectsData, invitesData] =
          await Promise.all([
            api.getMyPods(),
            api.getCheckins(scope),
            api.getCampuses(),
            api.getSubjects(),
            api.getIncomingInvites().catch(() => []),
          ]);

        setPods(podsData);
        setCheckins(checkinsData);
        setCampuses(campusesData);
        setSubjects(subjectsData);
        setPendingInvitesCount(
          invitesData.filter((i) => i.status === "pending").length
        );

        if (podsData.length > 0) {
          const rescuesByPod = await Promise.all(
            podsData.map((p) => api.getPodRescues(p.id).catch(() => []))
          );
          const openCount = rescuesByPod
            .flat()
            .filter((r) => r.status === "open").length;
          setOpenRescuesCount(openCount);
        } else {
          setOpenRescuesCount(0);
        }
      } catch (err) {
        notify(err.message, "error");
      } finally {
        setRefreshing(false);
      }
    },
    [checkinScope, notify]
  );

  const loadSession = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setBootstrapping(false);
      return;
    }

    try {
      const me = await api.getMe();
      setUser(me);
      await loadWorkspaceData("all");
    } catch {
      handleLogout();
    } finally {
      setBootstrapping(false);
    }
  }, [handleLogout, loadWorkspaceData]);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  function navigate(nextPage) {
    setPage(nextPage);
    window.location.hash = nextPage;
    setMobileMenuOpen(false);
  }

  async function handleScopeChange(nextScope) {
    setCheckinScope(nextScope);
    try {
      const data = await api.getCheckins(nextScope);
      setCheckins(data);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  if (bootstrapping) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "var(--text-muted)",
          fontWeight: 500,
        }}
      >
        Loading GroupSprint...
      </div>
    );
  }

  if (!user) {
    return (
      <>
        <AuthPage onAuthSuccess={loadSession} />
        <div className="toast-container">
          {toasts.map((t) => (
            <div key={t.id} className={`toast ${t.type}`}>
              {t.message}
            </div>
          ))}
        </div>
      </>
    );
  }

  const isAdminOrMod = ["admin", "org_admin", "campus_admin"].includes(user.role);
  const navItems = isAdminOrMod
    ? [
        ...BASE_NAV_ITEMS.slice(0, 8),
        ADMIN_NAV_ITEM,
        BASE_NAV_ITEMS[8],
      ]
    : BASE_NAV_ITEMS;

  const activePage = navItems.some((n) => n.id === page) ? page : "dashboard";
  const currentNav = navItems.find((n) => n.id === activePage) || navItems[0];

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${mobileMenuOpen ? "open" : ""}`}
        onClick={() => setMobileMenuOpen(false)}
      />

      <aside className={`sidebar ${mobileMenuOpen ? "open" : ""}`}>
        <div>
          <div className="sidebar-brand">
            <span className="brand-mark solid">
              <BookOpen size={19} />
            </span>
            <span>GroupSprint</span>
          </div>

          <nav className="nav-list">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-item ${activePage === item.id ? "active" : ""}`}
                  onClick={() => navigate(item.id)}
                >
                  <Icon size={18} />
                  <span style={{ flex: 1 }}>{item.label}</span>
                  {item.id === "meetings" && pendingInvitesCount > 0 && (
                    <span className="badge badge-primary">
                      {pendingInvitesCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="avatar">
              {(user.name || "U").slice(0, 2).toUpperCase()}
            </div>
            <div className="user-chip-meta">
              <div className="user-chip-name">{user.name}</div>
              <div className="user-chip-role">{user.role}</div>
            </div>
          </div>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            style={{ width: "100%" }}
            onClick={handleLogout}
          >
            <LogOut size={14} /> Sign Out
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={18} />
            </button>
            <div>
              <h2>{currentNav.label}</h2>
              <div className="topbar-sub">{currentNav.subtitle}</div>
            </div>
          </div>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={refreshing}
            onClick={() => loadWorkspaceData(checkinScope)}
          >
            <RefreshCw size={14} />
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </header>

        <main className="page-content">
          {activePage === "dashboard" && (
            <DashboardPage
              user={user}
              pods={pods}
              checkins={checkins}
              openRescuesCount={openRescuesCount}
              onNavigate={navigate}
            />
          )}

          {activePage === "checkins" && (
            <CheckinsPage
              user={user}
              checkins={checkins}
              pods={pods}
              subjects={subjects}
              scope={checkinScope}
              onScopeChange={handleScopeChange}
              onRefresh={() => loadWorkspaceData(checkinScope)}
              notify={notify}
            />
          )}

          {activePage === "pods" && (
            <PodsPage
              pods={pods}
              campuses={campuses}
              onRefresh={() => loadWorkspaceData(checkinScope)}
              onNavigate={navigate}
              notify={notify}
            />
          )}

          {activePage === "pledges" && (
            <PledgesPage
              user={user}
              pods={pods}
              notify={notify}
            />
          )}

          {activePage === "meetings" && (
            <MeetingsPage
              user={user}
              pods={pods}
              notify={notify}
              onInvitesChanged={(invs) =>
                setPendingInvitesCount(
                  invs.filter((i) => i.status === "pending").length
                )
              }
            />
          )}

          {activePage === "rescues" && (
            <RescuesPage
              user={user}
              pods={pods}
              subjects={subjects}
              onRescuesChanged={() => loadWorkspaceData(checkinScope)}
              notify={notify}
            />
          )}

          {activePage === "leaderboard" && (
            <LeaderboardDigestPage
              user={user}
              campuses={campuses}
              subjects={subjects}
              notify={notify}
            />
          )}

          {activePage === "directory" && (
            <DirectoryPage
              user={user}
              campuses={campuses}
              subjects={subjects}
              onRefresh={() => loadWorkspaceData(checkinScope)}
              notify={notify}
            />
          )}

          {activePage === "admin" && isAdminOrMod && (
            <AdminPage
              user={user}
              campuses={campuses}
              subjects={subjects}
              onWorkspaceRefresh={() => loadWorkspaceData(checkinScope)}
              notify={notify}
            />
          )}

          {activePage === "profile" && (
            <ProfilePage
              user={user}
              onProfileUpdated={(updated) => setUser(updated)}
              onLogout={handleLogout}
              notify={notify}
            />
          )}
        </main>
      </div>

      <div className="toast-container">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            {t.message}
          </div>
        ))}
      </div>
    </div>
  );
}
