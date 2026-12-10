const API_BASE = import.meta.env.VITE_API_URL || "/api";
const TOKEN_KEY = "gs_access_token";

let onUnauthorizedCallback = null;

export function setUnauthorizedHandler(fn) {
  onUnauthorizedCallback = fn;
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

function extractErrorMessage(data, status) {
  if (!data) return `Request failed (${status})`;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((err) => {
        const field = Array.isArray(err.loc) ? err.loc.slice(1).join(".") : "";
        return field ? `${field}: ${err.msg}` : err.msg;
      })
      .join(" • ");
  }
  if (typeof data.message === "string") return data.message;
  return `Request failed (${status})`;
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (auth) {
    const token = getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(
      "Cannot reach the backend server. Make sure FastAPI is running on port 8000."
    );
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    if (response.status === 401 && auth && onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
    throw new Error(extractErrorMessage(data, response.status));
  }

  return data;
}

export const api = {
  // Auth
  register: (payload) =>
    request("/auth/register", { method: "POST", body: payload, auth: false }),
  login: (payload) =>
    request("/auth/login", { method: "POST", body: payload, auth: false }),
  getMe: () => request("/auth/me"),
  updateMe: (payload) => request("/auth/me", { method: "PUT", body: payload }),

  // Campuses
  getPublicCampuses: () => request("/campuses/", { auth: false }),
  getCampuses: () => request("/campuses/"),
  createCampus: (payload) =>
    request("/campuses/", { method: "POST", body: payload }),
  updateCampus: (id, payload) =>
    request(`/campuses/${id}`, { method: "PUT", body: payload }),
  deleteCampus: (id) => request(`/campuses/${id}`, { method: "DELETE" }),

  // Subjects
  getSubjects: () => request("/subjects/"),
  createSubject: (payload) =>
    request("/subjects/", { method: "POST", body: payload }),
  updateSubject: (id, payload) =>
    request(`/subjects/${id}`, { method: "PUT", body: payload }),
  toggleSubjectActive: (id, is_active) =>
    request(`/subjects/${id}`, { method: "PATCH", body: { is_active } }),
  deleteSubject: (id) => request(`/subjects/${id}`, { method: "DELETE" }),

  // Study Pods
  getMyPods: () => request("/pods/"),
  createPod: (payload) => request("/pods/", { method: "POST", body: payload }),
  joinPod: (inviteCode) =>
    request("/pods/join", {
      method: "POST",
      body: { invite_code: inviteCode },
    }),
  leavePod: (podId) =>
    request(`/pods/${podId}/leave`, { method: "POST" }),
  transferPodOwnership: (podId, new_owner_id) =>
    request(`/pods/${podId}/transfer-ownership`, {
      method: "POST",
      body: { new_owner_id },
    }),

  // Check-ins & Reactions
  getCheckins: (scope = "all") => request(`/checkins/?scope=${scope}`),
  createCheckin: (payload) =>
    request("/checkins/", { method: "POST", body: payload }),
  voidCheckin: (checkinId) =>
    request(`/checkins/${checkinId}/void`, { method: "PATCH" }),
  toggleReaction: (checkinId, reaction) =>
    request(`/checkins/${checkinId}/reaction`, {
      method: "POST",
      body: { reaction },
    }),
  getCheerNudges: () => request("/cheer-nudges/"),

  // Weekly Pledges
  getPodPledges: (podId) => request(`/pods/${podId}/pledges/`),
  getMyPledge: (podId) => request(`/pods/${podId}/pledges/me`),
  createPledge: (podId, payload) =>
    request(`/pods/${podId}/pledges/`, { method: "POST", body: payload }),
  updateMyPledge: (podId, payload) =>
    request(`/pods/${podId}/pledges/me`, { method: "PUT", body: payload }),

  // Rescues
  getPodRescues: (podId) => request(`/pods/${podId}/rescues`),
  createRescue: (podId, payload) =>
    request(`/pods/${podId}/rescues`, { method: "POST", body: payload }),
  completeRescue: (rescueId, duration_minutes = 60) =>
    request(`/rescues/${rescueId}/complete`, {
      method: "POST",
      body: { duration_minutes },
    }),

  // Moderation, Leaderboards & Weekly Digest
  getModerationFlags: () => request("/moderation/flags"),
  resolveModerationFlag: (flagId, resolution, note = null) =>
    request(`/moderation/flags/${flagId}`, {
      method: "PATCH",
      body: { resolution, note },
    }),
  getPodLeaderboard: (limit = 20, offset = 0) =>
    request(`/leaderboard/pods?limit=${limit}&offset=${offset}`),
  getHelperLeaderboard: ({ weekKey, campusId, subjectId, limit = 20, offset = 0 } = {}) => {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (weekKey) params.set("week_key", weekKey);
    if (campusId) params.set("campus_id", String(campusId));
    if (subjectId) params.set("subject_id", String(subjectId));
    return request(`/leaderboard/helpers?${params.toString()}`);
  },
  getWeeklyDigest: ({ weekKey, campusId } = {}) => {
    const params = new URLSearchParams();
    if (weekKey) params.set("week_key", weekKey);
    if (campusId) params.set("campus_id", String(campusId));
    const qs = params.toString();
    return request(`/digest/${qs ? `?${qs}` : ""}`);
  },
  generateWeeklyDigest: (payload = {}) =>
    request("/digest/generate", { method: "POST", body: payload }),

  // Google Meet Study Rooms, Invites & Chat
  searchUsersByEmail: (query = "") =>
    request(`/meetings/users/search?q=${encodeURIComponent(query)}`),
  getIncomingInvites: () => request("/meetings/invites/incoming"),
  respondToInvite: (inviteId, status) =>
    request(`/meetings/invites/${inviteId}`, {
      method: "PATCH",
      body: { status },
    }),
  getMyMeetings: () => request("/meetings/my"),
  createMeeting: (payload) =>
    request("/meetings/", { method: "POST", body: payload }),
  getPodMeetings: (podId) => request(`/pods/${podId}/meetings`),
  createPodMeeting: (podId, payload) =>
    request(`/pods/${podId}/meetings`, { method: "POST", body: payload }),
  endMeeting: (meetingId) =>
    request(`/meetings/${meetingId}/end`, { method: "PATCH" }),
  getMeetingInvites: (meetingId) => request(`/meetings/${meetingId}/invites`),
  sendMeetingInvite: (meetingId, payload) =>
    request(`/meetings/${meetingId}/invites`, {
      method: "POST",
      body: payload,
    }),
  sendGmailInvite: (meetingId, payload) =>
    request(`/meetings/${meetingId}/gmail-invite`, {
      method: "POST",
      body: payload,
    }),
  getMeetingMessages: (meetingId) => request(`/meetings/${meetingId}/messages`),
  sendMeetingMessage: (meetingId, content) =>
    request(`/meetings/${meetingId}/messages`, {
      method: "POST",
      body: { content },
    }),
  getPodMessages: (podId) => request(`/pods/${podId}/messages`),
  sendPodMessage: (podId, content) =>
    request(`/pods/${podId}/messages`, {
      method: "POST",
      body: { content },
    }),
  getGeneralMessages: () => request("/chat/general"),
  sendGeneralMessage: (content) =>
    request("/chat/general", {
      method: "POST",
      body: { content },
    }),

  // Admin Panel
  getAdminOverview: () => request("/admin/overview"),
  getAdminUsers: () => request("/admin/users"),
  updateUserRole: (userId, role) =>
    request(`/admin/users/${userId}/role`, {
      method: "PATCH",
      body: { role },
    }),
  getAdminPods: () => request("/admin/pods"),
  updatePodStatus: (podId, status) =>
    request(`/admin/pods/${podId}/status`, {
      method: "PATCH",
      body: { status },
    }),
  getAdminRescues: () => request("/admin/rescues"),
};
