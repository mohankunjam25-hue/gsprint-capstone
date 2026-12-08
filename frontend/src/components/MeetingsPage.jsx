import { useCallback, useEffect, useRef, useState } from "react";
import {
  Video,
  ExternalLink,
  Copy,
  Check,
  Square,
  Plus,
  AlertCircle,
  Mail,
  Send,
  MessageSquare,
  Search,
  UserPlus,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import { api } from "../api";

export default function MeetingsPage({ user, pods, notify, onInvitesChanged }) {
  const [viewTab, setViewTab] = useState("rooms"); // rooms | invite | chat | invites
  const [chatMode, setChatMode] = useState("general"); // general | room | pod
  const [selectedPodId, setSelectedPodId] = useState("");
  const [meetings, setMeetings] = useState([]);
  const [incomingInvites, setIncomingInvites] = useState([]);
  const [activeMeeting, setActiveMeeting] = useState(null);

  const [loading, setLoading] = useState(false);
  const [title, setTitle] = useState("");
  const [meetLink, setMeetLink] = useState("");
  const [creating, setCreating] = useState(false);
  const [endingId, setEndingId] = useState(null);
  const [copiedId, setCopiedId] = useState(null);
  const [error, setError] = useState("");

  // Unified email search + invite state
  const [recipientEmail, setRecipientEmail] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searchingUsers, setSearchingUsers] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const [purpose, setPurpose] = useState("");
  const [sendingInvite, setSendingInvite] = useState(false);
  const [inviteError, setInviteError] = useState("");
  const [roomInvites, setRoomInvites] = useState([]);
  const [lastGmailLink, setLastGmailLink] = useState("");
  const [lastInvitedEmail, setLastInvitedEmail] = useState("");

  // Quick inline room creation inside Invite tab when no active room exists
  const [inlineTitle, setInlineTitle] = useState("");
  const [inlineMeetLink, setInlineMeetLink] = useState("");

  // Chat state (general study lounge + meeting room + pod group chat)
  const [generalMessages, setGeneralMessages] = useState([]);
  const [roomMessages, setRoomMessages] = useState([]);
  const [podMessages, setPodMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [sendingMsg, setSendingMsg] = useState(false);
  const chatEndRef = useRef(null);

  const activePod =
    selectedPodId === "direct"
      ? null
      : pods.find((p) => String(p.id) === selectedPodId) || pods[0] || null;
  const activePodId = activePod ? String(activePod.id) : "";

  const loadIncomingInvites = useCallback(async () => {
    try {
      const data = await api.getIncomingInvites();
      setIncomingInvites(data);
      if (onInvitesChanged) onInvitesChanged(data);
    } catch {
      // silent background check
    }
  }, [onInvitesChanged]);

  const loadMeetings = useCallback(async () => {
    setLoading(true);
    try {
      const data = activePodId
        ? await api.getPodMeetings(Number(activePodId))
        : await api.getMyMeetings();
      setMeetings(data);
      setActiveMeeting((prev) => {
        if (prev && data.some((m) => m.id === prev.id)) {
          return data.find((m) => m.id === prev.id);
        }
        return data.find((m) => m.is_active) || data[0] || null;
      });
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  }, [activePodId, notify]);

  const loadRoomDetails = useCallback(async (meetingId) => {
    if (!meetingId) {
      setRoomInvites([]);
      setRoomMessages([]);
      return;
    }
    try {
      const [invs, msgs] = await Promise.all([
        api.getMeetingInvites(meetingId),
        api.getMeetingMessages(meetingId),
      ]);
      setRoomInvites(invs);
      setRoomMessages(msgs);
    } catch {
      // ignore if inaccessible
    }
  }, []);

  const loadChatFeeds = useCallback(async () => {
    try {
      const gen = await api.getGeneralMessages();
      setGeneralMessages(gen);
    } catch {
      // ignore
    }
    if (activePodId) {
      try {
        const pm = await api.getPodMessages(Number(activePodId));
        setPodMessages(pm);
      } catch {
        // ignore
      }
    } else {
      setPodMessages([]);
    }
  }, [activePodId]);

  useEffect(() => {
    loadIncomingInvites();
  }, [loadIncomingInvites]);

  useEffect(() => {
    loadMeetings();
    loadChatFeeds();
  }, [loadMeetings, loadChatFeeds]);

  useEffect(() => {
    if (activeMeeting?.id) {
      loadRoomDetails(activeMeeting.id);
    } else {
      setRoomInvites([]);
      setRoomMessages([]);
    }
  }, [activeMeeting?.id, loadRoomDetails]);

  useEffect(() => {
    const interval = setInterval(() => {
      api.getGeneralMessages().then(setGeneralMessages).catch(() => {});
      if (activeMeeting?.id) {
        api
          .getMeetingMessages(activeMeeting.id)
          .then(setRoomMessages)
          .catch(() => {});
      }
      if (activePodId) {
        api
          .getPodMessages(Number(activePodId))
          .then(setPodMessages)
          .catch(() => {});
      }
    }, 3500);
    return () => clearInterval(interval);
  }, [activeMeeting?.id, activePodId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [
    generalMessages.length,
    roomMessages.length,
    podMessages.length,
    chatMode,
    viewTab,
  ]);

  useEffect(() => {
    if (!showDropdown) {
      setSearchResults([]);
      return;
    }
    const q = recipientEmail.trim();
    const timer = setTimeout(async () => {
      setSearchingUsers(true);
      try {
        const results = await api.searchUsersByEmail(q);
        setSearchResults(results);
      } catch {
        setSearchResults([]);
      } finally {
        setSearchingUsers(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [recipientEmail, showDropdown]);

  async function handleShareMeeting(e) {
    e.preventDefault();
    setError("");
    setCreating(true);
    try {
      const payload = {
        title: title.trim(),
        meet_link: meetLink.trim(),
        pod_id: activePodId ? Number(activePodId) : null,
      };
      const created = activePodId
        ? await api.createPodMeeting(Number(activePodId), payload)
        : await api.createMeeting(payload);

      setTitle("");
      setMeetLink("");
      notify("Google Meet room created!", "success");
      await loadMeetings();
      setActiveMeeting(created);
    } catch (err) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleEndMeeting(meetingId) {
    setEndingId(meetingId);
    try {
      await api.endMeeting(meetingId);
      notify("Study meeting marked as ended", "success");
      await loadMeetings();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setEndingId(null);
    }
  }

  async function handleInviteAndGmail(openGmail) {
    setInviteError("");
    const cleanEmail = recipientEmail.trim();
    const cleanPurpose = purpose.trim();

    if (!cleanEmail || !cleanEmail.includes("@") || !cleanEmail.includes(".")) {
      setInviteError(
        "Please enter a valid email address (e.g. friend@gmail.com) or pick a user from the list."
      );
      return;
    }
    if (cleanPurpose.length < 3) {
      setInviteError("Please write a purpose of at least 3 characters.");
      return;
    }

    let gmailPopup = null;
    if (openGmail) {
      gmailPopup = window.open("about:blank", "_blank");
    }

    setSendingInvite(true);
    setLastGmailLink("");

    try {
      let targetMeeting = activeMeeting;

      // Create a Google Meet room inline if none is active yet
      if (!targetMeeting || !targetMeeting.is_active) {
        if (inlineTitle.trim().length < 3 || !inlineMeetLink.trim()) {
          throw new Error(
            "Enter a Session Title and Google Meet link above to send this invite."
          );
        }
        const payload = {
          title: inlineTitle.trim(),
          meet_link: inlineMeetLink.trim(),
          pod_id: activePodId ? Number(activePodId) : null,
        };
        targetMeeting = activePodId
          ? await api.createPodMeeting(Number(activePodId), payload)
          : await api.createMeeting(payload);
        setInlineTitle("");
        setInlineMeetLink("");
        await loadMeetings();
        setActiveMeeting(targetMeeting);
      }

      const res = await api.sendGmailInvite(targetMeeting.id, {
        invitee_email: cleanEmail,
        purpose: cleanPurpose,
      });

      setLastGmailLink(res.gmail_compose_url);
      setLastInvitedEmail(res.invitee_email);

      if (gmailPopup) {
        gmailPopup.location.href = res.gmail_compose_url;
      }

      if (res.email_sent) {
        notify(`Email & invite sent to ${res.invitee_email}!`, "success");
      } else if (res.registered_in_app) {
        notify(
          `Invite saved for ${res.invitee_email}${
            openGmail ? " and Gmail opened!" : "!"
          }`,
          "success"
        );
      } else {
        notify(`Gmail invite ready for ${res.invitee_email}!`, "success");
      }

      setRecipientEmail("");
      setSearchResults([]);
      setShowDropdown(false);
      setPurpose("");
      await loadRoomDetails(targetMeeting.id);
    } catch (err) {
      if (gmailPopup) {
        gmailPopup.close();
      }
      setInviteError(err.message);
      notify(err.message, "error");
    } finally {
      setSendingInvite(false);
    }
  }

  async function handleRespondInvite(inv, status) {
    try {
      await api.respondToInvite(inv.id, status);
      notify(
        status === "accepted" ? "Invitation accepted!" : "Invitation declined",
        "success"
      );
      await loadIncomingInvites();
      if (status === "accepted") {
        setActiveMeeting({
          id: inv.meeting_id,
          pod_id: inv.pod_id,
          title: inv.meeting_title,
          meet_link: inv.meet_link,
          is_active: inv.meeting_is_active,
          creator_name: inv.sender_name,
          created_at: inv.created_at,
          isInvitedRoom: true,
        });
        setChatMode("room");
        setViewTab("chat");
      }
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function handleSendMessage(e) {
    e.preventDefault();
    const text = chatInput.trim();
    if (!text) return;

    setSendingMsg(true);
    try {
      if (effectiveChatMode === "room" && activeMeeting?.id) {
        const msg = await api.sendMeetingMessage(activeMeeting.id, text);
        setRoomMessages((prev) => [...prev, msg]);
      } else if (effectiveChatMode === "pod" && activePodId) {
        const msg = await api.sendPodMessage(Number(activePodId), text);
        setPodMessages((prev) => [...prev, msg]);
      } else {
        const msg = await api.sendGeneralMessage(text);
        setGeneralMessages((prev) => [...prev, msg]);
      }
      setChatInput("");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSendingMsg(false);
    }
  }

  async function copyLink(m) {
    try {
      await navigator.clipboard.writeText(m.meet_link);
      setCopiedId(m.id);
      notify("Google Meet link copied!", "success");
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      notify(m.meet_link);
    }
  }

  const pendingCount = incomingInvites.filter(
    (i) => i.status === "pending"
  ).length;
  const activeMeetingsList = meetings.filter((m) => m.is_active);
  const canHostActiveRoom = Boolean(
    activeMeeting &&
      activeMeeting.is_active &&
      (activeMeeting.created_by === user.id ||
        (activeMeeting.pod_id &&
          pods.some((p) => p.id === activeMeeting.pod_id)))
  );

  const effectiveChatMode =
    chatMode === "room" && activeMeeting?.id
      ? "room"
      : chatMode === "pod" && activePodId
      ? "pod"
      : "general";

  const displayedMessages =
    effectiveChatMode === "room"
      ? roomMessages
      : effectiveChatMode === "pod"
      ? podMessages
      : generalMessages;

  return (
    <>
      {/* Top Switcher */}
      <div className="card" style={{ padding: "14px 20px" }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 12,
          }}
        >
          <div className="tabs" style={{ flexWrap: "wrap" }}>
            <button
              type="button"
              className={`tab-btn ${viewTab === "rooms" ? "active" : ""}`}
              onClick={() => setViewTab("rooms")}
            >
              Meet Rooms
            </button>
            <button
              type="button"
              className={`tab-btn ${viewTab === "invite" ? "active" : ""}`}
              onClick={() => setViewTab("invite")}
            >
              Invite &amp; Gmail
            </button>
            <button
              type="button"
              className={`tab-btn ${viewTab === "chat" ? "active" : ""}`}
              onClick={() => setViewTab("chat")}
            >
              Live Chat
            </button>
            <button
              type="button"
              className={`tab-btn ${viewTab === "invites" ? "active" : ""}`}
              onClick={() => {
                setViewTab("invites");
                loadIncomingInvites();
              }}
            >
              My Invitations {pendingCount > 0 ? `(${pendingCount} new)` : ""}
            </button>
          </div>

          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            {pods.length > 0 && (
              <select
                className="select"
                style={{ width: "auto", minWidth: 165, padding: "7px 11px" }}
                value={selectedPodId || activePodId}
                onChange={(e) => setSelectedPodId(e.target.value)}
              >
                {pods.map((p) => (
                  <option key={p.id} value={p.id}>
                    Pod: {p.name}
                  </option>
                ))}
                <option value="direct">All / Direct Meets</option>
              </select>
            )}
            <a
              href="https://meet.google.com/new"
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary btn-sm"
            >
              <Video size={14} /> Instant Google Meet <ExternalLink size={13} />
            </a>
          </div>
        </div>
      </div>

      {/* TAB 1: Meet Rooms */}
      {viewTab === "rooms" && (
        <div className="two-col">
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Google Meet Study Rooms</h3>
                <p className="card-subtitle">
                  Create a room, invite peers by email/Gmail, or open room chat
                </p>
              </div>
            </div>

            {loading ? (
              <div className="empty-state">
                <p>Loading Google Meet rooms...</p>
              </div>
            ) : meetings.length === 0 ? (
              <div className="empty-state">
                <Video size={28} />
                <p>No Google Meet rooms yet. Create one using the form on the right!</p>
              </div>
            ) : (
              <div className="list-stack">
                {meetings.map((m) => {
                  const isSelected = activeMeeting?.id === m.id;
                  const canEnd =
                    m.is_active &&
                    (m.created_by === user.id || activePod?.my_role === "owner");
                  return (
                    <div
                      key={m.id}
                      className={`feed-item ${!m.is_active ? "voided" : ""}`}
                      style={
                        isSelected
                          ? {
                              borderColor: "var(--primary)",
                              boxShadow: "0 0 0 2px rgba(79,70,229,0.12)",
                            }
                          : undefined
                      }
                    >
                      <div className="feed-top">
                        <div>
                          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                            {m.is_active && <span className="live-dot" />}
                            <strong>{m.title}</strong>
                            <span
                              className={`badge ${
                                m.is_active ? "badge-success" : "badge-muted"
                              }`}
                            >
                              {m.is_active ? "Live Room" : "Ended"}
                            </span>
                            {m.pod_id === null && (
                              <span className="badge badge-primary">Direct</span>
                            )}
                          </div>
                          <div className="field-hint" style={{ marginTop: 3 }}>
                            Hosted by {m.creator_name} •{" "}
                            {new Date(m.created_at).toLocaleString()}
                          </div>
                        </div>

                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          {m.is_active && (
                            <a
                              href={m.meet_link}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="btn btn-primary btn-sm"
                            >
                              <Video size={14} /> Join Meet <ExternalLink size={13} />
                            </a>
                          )}
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              setActiveMeeting(m);
                              setViewTab("invite");
                            }}
                          >
                            <Mail size={14} /> Invite / Gmail
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              setActiveMeeting(m);
                              setChatMode("room");
                              setViewTab("chat");
                            }}
                          >
                            <MessageSquare size={14} /> Chat
                          </button>
                          {canEnd && (
                            <button
                              type="button"
                              className="btn btn-danger-soft btn-sm"
                              disabled={endingId === m.id}
                              onClick={() => handleEndMeeting(m.id)}
                            >
                              <Square size={12} /> End
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="feed-bottom">
                        <span
                          className="field-hint"
                          style={{
                            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
                            wordBreak: "break-all",
                          }}
                        >
                          {m.meet_link}
                        </span>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => copyLink(m)}
                        >
                          {copiedId === m.id ? <Check size={13} /> : <Copy size={13} />}
                          {copiedId === m.id ? "Copied" : "Copy Link"}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">Create &amp; Share a Google Meet Room</h3>
                <p className="card-subtitle">
                  1) Click &ldquo;Instant Google Meet&rdquo; above, then 2) paste the Meet link here
                </p>
              </div>
            </div>

            {error && (
              <div className="alert alert-error" style={{ marginBottom: 14 }}>
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>{error}</span>
              </div>
            )}

            <form className="form-stack" onSubmit={handleShareMeeting}>
              <div className="field">
                <label htmlFor="meet-title">Study Session Title</label>
                <input
                  id="meet-title"
                  className="input"
                  type="text"
                  placeholder="e.g. Evening Python Sprint & Doubt Clearing"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  minLength={3}
                  maxLength={120}
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="meet-url">Google Meet Link</label>
                <input
                  id="meet-url"
                  className="input"
                  type="url"
                  placeholder="https://meet.google.com/abc-defg-hij"
                  value={meetLink}
                  onChange={(e) => setMeetLink(e.target.value)}
                  required
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={creating}
              >
                <Plus size={16} />
                {creating ? "Creating..." : "Create Meet Room"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* TAB 2: Invite Peers (In-App + Gmail) */}
      {viewTab === "invite" && (
        <div className="grid-2">
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <UserPlus size={18} color="#4f46e5" /> Invite via Email &amp; Gmail
                </h3>
                <p className="card-subtitle">
                  Search a user by name/email or type any Gmail address and add your purpose
                </p>
              </div>
            </div>

            <form
              className="form-stack"
              onSubmit={(e) => {
                e.preventDefault();
                handleInviteAndGmail(true);
              }}
            >
              {inviteError && (
                <div className="alert alert-error">
                  <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
                  <span>{inviteError}</span>
                </div>
              )}

              {canHostActiveRoom && activeMeetingsList.length > 0 ? (
                <div className="field">
                  <label htmlFor="select-room-invite">Active Meeting Room</label>
                  <select
                    id="select-room-invite"
                    className="select"
                    value={activeMeeting.id}
                    onChange={(e) => {
                      const found = activeMeetingsList.find(
                        (m) => m.id === Number(e.target.value)
                      );
                      if (found) setActiveMeeting(found);
                    }}
                  >
                    {activeMeetingsList.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.title} ({m.meet_link})
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div
                  className="form-stack"
                  style={{
                    background: "var(--surface-muted)",
                    padding: 12,
                    borderRadius: 12,
                  }}
                >
                  <div className="field-hint" style={{ fontWeight: 600 }}>
                    Create your Meet room right here while sending the invite:
                  </div>
                  <div className="field">
                    <label htmlFor="inline-meet-title">Session Title</label>
                    <input
                      id="inline-meet-title"
                      className="input"
                      type="text"
                      placeholder="e.g. DSA Study Meet"
                      value={inlineTitle}
                      onChange={(e) => setInlineTitle(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="inline-meet-link">Google Meet Link</label>
                    <input
                      id="inline-meet-link"
                      className="input"
                      type="url"
                      placeholder="https://meet.google.com/abc-defg-hij"
                      value={inlineMeetLink}
                      onChange={(e) => setInlineMeetLink(e.target.value)}
                    />
                  </div>
                </div>
              )}

              {/* Unified Email Input + Live Registered User Search */}
              <div className="field">
                <label htmlFor="recipient-email">
                  Recipient Email / Search Name
                </label>
                <div style={{ position: "relative" }}>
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
                    id="recipient-email"
                    className="input"
                    type="text"
                    style={{ paddingLeft: 34 }}
                    placeholder="Write a name or Gmail e.g. gungun@gmail.com..."
                    value={recipientEmail}
                    onChange={(e) => {
                      setRecipientEmail(e.target.value);
                      setShowDropdown(true);
                      setInviteError("");
                    }}
                    onFocus={() => setShowDropdown(true)}
                    required
                  />
                </div>

                {searchingUsers && (
                  <span className="field-hint">Searching registered users...</span>
                )}

                {showDropdown && searchResults.length > 0 && (
                  <div className="search-results">
                    {searchResults.map((u) => (
                      <button
                        key={u.id}
                        type="button"
                        className="search-result-item"
                        onClick={() => {
                          setRecipientEmail(u.email);
                          setSearchResults([]);
                          setShowDropdown(false);
                        }}
                      >
                        <span>
                          <strong>{u.name}</strong>
                        </span>
                        <span className="field-hint">{u.email}</span>
                      </button>
                    ))}
                  </div>
                )}
                <span className="field-hint">
                  Pick a registered peer above or type any Gmail address directly.
                </span>
              </div>

              <div className="field">
                <label htmlFor="invite-purpose">Purpose of Joining</label>
                <textarea
                  id="invite-purpose"
                  className="textarea"
                  style={{ minHeight: 76 }}
                  placeholder="e.g. Join this Google Meet for a 45-min Python & FastAPI study sprint!"
                  value={purpose}
                  onChange={(e) => {
                    setPurpose(e.target.value);
                    setInviteError("");
                  }}
                  minLength={3}
                  maxLength={300}
                  required
                />
              </div>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={sendingInvite}
                >
                  <Mail size={15} />
                  {sendingInvite ? "Sending..." : "Send via Gmail & App"}
                </button>

                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={sendingInvite}
                  onClick={() => handleInviteAndGmail(false)}
                >
                  <UserPlus size={15} /> Save Invite Only
                </button>
              </div>

              {lastGmailLink && (
                <div className="alert alert-success">
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      width: "100%",
                      gap: 10,
                      flexWrap: "wrap",
                    }}
                  >
                    <span>
                      Gmail invite ready for <strong>{lastInvitedEmail}</strong>!
                    </span>
                    <a
                      href={lastGmailLink}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn btn-primary btn-sm"
                    >
                      <ExternalLink size={13} /> Open in Gmail
                    </a>
                  </div>
                </div>
              )}
            </form>
          </div>

          {/* Sent Invites History */}
          <div className="card">
            <div className="card-header">
              <div>
                <h3 className="card-title">
                  Sent Invitations {activeMeeting ? `— ${activeMeeting.title}` : ""}
                </h3>
                <p className="card-subtitle">
                  Track status or open Gmail compose for any invited peer
                </p>
              </div>
            </div>

            {roomInvites.length === 0 ? (
              <div className="empty-state">
                <Mail size={28} />
                <p>No in-app invitations recorded for this meeting room yet.</p>
              </div>
            ) : (
              <div className="list-stack">
                {roomInvites.map((inv) => (
                  <div key={inv.id} className="feed-item">
                    <div className="feed-top">
                      <div>
                        <strong>{inv.invitee_name}</strong>{" "}
                        <span className="field-hint">({inv.invitee_email})</span>
                      </div>
                      <span
                        className={`badge ${
                          inv.status === "accepted"
                            ? "badge-success"
                            : inv.status === "declined"
                            ? "badge-danger"
                            : "badge-warning"
                        }`}
                      >
                        {inv.status}
                      </span>
                    </div>
                    <p className="feed-note" style={{ fontSize: "0.88rem" }}>
                      <strong>Purpose:</strong> {inv.purpose}
                    </p>
                    {inv.gmail_compose_url && (
                      <div>
                        <a
                          href={inv.gmail_compose_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn-secondary btn-sm"
                        >
                          <Mail size={13} /> Open in Gmail <ExternalLink size={12} />
                        </a>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: Live Chat (Study Lounge + Pod Chat + Meet Room Chat) */}
      {viewTab === "chat" && (
        <div className="card">
          <div className="card-header" style={{ flexWrap: "wrap" }}>
            <div>
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <MessageSquare size={18} color="#4f46e5" />
                {effectiveChatMode === "room" && activeMeeting
                  ? `Meeting Chat — ${activeMeeting.title}`
                  : effectiveChatMode === "pod" && activePod
                  ? `Pod Chat — ${activePod.name}`
                  : "Study Lounge Chat (All Peers)"}
              </h3>
              <p className="card-subtitle">
                Chat live with peers right here (auto-updates every 3.5s)
              </p>
            </div>

            <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <div className="tabs">
                <button
                  type="button"
                  className={`tab-btn ${effectiveChatMode === "general" ? "active" : ""}`}
                  onClick={() => setChatMode("general")}
                >
                  Study Lounge
                </button>
                {activeMeeting && (
                  <button
                    type="button"
                    className={`tab-btn ${effectiveChatMode === "room" ? "active" : ""}`}
                    onClick={() => setChatMode("room")}
                  >
                    Meet Room Chat
                  </button>
                )}
                {activePod && (
                  <button
                    type="button"
                    className={`tab-btn ${effectiveChatMode === "pod" ? "active" : ""}`}
                    onClick={() => setChatMode("pod")}
                  >
                    Pod Group Chat
                  </button>
                )}
              </div>

              {effectiveChatMode === "room" && activeMeeting?.is_active && (
                <a
                  href={activeMeeting.meet_link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-primary btn-sm"
                >
                  <Video size={13} /> Join Meet <ExternalLink size={12} />
                </a>
              )}
            </div>
          </div>

          <div className="chat-box" style={{ height: 360 }}>
            {displayedMessages.length === 0 ? (
              <div
                style={{
                  margin: "auto",
                  textAlign: "center",
                  color: "var(--text-muted)",
                  fontSize: "0.88rem",
                }}
              >
                No messages yet. Say hello to start chatting with peers!
              </div>
            ) : (
              displayedMessages.map((msg) => {
                const isMine = msg.sender_id === user.id;
                return (
                  <div
                    key={msg.id}
                    className={`chat-msg ${isMine ? "mine" : ""}`}
                  >
                    <div className="chat-meta">
                      {isMine ? "You" : msg.sender_name} •{" "}
                      {new Date(msg.created_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </div>
                    <div className="chat-text">{msg.content}</div>
                  </div>
                );
              })
            )}
            <div ref={chatEndRef} />
          </div>

          <form
            onSubmit={handleSendMessage}
            style={{ display: "flex", gap: 8, marginTop: 12 }}
          >
            <input
              className="input"
              placeholder={
                effectiveChatMode === "room" && activeMeeting
                  ? `Message "${activeMeeting.title}" room...`
                  : effectiveChatMode === "pod" && activePod
                  ? `Message ${activePod.name}...`
                  : "Write a message to peers in Study Lounge..."
              }
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              maxLength={1000}
              required
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={sendingMsg || !chatInput.trim()}
            >
              <Send size={15} /> Send
            </button>
          </form>
        </div>
      )}

      {/* TAB 4: Incoming Invitations */}
      {viewTab === "invites" && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Mail size={18} color="#4f46e5" /> Incoming Google Meet Invitations
              </h3>
              <p className="card-subtitle">
                See why peers invited you, accept to join the Meet &amp; open room chat
              </p>
            </div>
          </div>

          {incomingInvites.length === 0 ? (
            <div className="empty-state">
              <Mail size={28} />
              <p>No meeting invitations yet.</p>
            </div>
          ) : (
            <div className="list-stack">
              {incomingInvites.map((inv) => (
                <div key={inv.id} className="feed-item">
                  <div className="feed-top">
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <strong>{inv.meeting_title}</strong>
                        <span className="badge badge-primary">{inv.pod_name}</span>
                        <span
                          className={`badge ${
                            inv.status === "accepted"
                              ? "badge-success"
                              : inv.status === "declined"
                              ? "badge-danger"
                              : "badge-warning"
                          }`}
                        >
                          {inv.status}
                        </span>
                        {!inv.meeting_is_active && (
                          <span className="badge badge-muted">Ended</span>
                        )}
                      </div>
                      <div className="field-hint" style={{ marginTop: 3 }}>
                        Invited by <strong>{inv.sender_name}</strong> ({inv.sender_email})
                      </div>
                    </div>

                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {inv.status === "pending" && (
                        <>
                          <button
                            type="button"
                            className="btn btn-success-soft btn-sm"
                            onClick={() => handleRespondInvite(inv, "accepted")}
                          >
                            <CheckCircle2 size={14} /> Accept
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-soft btn-sm"
                            onClick={() => handleRespondInvite(inv, "declined")}
                          >
                            <XCircle size={14} /> Decline
                          </button>
                        </>
                      )}

                      {inv.meeting_is_active && (
                        <a
                          href={inv.meet_link}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn-primary btn-sm"
                        >
                          <Video size={14} /> Join Meet <ExternalLink size={13} />
                        </a>
                      )}

                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => {
                          setActiveMeeting({
                            id: inv.meeting_id,
                            pod_id: inv.pod_id,
                            title: inv.meeting_title,
                            meet_link: inv.meet_link,
                            is_active: inv.meeting_is_active,
                            creator_name: inv.sender_name,
                            created_at: inv.created_at,
                            isInvitedRoom: true,
                          });
                          setChatMode("room");
                          setViewTab("chat");
                        }}
                      >
                        <MessageSquare size={14} /> Open Chat
                      </button>
                    </div>
                  </div>

                  <div className="alert alert-info" style={{ padding: "8px 12px" }}>
                    <span>
                      <strong>Purpose:</strong> {inv.purpose}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </>
  );
}
