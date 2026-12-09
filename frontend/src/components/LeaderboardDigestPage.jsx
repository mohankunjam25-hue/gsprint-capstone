import { useCallback, useEffect, useState } from "react";
import { Trophy, Award, FileText, Flame, Sparkles } from "lucide-react";
import { api } from "../api";

export default function LeaderboardDigestPage({
  user,
  campuses = [],
  subjects = [],
  notify,
}) {
  const [tab, setTab] = useState("pods");
  const [podBoard, setPodBoard] = useState(null);
  const [helperBoard, setHelperBoard] = useState(null);
  const [digest, setDigest] = useState(null);
  const [campusFilter, setCampusFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [digestCampusId, setDigestCampusId] = useState("");
  const [digestWeekKey, setDigestWeekKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);

  const canGenerateDigest = user.role === "admin" || user.role === "org_admin";

  const loadLeaderboards = useCallback(async () => {
    setLoading(true);
    try {
      const [podsRes, helpersRes] = await Promise.all([
        api.getPodLeaderboard(20, 0),
        api.getHelperLeaderboard({
          campusId: campusFilter || undefined,
          subjectId: subjectFilter || undefined,
        }),
      ]);
      setPodBoard(podsRes);
      setHelperBoard(helpersRes);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  }, [campusFilter, subjectFilter, notify]);

  const loadDigest = useCallback(async () => {
    setLoading(true);
    try {
      const d = await api.getWeeklyDigest({
        weekKey: digestWeekKey.trim() || undefined,
        campusId: digestCampusId || undefined,
      });
      setDigest(d);
    } catch (err) {
      setDigest(null);
      if (!String(err.message).toLowerCase().includes("not found")) {
        notify(err.message, "error");
      }
    } finally {
      setLoading(false);
    }
  }, [digestWeekKey, digestCampusId, notify]);

  useEffect(() => {
    if (tab === "digest") {
      loadDigest();
    } else {
      loadLeaderboards();
    }
  }, [tab, loadLeaderboards, loadDigest]);

  async function handleGenerateDigest() {
    setGenerating(true);
    try {
      const res = await api.generateWeeklyDigest({
        week_key: digestWeekKey.trim() || null,
        campus_id: digestCampusId ? Number(digestCampusId) : null,
      });
      setDigest(res);
      notify(`Weekly digest generated for ${res.week_key}`, "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <>
      <div className="card" style={{ background: "linear-gradient(135deg, #fef3c7 0%, #ffffff 75%)" }}>
        <div className="card-header" style={{ marginBottom: 0, flexWrap: "wrap" }}>
          <div>
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Trophy size={18} color="#d97706" /> Leaderboards &amp; Weekly Digest
            </h3>
            <p className="card-subtitle">
              Pod group streaks, top rescue helpers, consistent learners, and weekly digests
            </p>
          </div>

          <div className="tabs" style={{ flexWrap: "wrap" }}>
            {[
              { id: "pods", label: "Pod Streaks" },
              { id: "helpers", label: "Top Helpers & Learners" },
              { id: "digest", label: "Weekly Digest" },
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

      {tab === "pods" && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">
                Pod Streak Leaderboard {podBoard?.week_key ? `(${podBoard.week_key})` : ""}
              </h3>
              <p className="card-subtitle">
                Ranked by current group streak and weekly pledge completion rate
              </p>
            </div>
          </div>

          {loading && !podBoard ? (
            <div className="empty-state"><p>Loading pod leaderboard...</p></div>
          ) : !podBoard?.items?.length ? (
            <div className="empty-state"><p>No active pods found.</p></div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Pod</th>
                    <th>Campus</th>
                    <th>Members</th>
                    <th>Current Streak</th>
                    <th>Best Streak</th>
                    <th>Weekly Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {podBoard.items.map((p, idx) => (
                    <tr key={p.pod_id}>
                      <td><strong>#{idx + 1}</strong></td>
                      <td><strong>{p.name}</strong></td>
                      <td>{p.campus_name || `Campus #${p.campus_id}`}</td>
                      <td>{p.active_member_count}</td>
                      <td>
                        <span className="badge badge-warning">
                          <Flame size={12} /> {p.current_streak}w
                        </span>
                      </td>
                      <td>{p.best_streak}w</td>
                      <td>
                        <span className="badge badge-success">
                          {p.weekly_completion_rate}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "helpers" && (
        <>
          <div className="card">
            <div className="card-header" style={{ flexWrap: "wrap", marginBottom: 0 }}>
              <div>
                <h3 className="card-title">
                  Filters {helperBoard?.week_key ? `(${helperBoard.week_key})` : ""}
                </h3>
              </div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                <select
                  className="select"
                  style={{ width: "auto", minWidth: 160 }}
                  value={campusFilter}
                  onChange={(e) => setCampusFilter(e.target.value)}
                >
                  <option value="">All Campuses</option>
                  {campuses.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <select
                  className="select"
                  style={{ width: "auto", minWidth: 160 }}
                  value={subjectFilter}
                  onChange={(e) => setSubjectFilter(e.target.value)}
                >
                  <option value="">All Subjects</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          <div className="two-col">
            <div className="card">
              <div className="card-header">
                <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Award size={17} color="#059669" /> Top Rescue Helpers
                </h3>
              </div>
              {!helperBoard?.top_helpers?.length ? (
                <div className="empty-state"><p>No rescue assists recorded this week.</p></div>
              ) : (
                <div className="list-stack">
                  {helperBoard.top_helpers.map((h, i) => (
                    <div key={h.user_id} className="feed-item">
                      <div className="feed-top">
                        <strong>#{i + 1} {h.name}</strong>
                        <span className="badge badge-success">
                          {h.assist_points} assist(s) • {h.rescue_minutes} min
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Sparkles size={17} color="#4f46e5" /> Top Consistent Learners
                </h3>
              </div>
              {!helperBoard?.top_learners?.length ? (
                <div className="empty-state"><p>No study sessions found for this filter.</p></div>
              ) : (
                <div className="list-stack">
                  {helperBoard.top_learners.map((l, i) => (
                    <div key={l.user_id} className="feed-item">
                      <div className="feed-top">
                        <strong>#{i + 1} {l.name}</strong>
                        <span className="badge badge-primary">
                          {l.total_minutes} min • {l.sessions_count} sessions
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {tab === "digest" && (
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div>
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <FileText size={17} color="#4f46e5" /> Weekly Accountability Digest
              </h3>
              <p className="card-subtitle">
                Active pods, kept streaks, total study hours, top 3 subjects, and top rescue helpers
              </p>
            </div>

            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              <input
                className="input"
                style={{ width: 130 }}
                placeholder="Week e.g. 2026W49"
                value={digestWeekKey}
                onChange={(e) => setDigestWeekKey(e.target.value)}
              />
              <select
                className="select"
                style={{ width: "auto", minWidth: 160 }}
                value={digestCampusId}
                onChange={(e) => setDigestCampusId(e.target.value)}
              >
                <option value="">Org-wide (All Campuses)</option>
                {campuses.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
              {canGenerateDigest && (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={generating}
                  onClick={handleGenerateDigest}
                >
                  {generating ? "Generating..." : "Generate Digest"}
                </button>
              )}
            </div>
          </div>

          {!digest?.payload ? (
            <div className="empty-state">
              <p>No digest generated yet for this week/campus.</p>
            </div>
          ) : (
            <>
              <div className="stats-grid" style={{ marginBottom: 16 }}>
                <div className="stat-card">
                  <div className="stat-label"><span>Scope</span></div>
                  <div className="stat-value" style={{ fontSize: "1.1rem" }}>
                    {digest.payload.campus_name}
                  </div>
                  <div className="stat-foot">Week {digest.payload.week_key}</div>
                </div>
                <div className="stat-card">
                  <div className="stat-label"><span>Active Pods</span></div>
                  <div className="stat-value">{digest.payload.active_pods_count}</div>
                  <div className="stat-foot">
                    {digest.payload.pods_kept_streak_count} kept streak
                  </div>
                </div>
                <div className="stat-card">
                  <div className="stat-label"><span>Total Study Hours</span></div>
                  <div className="stat-value">{digest.payload.total_study_hours}h</div>
                  <div className="stat-foot">
                    Generated {new Date(digest.generated_at).toLocaleString()}
                  </div>
                </div>
              </div>

              <div className="two-col">
                <div className="feed-item">
                  <strong>Top 3 Subjects</strong>
                  {(digest.payload.top_subjects || []).length === 0 ? (
                    <p className="field-hint">No subject check-ins logged.</p>
                  ) : (
                    <div className="list-stack" style={{ marginTop: 8 }}>
                      {digest.payload.top_subjects.map((s) => (
                        <div key={s.subject_id} style={{ display: "flex", justifyContent: "space-between" }}>
                          <span>{s.subject_name}</span>
                          <span className="badge badge-primary">{s.total_hours}h</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="feed-item">
                  <strong>Top 3 Rescue Helpers</strong>
                  {(digest.payload.top_rescue_helpers || []).length === 0 ? (
                    <p className="field-hint">No rescue assists logged.</p>
                  ) : (
                    <div className="list-stack" style={{ marginTop: 8 }}>
                      {digest.payload.top_rescue_helpers.map((h) => (
                        <div key={h.user_id} style={{ display: "flex", justifyContent: "space-between" }}>
                          <span>{h.name}</span>
                          <span className="badge badge-success">{h.assist_points} point(s)</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </>
  );
}
