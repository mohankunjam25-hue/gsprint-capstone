import { useCallback, useEffect, useState } from "react";
import {
  Shield,
  Users,
  Building2,
  BookMarked,
  Clock,
  LifeBuoy,
  Video,
  Search,
  UserCog,
} from "lucide-react";
import { api } from "../api";
import DirectoryPage from "./DirectoryPage";

export default function AdminPage({
  user,
  campuses,
  subjects,
  onWorkspaceRefresh,
  notify,
}) {
  const isOrgAdmin = user.role === "admin" || user.role === "org_admin";
  const [tab, setTab] = useState(isOrgAdmin ? "overview" : "moderation");
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [adminPods, setAdminPods] = useState([]);
  const [adminRescues, setAdminRescues] = useState([]);
  const [flags, setFlags] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    try {
      const flagPromise = api.getModerationFlags().catch(() => []);
      if (isOrgAdmin) {
        const [ov, uList, pList, rList, fList] = await Promise.all([
          api.getAdminOverview(),
          api.getAdminUsers(),
          api.getAdminPods(),
          api.getAdminRescues(),
          flagPromise,
        ]);
        setOverview(ov);
        setUsers(uList);
        setAdminPods(pList);
        setAdminRescues(rList);
        setFlags(Array.isArray(fList) ? fList : []);
      } else {
        const fList = await api.getModerationFlags();
        setFlags(Array.isArray(fList) ? fList : []);
      }
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  }, [isOrgAdmin, notify]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  async function handleResolveFlag(flagId, resolution) {
    setBusyId(`flag-${flagId}`);
    try {
      await api.resolveModerationFlag(flagId, resolution);
      notify(
        resolution === "invalidate"
          ? "Check-in invalidated & voided"
          : "Anomaly flag dismissed as valid",
        "success"
      );
      await loadAdminData();
      await onWorkspaceRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRoleChange(targetUser, nextRole) {
    setBusyId(`user-${targetUser.id}`);
    try {
      await api.updateUserRole(targetUser.id, nextRole);
      notify(`${targetUser.name} is now ${nextRole}`, "success");
      await loadAdminData();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusyId(null);
    }
  }

  async function handleTogglePodStatus(pod) {
    const nextStatus = pod.status === "active" ? "archived" : "active";
    setBusyId(`pod-${pod.id}`);
    try {
      await api.updatePodStatus(pod.id, nextStatus);
      notify(`Pod "${pod.name}" marked ${nextStatus}`, "success");
      await loadAdminData();
      await onWorkspaceRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusyId(null);
    }
  }

  const filteredUsers = users.filter(
    (u) =>
      u.name.toLowerCase().includes(search.toLowerCase()) ||
      u.email.toLowerCase().includes(search.toLowerCase()) ||
      u.role.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <>
      <div className="card" style={{ background: "linear-gradient(135deg, #eef2ff 0%, #ffffff 75%)" }}>
        <div className="card-header" style={{ marginBottom: 0, flexWrap: "wrap" }}>
          <div>
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Shield size={18} color="#4f46e5" /> Admin Control Panel
            </h3>
            <p className="card-subtitle">
              Manage users &amp; roles, campuses, subjects, study pods, and rescues
            </p>
          </div>

          <div className="tabs" style={{ flexWrap: "wrap" }}>
            {[
              ...(isOrgAdmin
                ? [
                    { id: "overview", label: "Overview" },
                    { id: "users", label: `Users (${users.length})` },
                    { id: "catalog", label: "Campuses & Subjects" },
                    { id: "pods", label: `Pods & Rescues` },
                  ]
                : []),
              { id: "moderation", label: `Moderation Flags (${flags.length})` },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                className={`tab-btn ${tab === t.id ? "active" : ""}`}
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {loading && !overview ? (
        <div className="card">
          <div className="empty-state">
            <p>Loading admin panel...</p>
          </div>
        </div>
      ) : (
        <>
          {tab === "overview" && overview && (
            <>
              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-label">
                    <span>Total Users</span>
                    <Users size={16} color="#4f46e5" />
                  </div>
                  <div className="stat-value">{overview.total_users}</div>
                  <div className="stat-foot">{overview.total_admins} admin(s)</div>
                </div>

                <div className="stat-card">
                  <div className="stat-label">
                    <span>Active Pods</span>
                    <Users size={16} color="#059669" />
                  </div>
                  <div className="stat-value">{overview.active_pods}</div>
                  <div className="stat-foot">{overview.total_pods} total created</div>
                </div>

                <div className="stat-card">
                  <div className="stat-label">
                    <span>Total Study Minutes</span>
                    <Clock size={16} color="#4f46e5" />
                  </div>
                  <div className="stat-value">{overview.total_study_minutes}</div>
                  <div className="stat-foot">
                    Across {overview.active_checkins} valid check-ins
                  </div>
                </div>

                <div className="stat-card">
                  <div className="stat-label">
                    <span>Live Meet Rooms</span>
                    <Video size={16} color="#059669" />
                  </div>
                  <div className="stat-value">{overview.active_meetings}</div>
                  <div className="stat-foot">
                    {overview.open_rescues} open / {overview.completed_rescues} solved rescues
                  </div>
                </div>
              </div>

              <div className="grid-2">
                <div className="card">
                  <div className="card-header">
                    <div>
                      <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <Building2 size={17} color="#4f46e5" /> Platform Setup
                      </h3>
                      <p className="card-subtitle">
                        Campuses and subjects available to students
                      </p>
                    </div>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => setTab("catalog")}
                    >
                      Manage Catalog
                    </button>
                  </div>
                  <div style={{ display: "flex", gap: 16 }}>
                    <div>
                      <strong style={{ fontSize: "1.4rem" }}>{overview.total_campuses}</strong>
                      <div className="field-hint">Campuses</div>
                    </div>
                    <div>
                      <strong style={{ fontSize: "1.4rem" }}>{overview.total_subjects}</strong>
                      <div className="field-hint">Subjects</div>
                    </div>
                  </div>
                </div>

                <div className="card">
                  <div className="card-header">
                    <div>
                      <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <LifeBuoy size={17} color="#d97706" /> Rescue Health
                      </h3>
                      <p className="card-subtitle">
                        Peer rescue activity across all pods
                      </p>
                    </div>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => setTab("pods")}
                    >
                      View All
                    </button>
                  </div>
                  <div style={{ display: "flex", gap: 16 }}>
                    <div>
                      <strong style={{ fontSize: "1.4rem" }}>{overview.open_rescues}</strong>
                      <div className="field-hint">Open Rescues</div>
                    </div>
                    <div>
                      <strong style={{ fontSize: "1.4rem" }}>{overview.completed_rescues}</strong>
                      <div className="field-hint">Completed</div>
                    </div>
                  </div>
                </div>
              </div>
            </>
          )}

          {tab === "users" && (
            <div className="card">
              <div className="card-header" style={{ flexWrap: "wrap" }}>
                <div>
                  <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <UserCog size={18} color="#4f46e5" /> Users &amp; Role Permissions
                  </h3>
                  <p className="card-subtitle">
                    Promote students to admin or revert admin roles
                  </p>
                </div>

                <div style={{ position: "relative", minWidth: 230 }}>
                  <Search
                    size={15}
                    style={{
                      position: "absolute",
                      left: 11,
                      top: "50%",
                      transform: "translateY(-50%)",
                      color: "var(--text-muted)",
                    }}
                  />
                  <input
                    className="input"
                    style={{ paddingLeft: 34 }}
                    placeholder="Search name, email, role..."
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </div>
              </div>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredUsers.map((u) => {
                      const isSelf = u.id === user.id;
                      return (
                        <tr key={u.id}>
                          <td>#{u.id}</td>
                          <td>
                            <strong>{u.name}</strong>
                            {isSelf && (
                              <span className="badge badge-muted" style={{ marginLeft: 6 }}>
                                You
                              </span>
                            )}
                          </td>
                          <td>{u.email}</td>
                          <td>
                            <span
                              className={`badge ${
                                u.role === "admin" ? "badge-primary" : "badge-muted"
                              }`}
                            >
                              {u.role}
                            </span>
                          </td>
                          <td>
                            <select
                              className="select"
                              style={{ width: "auto", padding: "4px 8px", fontSize: "0.84rem" }}
                              disabled={isSelf || busyId === `user-${u.id}`}
                              value={u.role}
                              onChange={(e) => handleRoleChange(u, e.target.value)}
                            >
                              {["student", "member", "campus_admin", "org_admin", "admin"].map((roleOpt) => (
                                <option key={roleOpt} value={roleOpt}>
                                  {roleOpt}
                                </option>
                              ))}
                            </select>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === "catalog" && (
            <DirectoryPage
              user={user}
              campuses={campuses}
              subjects={subjects}
              onRefresh={async () => {
                await onWorkspaceRefresh();
                await loadAdminData();
              }}
              notify={notify}
            />
          )}

          {tab === "pods" && (
            <div className="grid-2">
              <div className="card">
                <div className="card-header">
                  <div>
                    <h3 className="card-title">All Study Pods ({adminPods.length})</h3>
                    <p className="card-subtitle">Archive or reactivate pods across campuses</p>
                  </div>
                </div>
                {adminPods.length === 0 ? (
                  <div className="empty-state">
                    <p>No pods created yet.</p>
                  </div>
                ) : (
                  <div className="list-stack">
                    {adminPods.map((p) => (
                      <div key={p.id} className="feed-item">
                        <div className="feed-top">
                          <div>
                            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                              <strong>{p.name}</strong>
                              <span
                                className={`badge ${
                                  p.status === "active" ? "badge-success" : "badge-muted"
                                }`}
                              >
                                {p.status}
                              </span>
                              <span className="badge badge-primary">
                                {p.member_count}/6 members
                              </span>
                            </div>
                            <div className="field-hint" style={{ marginTop: 3 }}>
                              {p.campus_name} • Owner: {p.creator_name} • Code: {p.invite_code}
                            </div>
                          </div>
                          <button
                            type="button"
                            className={`btn btn-sm ${
                              p.status === "active" ? "btn-danger-soft" : "btn-success-soft"
                            }`}
                            disabled={busyId === `pod-${p.id}`}
                            onClick={() => handleTogglePodStatus(p)}
                          >
                            {p.status === "active" ? "Archive" : "Activate"}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="card">
                <div className="card-header">
                  <div>
                    <h3 className="card-title">All Rescue Requests ({adminRescues.length})</h3>
                    <p className="card-subtitle">Cross-pod peer rescue activity</p>
                  </div>
                </div>
                {adminRescues.length === 0 ? (
                  <div className="empty-state">
                    <p>No rescue requests yet.</p>
                  </div>
                ) : (
                  <div className="list-stack">
                    {adminRescues.map((r) => (
                      <div key={r.id} className="feed-item">
                        <div className="feed-top">
                          <div>
                            <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                              <strong>{r.requester_name}</strong>
                              <span className="badge badge-muted">{r.pod_name}</span>
                              <span className="badge badge-primary">{r.subject_name}</span>
                              <span
                                className={`badge ${
                                  r.status === "open"
                                    ? "badge-warning"
                                    : r.status === "completed"
                                    ? "badge-success"
                                    : "badge-muted"
                                }`}
                              >
                                {r.status}
                              </span>
                            </div>
                            <p className="feed-note" style={{ marginTop: 6 }}>
                              {r.topic_note}
                            </p>
                            {r.helper_name && (
                              <div className="field-hint" style={{ marginTop: 4 }}>
                                Helped by {r.helper_name}
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
          {tab === "moderation" && (
            <div className="card">
              <div className="card-header">
                <div>
                  <h3 className="card-title">Anomaly Flag Moderation ({flags.length})</h3>
                  <p className="card-subtitle">
                    Dismiss valid study sessions or invalidate duplicate/suspicious check-ins (BR-14)
                  </p>
                </div>
              </div>

              {flags.length === 0 ? (
                <div className="empty-state">
                  <p>No open anomaly flags in your campus scope.</p>
                </div>
              ) : (
                <div className="list-stack">
                  {flags.map((f) => (
                    <div key={f.flag_id} className="feed-item">
                      <div className="feed-top">
                        <div>
                          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                            <strong>{f.student_name}</strong>
                            <span className="badge badge-warning">{f.reason}</span>
                            <span className="badge badge-primary">{f.duration_minutes} min</span>
                            {f.campus_id && (
                              <span className="badge badge-muted">Campus #{f.campus_id}</span>
                            )}
                          </div>
                          <p className="feed-note" style={{ marginTop: 6 }}>{f.topic_note}</p>
                        </div>

                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button
                            type="button"
                            className="btn btn-success-soft btn-sm"
                            disabled={busyId === `flag-${f.flag_id}`}
                            onClick={() => handleResolveFlag(f.flag_id, "dismiss")}
                          >
                            Dismiss (Valid)
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-soft btn-sm"
                            disabled={busyId === `flag-${f.flag_id}`}
                            onClick={() => handleResolveFlag(f.flag_id, "invalidate")}
                          >
                            Invalidate Check-in
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </>
  );
}
