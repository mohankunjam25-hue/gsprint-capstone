import { useEffect, useState } from "react";
import { BookOpen, Clock, LifeBuoy, Users, AlertCircle } from "lucide-react";
import { api, setToken } from "../api";

export default function AuthPage({ onAuthSuccess }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [campusId, setCampusId] = useState("");
  const [campuses, setCampuses] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api
      .getPublicCampuses()
      .then((list) => setCampuses(Array.isArray(list) ? list : []))
      .catch(() => {});
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setLoading(true);

    try {
      if (mode === "register") {
        await api.register({
          name: name.trim(),
          email: email.trim(),
          password,
          campus_id: campusId ? Number(campusId) : null,
        });
        // Auto-login immediately after registration
        const loginData = await api.login({
          email: email.trim(),
          password,
        });
        setToken(loginData.access_token);
        await onAuthSuccess();
      } else {
        const loginData = await api.login({
          email: email.trim(),
          password,
        });
        setToken(loginData.access_token);
        await onAuthSuccess();
      }
    } catch (err) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-hero">
        <div className="auth-brand">
          <span className="brand-mark">
            <BookOpen size={20} />
          </span>
          <span>GroupSprint</span>
        </div>

        <div>
          <h1>Stay consistent with your study pod.</h1>
          <p>
            Track focused study sessions, cheer on your podmates, and jump in
            with peer rescues whenever someone gets stuck mid-week.
          </p>

          <div className="auth-features">
            <div className="auth-feature">
              <Clock size={20} />
              <div>
                <strong>Verified Study Check-ins</strong>
                <span>Log 15–240 minute sprints and react to podmates.</span>
              </div>
            </div>
            <div className="auth-feature">
              <Users size={20} />
              <div>
                <strong>Tight-Knit Study Pods</strong>
                <span>Collaborate in pods of up to 6 members via invite code.</span>
              </div>
            </div>
            <div className="auth-feature">
              <LifeBuoy size={20} />
              <div>
                <strong>Mid-Week Peer Rescues</strong>
                <span>Request help on tough subjects and rescue teammates.</span>
              </div>
            </div>
          </div>
        </div>

        <div style={{ fontSize: "0.82rem", opacity: 0.78 }}>
          GroupSprint • FastAPI + React
        </div>
      </div>

      <div className="auth-panel">
        <div className="auth-card">
          <div style={{ marginBottom: 22 }}>
            <div className="tabs" style={{ marginBottom: 18 }}>
              <button
                type="button"
                className={`tab-btn ${mode === "login" ? "active" : ""}`}
                onClick={() => {
                  setMode("login");
                  setError("");
                  setNotice("");
                }}
              >
                Sign In
              </button>
              <button
                type="button"
                className={`tab-btn ${mode === "register" ? "active" : ""}`}
                onClick={() => {
                  setMode("register");
                  setError("");
                  setNotice("");
                }}
              >
                Create Account
              </button>
            </div>

            <h2 style={{ margin: "0 0 6px", fontSize: "1.4rem" }}>
              {mode === "login" ? "Welcome back" : "Join GroupSprint"}
            </h2>
            <p className="card-subtitle">
              {mode === "login"
                ? "Sign in with your account to access your pods and check-ins."
                : "Create a student account to log sprints and join study pods."}
            </p>
          </div>

          {error && (
            <div className="alert alert-error" style={{ marginBottom: 16 }}>
              <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
              <span>{error}</span>
            </div>
          )}

          {notice && (
            <div className="alert alert-success" style={{ marginBottom: 16 }}>
              <span>{notice}</span>
            </div>
          )}

          <form className="form-stack" onSubmit={handleSubmit}>
            {mode === "register" && (
              <>
                <div className="field">
                  <label htmlFor="auth-name">Full Name</label>
                  <input
                    id="auth-name"
                    className="input"
                    type="text"
                    placeholder="e.g. Aarav Sharma"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    minLength={2}
                    maxLength={100}
                    required
                  />
                </div>

                {campuses.length > 0 && (
                  <div className="field">
                    <label htmlFor="auth-campus">Campus (optional)</label>
                    <select
                      id="auth-campus"
                      className="select"
                      value={campusId}
                      onChange={(e) => setCampusId(e.target.value)}
                    >
                      <option value="">Select campus...</option>
                      {campuses.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name} {c.location ? `(${c.location})` : ""}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </>
            )}

            <div className="field">
              <label htmlFor="auth-email">Email Address</label>
              <input
                id="auth-email"
                className="input"
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <div className="field-label-row">
                <label htmlFor="auth-password">Password</label>
                {mode === "register" && (
                  <span className="field-hint">Min 8 characters</span>
                )}
              </div>
              <input
                id="auth-password"
                className="input"
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={mode === "register" ? 8 : 1}
                required
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ marginTop: 6, padding: "11px 16px" }}
              disabled={loading}
            >
              {loading
                ? "Please wait..."
                : mode === "login"
                ? "Sign In"
                : "Create Account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
