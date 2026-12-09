import { useMemo, useState } from "react";
import { Clock, Trash2, AlertCircle } from "lucide-react";
import { api } from "../api";

const REACTIONS = [
  { key: "clap", emoji: "👏", label: "Clap" },
  { key: "fire", emoji: "🔥", label: "Fire" },
  { key: "muscle", emoji: "💪", label: "Muscle" },
  { key: "star", emoji: "⭐", label: "Star" },
];

function toLocalInputValue(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export default function CheckinsPage({
  user,
  checkins,
  pods = [],
  subjects = [],
  scope,
  onScopeChange,
  onRefresh,
  notify,
}) {
  const [startedAt, setStartedAt] = useState(() =>
    toLocalInputValue(new Date(Date.now() - 60 * 60 * 1000))
  );
  const [endedAt, setEndedAt] = useState(() => toLocalInputValue(new Date()));
  const [podId, setPodId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [topicNote, setTopicNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");

  const activeSubjects = subjects.filter((s) => s.is_active !== false);

  const durationMinutes = useMemo(() => {
    if (!startedAt || !endedAt) return 0;
    const diff = new Date(endedAt).getTime() - new Date(startedAt).getTime();
    return Math.floor(diff / 60000);
  }, [startedAt, endedAt]);

  function applyPreset(mins) {
    const end = new Date();
    const start = new Date(end.getTime() - mins * 60 * 1000);
    setStartedAt(toLocalInputValue(start));
    setEndedAt(toLocalInputValue(end));
  }

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      await api.createCheckin({
        started_at: new Date(startedAt).toISOString(),
        ended_at: new Date(endedAt).toISOString(),
        topic_note: topicNote.trim(),
        pod_id: podId ? Number(podId) : null,
        subject_id: subjectId ? Number(subjectId) : null,
      });
      setTopicNote("");
      notify("Study check-in logged!", "success");
      await onRefresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVoid(checkinId) {
    setBusyId(checkinId);
    try {
      await api.voidCheckin(checkinId);
      notify("Check-in voided", "success");
      await onRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusyId(null);
    }
  }

  async function handleReact(checkinId, reaction) {
    setBusyId(checkinId);
    try {
      await api.toggleReaction(checkinId, reaction);
      await onRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusyId(null);
    }
  }

  function canVoid(checkin) {
    if (checkin.user_id !== user.id || checkin.voided_at) return false;
    const createdMs = new Date(checkin.created_at).getTime();
    return Date.now() - createdMs <= 30 * 60 * 1000;
  }

  return (
    <div className="two-col">
      {/* Left: Feed */}
      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div>
            <h3 className="card-title">Study Check-in Feed</h3>
            <p className="card-subtitle">
              View study sessions and cheer on your podmates
            </p>
          </div>

          <div className="tabs">
            {[
              { id: "all", label: "All" },
              { id: "mine", label: "Mine" },
              { id: "podmates", label: "Podmates" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                className={`tab-btn ${scope === tab.id ? "active" : ""}`}
                onClick={() => onScopeChange(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {checkins.length === 0 ? (
          <div className="empty-state">
            <Clock size={28} />
            <p>
              {scope === "podmates"
                ? "No check-ins from podmates yet."
                : "No study check-ins found. Log a session on the right!"}
            </p>
          </div>
        ) : (
          <div className="list-stack">
            {checkins.map((c) => (
              <div
                key={c.id}
                className={`feed-item ${c.voided_at ? "voided" : ""}`}
              >
                <div className="feed-top">
                  <div className="feed-author">
                    <div className="avatar">
                      {(c.user_name || "U").slice(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <strong>{c.user_name}</strong>
                        <span className="badge badge-primary">
                          {c.duration_minutes} min
                        </span>
                        {c.voided_at && (
                          <span className="badge badge-danger">Voided</span>
                        )}
                      </div>
                      <div className="field-hint">
                        {new Date(c.started_at).toLocaleString()} –{" "}
                        {new Date(c.ended_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </div>
                    </div>
                  </div>

                  {canVoid(c) && (
                    <button
                      type="button"
                      className="btn btn-danger-soft btn-sm"
                      disabled={busyId === c.id}
                      onClick={() => handleVoid(c.id)}
                      title="Can be voided within 30 minutes of creation"
                    >
                      <Trash2 size={14} /> Void
                    </button>
                  )}
                </div>

                <p className="feed-note">{c.topic_note}</p>

                <div className="feed-bottom">
                  <div className="reaction-bar">
                    {REACTIONS.map((r) => {
                      const count = c.reactions?.[r.key] ?? 0;
                      const isActive = c.my_reaction === r.key;
                      return (
                        <button
                          key={r.key}
                          type="button"
                          className={`reaction-btn ${isActive ? "active" : ""}`}
                          disabled={Boolean(c.voided_at) || busyId === c.id}
                          onClick={() => handleReact(c.id, r.key)}
                          title={r.label}
                        >
                          <span>{r.emoji}</span>
                          <span>{count}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Right: Log Check-in Form */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Log Study Session</h3>
            <p className="card-subtitle">
              15–240 minutes • Max 24h backdate • 600 min daily cap
            </p>
          </div>
          <span
            className={`badge ${
              durationMinutes >= 15 && durationMinutes <= 240
                ? "badge-success"
                : "badge-warning"
            }`}
          >
            {durationMinutes > 0 ? `${durationMinutes} min` : "Invalid"}
          </span>
        </div>

        <div className="field" style={{ marginBottom: 14 }}>
          <span className="field-hint">Quick duration presets (ending now):</span>
          <div className="preset-row">
            {[25, 45, 60, 90, 120].map((m) => (
              <button
                key={m}
                type="button"
                className="preset-pill"
                onClick={() => applyPreset(m)}
              >
                {m}m
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="alert alert-error" style={{ marginBottom: 14 }}>
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{error}</span>
          </div>
        )}

        <form className="form-stack" onSubmit={handleCreate}>
          {activeSubjects.length > 0 && (
            <div className="field">
              <label htmlFor="ci-subject">Subject (optional)</label>
              <select
                id="ci-subject"
                className="select"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
              >
                <option value="">General study</option>
                {activeSubjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {pods.length > 0 && (
            <div className="field">
              <label htmlFor="ci-pod">Study Pod (optional)</label>
              <select
                id="ci-pod"
                className="select"
                value={podId}
                onChange={(e) => setPodId(e.target.value)}
              >
                <option value="">All active pods</option>
                {pods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="field">
            <label htmlFor="ci-start">Started At</label>
            <input
              id="ci-start"
              className="input"
              type="datetime-local"
              value={startedAt}
              onChange={(e) => setStartedAt(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="ci-end">Ended At</label>
            <input
              id="ci-end"
              className="input"
              type="datetime-local"
              value={endedAt}
              onChange={(e) => setEndedAt(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <div className="field-label-row">
              <label htmlFor="ci-note">What did you study?</label>
              <span className="field-hint">{topicNote.trim().length}/500 (min 10)</span>
            </div>
            <textarea
              id="ci-note"
              className="textarea"
              placeholder="e.g. Practiced FastAPI SQLAlchemy queries and wrote unit tests..."
              value={topicNote}
              onChange={(e) => setTopicNote(e.target.value)}
              minLength={10}
              maxLength={500}
              required
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            disabled={submitting}
          >
            {submitting ? "Logging..." : "Submit Check-in"}
          </button>
        </form>
      </div>
    </div>
  );
}
