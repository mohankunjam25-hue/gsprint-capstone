import { useCallback, useEffect, useState } from "react";
import { Target, CheckCircle2, Lock, AlertCircle } from "lucide-react";
import { api } from "../api";

export default function PledgesPage({ user, pods, notify }) {
  const [selectedPodId, setSelectedPodId] = useState("");
  const [myPledge, setMyPledge] = useState(null);
  const [podPledges, setPodPledges] = useState([]);
  const [loading, setLoading] = useState(false);
  const [targetSessions, setTargetSessions] = useState(5);
  const [targetMinutes, setTargetMinutes] = useState(300);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const activePodId =
    selectedPodId && pods.some((p) => String(p.id) === selectedPodId)
      ? selectedPodId
      : pods.length > 0
      ? String(pods[0].id)
      : "";

  const loadPledges = useCallback(async (podId) => {
    if (!podId) {
      setMyPledge(null);
      setPodPledges([]);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [allPledges, mine] = await Promise.all([
        api.getPodPledges(Number(podId)),
        api.getMyPledge(Number(podId)).catch(() => null),
      ]);
      setPodPledges(Array.isArray(allPledges) ? allPledges : []);
      setMyPledge(mine);
      if (mine) {
        setTargetSessions(mine.target_sessions ?? 5);
        setTargetMinutes(mine.target_minutes ?? 300);
      }
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadPledges(activePodId);
  }, [activePodId, loadPledges]);

  async function handleSave(e) {
    e.preventDefault();
    if (!activePodId) return;
    setError("");
    setSaving(true);
    try {
      const payload = {
        target_sessions: Number(targetSessions),
        target_minutes: Number(targetMinutes),
      };
      if (myPledge) {
        await api.updateMyPledge(Number(activePodId), payload);
        notify("Weekly pledge updated!", "success");
      } else {
        await api.createPledge(Number(activePodId), payload);
        notify("Weekly pledge created!", "success");
      }
      await loadPledges(activePodId);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (pods.length === 0) {
    return (
      <div className="card">
        <div className="empty-state">
          <Target size={30} />
          <p>Join or create a study pod first to set and track weekly pledges.</p>
        </div>
      </div>
    );
  }

  const activePod = pods.find((p) => String(p.id) === activePodId);
  const memberNameMap = Object.fromEntries(
    (activePod?.members || []).map((m) => [m.user_id, m.name])
  );

  const minPct = myPledge
    ? Math.min(
        100,
        Math.round(
          ((myPledge.logged_minutes || 0) / Math.max(1, myPledge.effective_target_minutes)) * 100
        )
      )
    : 0;

  return (
    <div className="two-col">
      {/* Left: My Progress & Pod Pledge Board */}
      <div className="form-stack">
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div>
              <h3 className="card-title">My Weekly Pledge Progress</h3>
              <p className="card-subtitle">
                Targets are prorated automatically if you join mid-week (BR-3)
              </p>
            </div>
            <select
              className="select"
              style={{ width: "auto", minWidth: 180 }}
              value={activePodId}
              onChange={(e) => setSelectedPodId(e.target.value)}
            >
              {pods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          {loading ? (
            <div className="empty-state">
              <p>Loading pledge progress...</p>
            </div>
          ) : !myPledge ? (
            <div className="empty-state">
              <Target size={26} />
              <p>No pledge set for this pod yet this IST week. Set one on the right!</p>
            </div>
          ) : (
            <div className="feed-item">
              <div className="feed-top">
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                  <strong>Week {myPledge.week_key}</strong>
                  {myPledge.is_prorated && (
                    <span className="badge badge-warning">Prorated</span>
                  )}
                  {myPledge.is_locked && (
                    <span className="badge badge-muted">
                      <Lock size={12} /> Locked (raise only)
                    </span>
                  )}
                  <span
                    className={`badge ${
                      myPledge.met_pledge ? "badge-success" : "badge-primary"
                    }`}
                  >
                    {myPledge.met_pledge ? (
                      <>
                        <CheckCircle2 size={12} /> Met Pledge
                      </>
                    ) : (
                      "In Progress"
                    )}
                  </span>
                </div>
              </div>

              <div style={{ marginTop: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.88rem", marginBottom: 6 }}>
                  <span>
                    Sessions: <strong>{myPledge.logged_sessions}</strong> /{" "}
                    {myPledge.effective_target_sessions}
                  </span>
                  <span>
                    Minutes: <strong>{myPledge.logged_minutes}</strong> /{" "}
                    {myPledge.effective_target_minutes} min ({minPct}%)
                  </span>
                </div>
                <div
                  style={{
                    height: 10,
                    background: "var(--border)",
                    borderRadius: 999,
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${minPct}%`,
                      height: "100%",
                      background: myPledge.met_pledge ? "#059669" : "#4f46e5",
                    }}
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Podmate Weekly Pledges</h3>
              <p className="card-subtitle">
                80% of active podmates must meet their pledge to extend the pod streak
              </p>
            </div>
          </div>

          {podPledges.length === 0 ? (
            <div className="empty-state">
              <p>No weekly pledges recorded in this pod yet.</p>
            </div>
          ) : (
            <div className="list-stack">
              {podPledges.map((pl) => {
                const name =
                  memberNameMap[pl.user_id] ||
                  (pl.user_id === user.id ? user.name : `Member #${pl.user_id}`);
                return (
                  <div key={pl.id} className="feed-item">
                    <div className="feed-top">
                      <div>
                        <strong>{name}</strong>
                        <div className="field-hint">
                          {pl.logged_sessions}/{pl.effective_target_sessions} sessions •{" "}
                          {pl.logged_minutes}/{pl.effective_target_minutes} min
                        </div>
                      </div>
                      <span
                        className={`badge ${
                          pl.met_pledge ? "badge-success" : "badge-muted"
                        }`}
                      >
                        {pl.met_pledge ? "Completed" : "In Progress"}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Right: Set or Update Weekly Pledge */}
      <div className="card" style={{ alignSelf: "start" }}>
        <div className="card-header">
          <div>
            <h3 className="card-title">
              {myPledge ? "Update Weekly Pledge" : "Set Weekly Pledge"}
            </h3>
            <p className="card-subtitle">
              3–7 sessions • 120–1200 minutes per IST week (cannot lower after logging)
            </p>
          </div>
        </div>

        {error && (
          <div className="alert alert-error" style={{ marginBottom: 14 }}>
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{error}</span>
          </div>
        )}

        <form className="form-stack" onSubmit={handleSave}>
          <div className="field">
            <label htmlFor="pl-sessions">Target Sessions (3–7)</label>
            <input
              id="pl-sessions"
              className="input"
              type="number"
              min={3}
              max={7}
              value={targetSessions}
              onChange={(e) => setTargetSessions(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="pl-minutes">Target Minutes (120–1200)</label>
            <input
              id="pl-minutes"
              className="input"
              type="number"
              min={120}
              max={1200}
              step={15}
              value={targetMinutes}
              onChange={(e) => setTargetMinutes(e.target.value)}
              required
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving
              ? "Saving..."
              : myPledge
              ? "Update Pledge"
              : "Commit Weekly Pledge"}
          </button>
        </form>
      </div>
    </div>
  );
}
