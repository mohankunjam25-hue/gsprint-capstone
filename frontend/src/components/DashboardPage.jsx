import { Clock, Users, LifeBuoy, CheckCircle2, ArrowRight } from "lucide-react";

function isSameLocalDay(isoString) {
  const d = new Date(isoString);
  const now = new Date();
  return (
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  );
}

export default function DashboardPage({
  user,
  pods,
  checkins,
  openRescuesCount,
  onNavigate,
}) {
  const myActiveCheckins = checkins.filter(
    (c) => c.user_id === user.id && !c.voided_at
  );
  const todayMinutes = myActiveCheckins
    .filter((c) => isSameLocalDay(c.started_at))
    .reduce((sum, c) => sum + c.duration_minutes, 0);

  const totalMinutes = myActiveCheckins.reduce(
    (sum, c) => sum + c.duration_minutes,
    0
  );

  const dailyPct = Math.min(100, Math.round((todayMinutes / 600) * 100));

  return (
    <>
      <div className="card" style={{ background: "linear-gradient(135deg, #eef2ff 0%, #ffffff 70%)" }}>
        <div className="card-header" style={{ marginBottom: 8 }}>
          <div>
            <h3 className="card-title" style={{ fontSize: "1.2rem" }}>
              Welcome back, {user.name}
            </h3>
            <p className="card-subtitle">
              Track your daily sprint goal (up to 600 min/day) and stay connected with your study pods.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate("checkins")}
            >
              Log Study Check-in <ArrowRight size={15} />
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigate("pods")}
            >
              Manage Pods
            </button>
          </div>
        </div>
      </div>

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">
            <span>Today&apos;s Study Time</span>
            <Clock size={16} color="#4f46e5" />
          </div>
          <div className="stat-value">{todayMinutes} min</div>
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${dailyPct}%` }} />
          </div>
          <div className="stat-foot">{todayMinutes} / 600 daily limit</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <span>Active Study Pods</span>
            <Users size={16} color="#059669" />
          </div>
          <div className="stat-value">{pods.length} / 2</div>
          <div className="stat-foot">
            {pods.length === 0
              ? "Create or join a pod"
              : `${2 - pods.length} slot${2 - pods.length === 1 ? "" : "s"} remaining`}
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <span>Completed Sprints</span>
            <CheckCircle2 size={16} color="#4f46e5" />
          </div>
          <div className="stat-value">{myActiveCheckins.length}</div>
          <div className="stat-foot">{totalMinutes} total minutes logged</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">
            <span>Open Pod Rescues</span>
            <LifeBuoy size={16} color="#d97706" />
          </div>
          <div className="stat-value">{openRescuesCount}</div>
          <div className="stat-foot">Help podmates after Wed 12 PM IST</div>
        </div>
      </div>

      <div className="two-col">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recent Pod &amp; Personal Check-ins</h3>
              <p className="card-subtitle">Latest study activity across your network</p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate("checkins")}
            >
              View All
            </button>
          </div>

          {checkins.length === 0 ? (
            <div className="empty-state">
              <Clock size={26} />
              <p>No check-ins logged yet. Start by logging your first sprint!</p>
            </div>
          ) : (
            <div className="list-stack">
              {checkins.slice(0, 4).map((c) => (
                <div
                  key={c.id}
                  className={`feed-item ${c.voided_at ? "voided" : ""}`}
                >
                  <div className="feed-top">
                    <div>
                      <strong>{c.user_name}</strong>{" "}
                      <span className="badge badge-primary" style={{ marginLeft: 6 }}>
                        {c.duration_minutes} min
                      </span>
                      {c.voided_at && (
                        <span className="badge badge-danger" style={{ marginLeft: 6 }}>
                          Voided
                        </span>
                      )}
                    </div>
                    <span className="field-hint">
                      {new Date(c.started_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="feed-note">{c.topic_note}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Your Active Study Pods</h3>
              <p className="card-subtitle">Share invite codes to grow your pod (max 6)</p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate("pods")}
            >
              Open Pods
            </button>
          </div>

          {pods.length === 0 ? (
            <div className="empty-state">
              <Users size={26} />
              <p>You aren&apos;t in any active pods yet.</p>
            </div>
          ) : (
            <div className="list-stack">
              {pods.map((pod) => (
                <div key={pod.id} className="feed-item">
                  <div className="feed-top">
                    <div>
                      <strong>{pod.name}</strong>
                      <div className="field-hint">
                        {pod.campus_name || `Campus #${pod.campus_id}`} •{" "}
                        {pod.member_count}/6 members
                      </div>
                    </div>
                    <span className="badge badge-success">{pod.my_role}</span>
                  </div>
                  <div className="invite-box">Code: {pod.invite_code}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </>
  );
}
