import { useEffect, useState } from "react";
import { LifeBuoy, CheckCircle2, AlertCircle, Info } from "lucide-react";
import { api } from "../api";

export default function RescuesPage({
  user,
  pods,
  subjects,
  onRescuesChanged,
  notify,
}) {
  const [selectedPodId, setSelectedPodId] = useState("");
  const [rescues, setRescues] = useState([]);
  const [loading, setLoading] = useState(false);
  const [subjectId, setSubjectId] = useState("");
  const [topicNote, setTopicNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [completingId, setCompletingId] = useState(null);
  const [completeDuration, setCompleteDuration] = useState(60);
  const [error, setError] = useState("");

  const activePodId =
    selectedPodId && pods.some((p) => String(p.id) === selectedPodId)
      ? selectedPodId
      : pods.length > 0
      ? String(pods[0].id)
      : "";

  const effectiveSubjectId =
    subjectId || (subjects.length > 0 ? String(subjects[0].id) : "");

  async function loadRescues(podId) {
    if (!podId) {
      setRescues([]);
      return;
    }
    setLoading(true);
    try {
      const data = await api.getPodRescues(Number(podId));
      setRescues(data);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadRescues(activePodId);
  }, [activePodId]);

  async function handleCreateRescue(e) {
    e.preventDefault();
    setError("");
    if (!activePodId || !effectiveSubjectId) return;

    setSubmitting(true);
    try {
      await api.createRescue(Number(activePodId), {
        subject_id: Number(effectiveSubjectId),
        topic_note: topicNote.trim(),
      });
      setTopicNote("");
      notify("Rescue request submitted!", "success");
      await loadRescues(activePodId);
      await onRescuesChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleComplete(rescueId) {
    setCompletingId(rescueId);
    try {
      await api.completeRescue(rescueId, Number(completeDuration));
      notify(`Rescue completed (${completeDuration} min credited)!`, "success");
      await loadRescues(activePodId);
      await onRescuesChanged();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setCompletingId(null);
    }
  }

  if (pods.length === 0) {
    return (
      <div className="card">
        <div className="empty-state">
          <LifeBuoy size={30} />
          <p>Join or create a study pod first to request or complete peer rescues.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="two-col">
      {/* Left: Rescue Board */}
      <div className="card">
        <div className="card-header" style={{ flexWrap: "wrap" }}>
          <div>
            <h3 className="card-title">Pod Rescue Board</h3>
            <p className="card-subtitle">
              Step in to help podmates unblock tricky topics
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
            <p>Loading rescues...</p>
          </div>
        ) : rescues.length === 0 ? (
          <div className="empty-state">
            <LifeBuoy size={28} />
            <p>No rescue requests in this pod yet.</p>
          </div>
        ) : (
          <div className="list-stack">
            {rescues.map((r) => {
              const isOwn = r.requester_id === user.id;
              return (
                <div key={r.id} className="feed-item">
                  <div className="feed-top">
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <strong>{r.requester_name}</strong>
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
                        <span className="badge badge-muted">{r.week_key}</span>
                      </div>
                      <div className="field-hint" style={{ marginTop: 3 }}>
                        Requested {new Date(r.created_at).toLocaleString()}
                      </div>
                    </div>

                    {r.status === "open" && (
                      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                        {!isOwn && (
                          <select
                            className="select"
                            style={{ width: "auto", padding: "5px 8px", fontSize: "0.82rem" }}
                            value={completeDuration}
                            onChange={(e) => setCompleteDuration(Number(e.target.value))}
                            title="Joint rescue duration (30–180 min)"
                          >
                            {[30, 45, 60, 90, 120, 180].map((mins) => (
                              <option key={mins} value={mins}>
                                {mins}m
                              </option>
                            ))}
                          </select>
                        )}
                        <button
                          type="button"
                          className="btn btn-success-soft btn-sm"
                          disabled={isOwn || completingId === r.id}
                          title={
                            isOwn
                              ? "You cannot complete your own rescue"
                              : "Mark this rescue as completed"
                          }
                          onClick={() => handleComplete(r.id)}
                        >
                          <CheckCircle2 size={14} />
                          {completingId === r.id ? "Completing..." : "Help & Complete"}
                        </button>
                      </div>
                    )}
                  </div>

                  <p className="feed-note">{r.topic_note}</p>

                  {r.status === "completed" && (
                    <div className="field-hint">
                      Helped by <strong>{r.helper_name || `User #${r.helper_id}`}</strong>
                      {r.completed_at
                        ? ` on ${new Date(r.completed_at).toLocaleString()}`
                        : ""}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Right: Request Rescue Form */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">Request a Peer Rescue</h3>
            <p className="card-subtitle">Get unstuck with help from your podmates</p>
          </div>
        </div>

        <div className="alert alert-info" style={{ marginBottom: 14 }}>
          <Info size={17} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>
            Rescue requests open after <strong>Wednesday 12:00 PM IST</strong>,
            with at most 1 active request per pod each week.
          </span>
        </div>

        {subjects.length === 0 && (
          <div className="alert alert-warning" style={{ marginBottom: 14 }}>
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>
              No subjects exist yet. An admin needs to add subjects before rescue
              requests can be created.
            </span>
          </div>
        )}

        {error && (
          <div className="alert alert-error" style={{ marginBottom: 14 }}>
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{error}</span>
          </div>
        )}

        <form className="form-stack" onSubmit={handleCreateRescue}>
          <div className="field">
            <label htmlFor="rescue-pod">Study Pod</label>
            <select
              id="rescue-pod"
              className="select"
              value={activePodId}
              onChange={(e) => setSelectedPodId(e.target.value)}
              required
            >
              {pods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label htmlFor="rescue-subject">Subject</label>
            <select
              id="rescue-subject"
              className="select"
              value={effectiveSubjectId}
              onChange={(e) => setSubjectId(e.target.value)}
              disabled={subjects.length === 0}
              required
            >
              {subjects.length === 0 ? (
                <option value="">No subjects available</option>
              ) : (
                subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="field">
            <div className="field-label-row">
              <label htmlFor="rescue-note">What do you need help with?</label>
              <span className="field-hint">{topicNote.trim().length}/500 (min 10)</span>
            </div>
            <textarea
              id="rescue-note"
              className="textarea"
              placeholder="Describe the concept or bug you're stuck on..."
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
            disabled={submitting || subjects.length === 0}
          >
            <LifeBuoy size={16} />
            {submitting ? "Submitting..." : "Submit Rescue Request"}
          </button>
        </form>
      </div>
    </div>
  );
}
