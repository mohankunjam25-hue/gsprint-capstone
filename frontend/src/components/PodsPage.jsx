import { useState } from "react";
import { Users, Copy, Check, LogOut, Plus, UserPlus, AlertCircle, Video } from "lucide-react";
import { api } from "../api";

export default function PodsPage({ pods, campuses, onRefresh, onNavigate, notify }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [campusId, setCampusId] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [creating, setCreating] = useState(false);
  const [joining, setJoining] = useState(false);
  const [leavingId, setLeavingId] = useState(null);
  const [transferTargets, setTransferTargets] = useState({});
  const [transferringId, setTransferringId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [createError, setCreateError] = useState("");
  const [joinError, setJoinError] = useState("");

  const effectiveCampusId =
    campusId || (campuses.length > 0 ? String(campuses[0].id) : "");

  async function handleCreatePod(e) {
    e.preventDefault();
    setCreateError("");
    if (!effectiveCampusId) {
      setCreateError("A campus is required to create a pod.");
      return;
    }

    setCreating(true);
    try {
      await api.createPod({
        name: name.trim(),
        description: description.trim() || null,
        campus_id: Number(effectiveCampusId),
      });
      setName("");
      setDescription("");
      notify("Study pod created!", "success");
      await onRefresh();
    } catch (err) {
      setCreateError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleJoinPod(e) {
    e.preventDefault();
    setJoinError("");
    setJoining(true);
    try {
      await api.joinPod(inviteCode.trim().toUpperCase());
      setInviteCode("");
      notify("Joined study pod!", "success");
      await onRefresh();
    } catch (err) {
      setJoinError(err.message);
    } finally {
      setJoining(false);
    }
  }

  async function handleLeavePod(podId) {
    setLeavingId(podId);
    try {
      await api.leavePod(podId);
      notify("You left the pod", "success");
      await onRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLeavingId(null);
    }
  }

  async function handleTransferOwnership(pod) {
    const otherMembers = (pod.members || []).filter((m) => m.role !== "owner");
    const chosenId = Number(transferTargets[pod.id] || otherMembers[0]?.user_id);
    if (!chosenId) return;
    setTransferringId(pod.id);
    try {
      await api.transferPodOwnership(pod.id, chosenId);
      notify("Pod ownership transferred!", "success");
      await onRefresh();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setTransferringId(null);
    }
  }

  async function copyCode(pod) {
    try {
      await navigator.clipboard.writeText(pod.invite_code);
      setCopiedId(pod.id);
      notify(`Copied invite code ${pod.invite_code}`, "success");
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      notify(`Invite code: ${pod.invite_code}`);
    }
  }

  return (
    <>
      <div className="two-col">
        {/* Left: Active Pods */}
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">My Active Pods ({pods.length}/2)</h3>
              <p className="card-subtitle">
                Each user can belong to up to 2 active pods (max 6 members per pod)
              </p>
            </div>
          </div>

          {pods.length === 0 ? (
            <div className="empty-state">
              <Users size={28} />
              <p>No active pods yet. Create a pod or join using an 8-char invite code.</p>
            </div>
          ) : (
            <div className="list-stack">
              {pods.map((pod) => (
                <div key={pod.id} className="feed-item">
                  <div className="feed-top">
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <strong style={{ fontSize: "1.02rem" }}>{pod.name}</strong>
                        <span className="badge badge-primary">
                          {pod.member_count}/6 members
                        </span>
                        <span className="badge badge-success">{pod.my_role}</span>
                        <span className="badge badge-warning">
                          🔥 {pod.current_streak ?? 0}w streak (best {pod.best_streak ?? 0}w)
                        </span>
                      </div>
                      <div className="field-hint" style={{ marginTop: 3 }}>
                        Campus: {pod.campus_name || `Campus #${pod.campus_id}`}
                      </div>
                    </div>

                    <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                      {onNavigate && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onNavigate("meetings")}
                        >
                          <Video size={14} /> Meet Room
                        </button>
                      )}

                      {pod.my_role !== "owner" ? (
                        <button
                          type="button"
                          className="btn btn-danger-soft btn-sm"
                          disabled={leavingId === pod.id}
                          onClick={() => handleLeavePod(pod.id)}
                        >
                          <LogOut size={14} /> Leave
                        </button>
                      ) : (
                        <span
                          className="badge badge-muted"
                          title="Pod owner cannot leave before transferring ownership"
                        >
                          Owner
                        </span>
                      )}
                    </div>
                  </div>

                  {pod.description && (
                    <p className="feed-note" style={{ color: "var(--text-muted)" }}>
                      {pod.description}
                    </p>
                  )}

                  <div className="feed-bottom">
                    <div className="invite-box">
                      <span>{pod.invite_code}</span>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        style={{ padding: "3px 7px" }}
                        onClick={() => copyCode(pod)}
                      >
                        {copiedId === pod.id ? <Check size={13} /> : <Copy size={13} />}
                      </button>
                    </div>

                    <div className="member-pills">
                      {(pod.members || []).map((m) => (
                        <span key={m.user_id} className="badge badge-muted">
                          {m.name} {m.role === "owner" ? "★" : ""}
                        </span>
                      ))}
                    </div>
                  </div>

                  {pod.my_role === "owner" &&
                    (pod.members || []).some((m) => m.role !== "owner") && (
                      <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 10, flexWrap: "wrap" }}>
                        <select
                          className="select"
                          style={{ width: "auto", padding: "4px 8px", fontSize: "0.82rem" }}
                          value={
                            transferTargets[pod.id] ||
                            (pod.members.find((m) => m.role !== "owner")?.user_id ?? "")
                          }
                          onChange={(e) =>
                            setTransferTargets((prev) => ({
                              ...prev,
                              [pod.id]: e.target.value,
                            }))
                          }
                        >
                          {pod.members
                            .filter((m) => m.role !== "owner")
                            .map((m) => (
                              <option key={m.user_id} value={m.user_id}>
                                {m.name}
                              </option>
                            ))}
                        </select>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          disabled={transferringId === pod.id}
                          onClick={() => handleTransferOwnership(pod)}
                        >
                          {transferringId === pod.id ? "Transferring..." : "Transfer Ownership"}
                        </button>
                      </div>
                    )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right: Create + Join Forms */}
        <div className="form-stack">
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Join Pod by Invite Code</h3>
                <p className="card-subtitle">Enter an 8-character code shared by a podmate</p>
              </div>
            </div>

            {joinError && (
              <div className="alert alert-error" style={{ marginBottom: 12 }}>
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>{joinError}</span>
              </div>
            )}

            <form className="form-stack" onSubmit={handleJoinPod}>
              <div className="field">
                <label htmlFor="join-code">Invite Code</label>
                <input
                  id="join-code"
                  className="input"
                  type="text"
                  placeholder="e.g. A1B2C3D4"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
                  minLength={8}
                  maxLength={8}
                  style={{ textTransform: "uppercase", letterSpacing: "0.08em" }}
                  required
                />
              </div>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={joining || pods.length >= 2}
              >
                <UserPlus size={16} />
                {joining ? "Joining..." : "Join Pod"}
              </button>
            </form>
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Create a New Study Pod</h3>
                <p className="card-subtitle">Start a pod for your campus study group</p>
              </div>
            </div>

            {campuses.length === 0 && (
              <div className="alert alert-warning" style={{ marginBottom: 12 }}>
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>
                  No campuses found yet. An admin must create a campus under
                  Campuses &amp; Subjects before creating a pod.
                </span>
              </div>
            )}

            {createError && (
              <div className="alert alert-error" style={{ marginBottom: 12 }}>
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>{createError}</span>
              </div>
            )}

            <form className="form-stack" onSubmit={handleCreatePod}>
              <div className="field">
                <label htmlFor="pod-name">Pod Name</label>
                <input
                  id="pod-name"
                  className="input"
                  type="text"
                  placeholder="e.g. FastAPI Sprint Pod"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  minLength={3}
                  maxLength={100}
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="pod-campus">Campus</label>
                <select
                  id="pod-campus"
                  className="select"
                  value={effectiveCampusId}
                  onChange={(e) => setCampusId(e.target.value)}
                  disabled={campuses.length === 0}
                  required
                >
                  {campuses.length === 0 ? (
                    <option value="">No campuses available</option>
                  ) : (
                    campuses.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} {c.location ? `(${c.location})` : ""}
                      </option>
                    ))
                  )}
                </select>
              </div>

              <div className="field">
                <label htmlFor="pod-desc">Description (optional)</label>
                <textarea
                  id="pod-desc"
                  className="textarea"
                  placeholder="What is this study pod focusing on?"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={creating || campuses.length === 0 || pods.length >= 2}
              >
                <Plus size={16} />
                {creating ? "Creating..." : "Create Pod"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </>
  );
}
