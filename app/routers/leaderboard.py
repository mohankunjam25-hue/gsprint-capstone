from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pledge import WeeklyPledge
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue_credit import RescueCredit
from app.models.user import User
from app.services.digest_service import _to_utc, normalize_week_key
from app.services.pledge_service import get_member_weekly_progress

router = APIRouter(prefix="/leaderboard", tags=["Leaderboards"])


@router.get("/pods")
def get_pod_leaderboard(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Rank active pods by current_streak and current-week pledge completion rate."""
    week_key, week_start_utc, week_end_utc, _ = normalize_week_key()
    pods = db.query(Pod).filter(Pod.status == "active").all()
    campus_map = {c.id: c.name for c in db.query(Campus).all()}

    ranked = []
    for pod in pods:
        members = (
            db.query(PodMember)
            .filter(PodMember.pod_id == pod.id, PodMember.left_at.is_(None))
            .all()
        )
        active_count = len(members)
        met_count = 0
        for m in members:
            pledge = (
                db.query(WeeklyPledge)
                .filter(
                    WeeklyPledge.pod_id == pod.id,
                    WeeklyPledge.user_id == m.user_id,
                    WeeklyPledge.week_key == week_key,
                )
                .first()
            )
            req_s = pledge.effective_target_sessions if pledge else 5
            req_m = pledge.effective_target_minutes if pledge else 300
            ls, lm = get_member_weekly_progress(db, m.user_id, week_start_utc, week_end_utc)
            if ls >= req_s and lm >= req_m:
                met_count += 1

        completion_rate = round((met_count / active_count) * 100, 1) if active_count else 0.0
        ranked.append(
            {
                "pod_id": pod.id,
                "name": pod.name,
                "campus_id": pod.campus_id,
                "campus_name": campus_map.get(pod.campus_id),
                "current_streak": getattr(pod, "current_streak", 0),
                "best_streak": getattr(pod, "best_streak", 0),
                "active_member_count": active_count,
                "weekly_completion_rate": completion_rate,
            }
        )

    ranked.sort(
        key=lambda x: (x["current_streak"], x["weekly_completion_rate"], x["best_streak"]),
        reverse=True,
    )
    return {
        "week_key": week_key,
        "total": len(ranked),
        "limit": limit,
        "offset": offset,
        "items": ranked[offset: offset + limit],
    }


@router.get("/helpers")
def get_helper_and_learner_leaderboard(
    week_key: str | None = Query(default=None),
    campus_id: int | None = Query(default=None),
    subject_id: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return top rescue helpers and top consistent learners filtered by week, campus, subject."""
    canonical_key, week_start_utc, week_end_utc, _ = normalize_week_key(week_key)

    user_query = db.query(User)
    if campus_id is not None:
        user_query = user_query.filter(User.campus_id == campus_id)
    users = {u.id: u for u in user_query.all()}

    helper_stats: dict[int, dict] = {}
    for cr in db.query(RescueCredit).all():
        if cr.user_id not in users:
            continue
        if not (week_start_utc <= _to_utc(cr.created_at) < week_end_utc):
            continue
        if cr.assist_points <= 0:
            continue
        entry = helper_stats.setdefault(
            cr.user_id,
            {
                "user_id": cr.user_id,
                "name": users[cr.user_id].name,
                "campus_id": users[cr.user_id].campus_id,
                "assist_points": 0,
                "rescue_minutes": 0,
            },
        )
        entry["assist_points"] += cr.assist_points
        entry["rescue_minutes"] += cr.credit_minutes

    learner_stats: dict[int, dict] = {}
    for ci in db.query(Checkin).filter(Checkin.voided_at.is_(None)).all():
        if ci.user_id not in users:
            continue
        if subject_id is not None and ci.subject_id != subject_id:
            continue
        if not (week_start_utc <= _to_utc(ci.started_at) < week_end_utc):
            continue
        entry = learner_stats.setdefault(
            ci.user_id,
            {
                "user_id": ci.user_id,
                "name": users[ci.user_id].name,
                "campus_id": users[ci.user_id].campus_id,
                "sessions_count": 0,
                "total_minutes": 0,
            },
        )
        entry["sessions_count"] += 1
        entry["total_minutes"] += ci.duration_minutes

    helpers = sorted(
        helper_stats.values(),
        key=lambda x: (x["assist_points"], x["rescue_minutes"]),
        reverse=True,
    )
    learners = sorted(
        learner_stats.values(),
        key=lambda x: (x["total_minutes"], x["sessions_count"]),
        reverse=True,
    )

    return {
        "week_key": canonical_key,
        "limit": limit,
        "offset": offset,
        "top_helpers": helpers[offset: offset + limit],
        "top_learners": learners[offset: offset + limit],
    }
