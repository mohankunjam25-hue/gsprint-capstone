import { useState } from "react";
import { User, Save, LogOut, AlertCircle } from "lucide-react";
import { api } from "../api";

export default function ProfilePage({ user, onProfileUpdated, onLogout, notify }) {
  const [name, setName] = useState(user.name || "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSave(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const updated = await api.updateMe({ name: name.trim() });
      onProfileUpdated(updated);
      notify("Profile updated!", "success");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid-2">
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <User size={18} color="#4f46e5" /> Account Profile
            </h3>
            <p className="card-subtitle">Manage your display name and session</p>
          </div>
          <span className="badge badge-primary" style={{ textTransform: "capitalize" }}>
            {user.role}
          </span>
        </div>

        {error && (
          <div className="alert alert-error" style={{ marginBottom: 14 }}>
            <AlertCircle size={17} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{error}</span>
          </div>
        )}

        <form className="form-stack" onSubmit={handleSave}>
          <div className="field">
            <label htmlFor="profile-name">Full Name</label>
            <input
              id="profile-name"
              className="input"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              minLength={2}
              maxLength={100}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="profile-email">Email</label>
            <input
              id="profile-email"
              className="input"
              type="email"
              value={user.email}
              disabled
            />
          </div>

          <div className="form-row">
            <div className="field">
              <label>User ID</label>
              <input className="input" value={`#${user.id}`} disabled />
            </div>
            <div className="field">
              <label>Role</label>
              <input className="input" value={user.role} disabled />
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, marginTop: 4 }}>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              <Save size={15} /> {saving ? "Saving..." : "Save Changes"}
            </button>
            <button
              type="button"
              className="btn btn-danger-soft"
              onClick={onLogout}
            >
              <LogOut size={15} /> Sign Out
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
