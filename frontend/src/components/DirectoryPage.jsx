import { useState } from "react";
import { Building2, BookMarked, Plus, Pencil, Trash2, Info } from "lucide-react";
import { api } from "../api";

function ResourceColumn({
  title,
  subtitle,
  icon: Icon,
  items,
  isAdmin,
  secondaryLabel,
  secondaryPlaceholder,
  onCreate,
  onUpdate,
  onToggleActive,
  onDelete,
  notify,
}) {
  const [name, setName] = useState("");
  const [secondary, setSecondary] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState("");
  const [editSecondary, setEditSecondary] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleCreate(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await onCreate(name.trim(), secondary.trim() || null);
      setName("");
      setSecondary("");
      notify(`${title.slice(0, -1)} created!`, "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveEdit(id) {
    setBusy(true);
    try {
      await onUpdate(id, editName.trim(), editSecondary.trim() || null);
      setEditingId(null);
      notify("Updated successfully", "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(id) {
    setBusy(true);
    try {
      await onDelete(id);
      notify("Deleted successfully", "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Icon size={18} color="#4f46e5" />
            {title} ({items.length})
          </h3>
          <p className="card-subtitle">{subtitle}</p>
        </div>
      </div>

      {isAdmin && (
        <form
          className="form-stack"
          onSubmit={handleCreate}
          style={{
            background: "var(--surface-muted)",
            padding: 14,
            borderRadius: 12,
            marginBottom: 16,
          }}
        >
          <div className="form-row">
            <input
              className="input"
              placeholder="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              minLength={2}
              maxLength={100}
              required
            />
            <input
              className="input"
              placeholder={secondaryPlaceholder}
              value={secondary}
              onChange={(e) => setSecondary(e.target.value)}
              maxLength={255}
            />
          </div>
          <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>
            <Plus size={14} /> Add {title.slice(0, -1)}
          </button>
        </form>
      )}

      {items.length === 0 ? (
        <div className="empty-state">
          <p>No {title.toLowerCase()} added yet.</p>
        </div>
      ) : (
        <div className="list-stack">
          {items.map((item) => {
            const extra = item.location ?? item.description ?? "";
            const isEditing = editingId === item.id;

            return (
              <div key={item.id} className="feed-item">
                {isEditing ? (
                  <div className="form-stack">
                    <div className="form-row">
                      <input
                        className="input"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        minLength={2}
                        maxLength={100}
                      />
                      <input
                        className="input"
                        placeholder={secondaryLabel}
                        value={editSecondary}
                        onChange={(e) => setEditSecondary(e.target.value)}
                        maxLength={255}
                      />
                    </div>
                    <div style={{ display: "flex", gap: 8 }}>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        disabled={busy}
                        onClick={() => handleSaveEdit(item.id)}
                      >
                        Save
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setEditingId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="feed-top">
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                        <strong>{item.name}</strong>
                        {typeof item.is_active === "boolean" && (
                          <span
                            className={`badge ${
                              item.is_active ? "badge-success" : "badge-muted"
                            }`}
                          >
                            {item.is_active ? "Active" : "Inactive"}
                          </span>
                        )}
                      </div>
                      {extra && <div className="field-hint">{extra}</div>}
                    </div>
                    {isAdmin && (
                      <div style={{ display: "flex", gap: 6 }}>
                        {onToggleActive && typeof item.is_active === "boolean" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={busy}
                            onClick={() => onToggleActive(item)}
                          >
                            {item.is_active ? "Disable" : "Enable"}
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => {
                            setEditingId(item.id);
                            setEditName(item.name);
                            setEditSecondary(extra);
                          }}
                        >
                          <Pencil size={13} />
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger-soft btn-sm"
                          disabled={busy}
                          onClick={() => handleDelete(item.id)}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function DirectoryPage({
  user,
  campuses,
  subjects,
  onRefresh,
  notify,
}) {
  const isAdmin = user.role === "admin" || user.role === "org_admin";

  return (
    <>
      {!isAdmin && (
        <div className="alert alert-info">
          <Info size={17} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>
            You are signed in as a <strong>student</strong>. Campuses and subjects
            can be browsed here; <strong>admin</strong> privileges are required to
            add, edit, or delete entries.
          </span>
        </div>
      )}

      <div className="grid-2">
        <ResourceColumn
          title="Campuses"
          subtitle="Study pod campuses across locations"
          icon={Building2}
          items={campuses}
          isAdmin={isAdmin}
          secondaryLabel="Location"
          secondaryPlaceholder="Location (optional)"
          notify={notify}
          onCreate={async (name, location) => {
            await api.createCampus({ name, location });
            await onRefresh();
          }}
          onUpdate={async (id, name, location) => {
            await api.updateCampus(id, { name, location });
            await onRefresh();
          }}
          onDelete={async (id) => {
            await api.deleteCampus(id);
            await onRefresh();
          }}
        />

        <ResourceColumn
          title="Subjects"
          subtitle="Curriculum topics available for peer rescues"
          icon={BookMarked}
          items={subjects}
          isAdmin={isAdmin}
          secondaryLabel="Description"
          secondaryPlaceholder="Description (optional)"
          notify={notify}
          onCreate={async (name, description) => {
            await api.createSubject({ name, description });
            await onRefresh();
          }}
          onUpdate={async (id, name, description) => {
            await api.updateSubject(id, { name, description });
            await onRefresh();
          }}
          onToggleActive={async (item) => {
            await api.toggleSubjectActive(item.id, !item.is_active);
            await onRefresh();
            notify(
              `${item.name} marked ${!item.is_active ? "active" : "inactive"}`,
              "success"
            );
          }}
          onDelete={async (id) => {
            await api.deleteSubject(id);
            await onRefresh();
          }}
        />
      </div>
    </>
  );
}
