from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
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
from app.services.digest_service import normalize_week_key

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
    if not pods:
        return {"week_key": week_key, "total": 0, "limit": limit, "offset": offset, "items": []}

    campus_map = {c.id: c.name for c in db.query(Campus).all()}

    # Batch load memberships and pledges in 2 queries instead of N+1 per member
    pod_members_map: dict[int, list[int]] = {}
    for pm in db.query(PodMember).filter(PodMember.left_at.is_(None)).all():
        pod_members_map.setdefault(pm.pod_id, []).append(pm.user_id)

    pledge_map: dict[tuple[int, int], tuple[int, int]] = {}
    for pl in db.query(WeeklyPledge).filter(WeeklyPledge.week_key == week_key).all():
        pledge_map[(pl.pod_id, pl.user_id)] = (
            pl.effective_target_sessions,
            pl.effective_target_minutes,
        )

    # Batch aggregate check-in counts/minutes & rescue credit counts/minutes per user
    checkin_progress: dict[int, tuple[int, int]] = {
        uid: (int(cnt or 0), int(mins or 0))
        for uid, cnt, mins in (
            db.query(
                Checkin.user_id,
                func.count(Checkin.id),
                func.coalesce(func.sum(Checkin.duration_minutes), 0),
            )
            .filter(
                Checkin.voided_at.is_(None),
                Checkin.started_at >= week_start_utc,
                Checkin.started_at < week_end_utc,
            )
            .group_by(Checkin.user_id)
            .all()
        )
    }

    rescue_progress: dict[int, tuple[int, int]] = {
        uid: (int(cnt or 0), int(mins or 0))
        for uid, cnt, mins in (
            db.query(
                RescueCredit.user_id,
                func.count(RescueCredit.id),
                func.coalesce(func.sum(RescueCredit.credit_minutes), 0),
            )
            .filter(
                RescueCredit.created_at >= week_start_utc,
                RescueCredit.created_at < week_end_utc,
            )
            .group_by(RescueCredit.user_id)
            .all()
        )
    }

    ranked = []
    for pod in pods:
        member_ids = pod_members_map.get(pod.id, [])
        active_count = len(member_ids)
        met_count = 0
        for uid in member_ids:
            req_s, req_m = pledge_map.get((pod.id, uid), (5, 300))
            cs, cm = checkin_progress.get(uid, (0, 0))
            rs, rm = rescue_progress.get(uid, (0, 0))
            if (cs + rs) >= req_s and (cm + rm) >= req_m:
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

    helper_rows = (
        db.query(
            RescueCredit.user_id,
            func.coalesce(func.sum(RescueCredit.assist_points), 0),
            func.coalesce(func.sum(RescueCredit.credit_minutes), 0),
        )
        .filter(
            RescueCredit.assist_points > 0,
            RescueCredit.created_at >= week_start_utc,
            RescueCredit.created_at < week_end_utc,
        )
        .group_by(RescueCredit.user_id)
        .all()
    )

    helpers = []
    for uid, pts, mins in helper_rows:
        if uid not in users:
            continue
        helpers.append(
            {
                "user_id": uid,
                "name": users[uid].name,
                "campus_id": users[uid].campus_id,
                "assist_points": int(pts or 0),
                "rescue_minutes": int(mins or 0),
            }
        )
    helpers.sort(key=lambda x: (x["assist_points"], x["rescue_minutes"]), reverse=True)

    checkin_q = db.query(
        Checkin.user_id,
        func.count(Checkin.id),
        func.coalesce(func.sum(Checkin.duration_minutes), 0),
    ).filter(
        Checkin.voided_at.is_(None),
        Checkin.started_at >= week_start_utc,
        Checkin.started_at < week_end_utc,
    )
    if subject_id is not None:
        checkin_q = checkin_q.filter(Checkin.subject_id == subject_id)

    learners = []
    for uid, cnt, mins in checkin_q.group_by(Checkin.user_id).all():
        if uid not in users:
            continue
        learners.append(
            {
                "user_id": uid,
                "name": users[uid].name,
                "campus_id": users[uid].campus_id,
                "sessions_count": int(cnt or 0),
                "total_minutes": int(mins or 0),
            }
        )
    learners.sort(key=lambda x: (x["total_minutes"], x["sessions_count"]), reverse=True)

    return {
        "week_key": canonical_key,
        "limit": limit,
        "offset": offset,
        "top_helpers": helpers[offset: offset + limit],
        "top_learners": learners[offset: offset + limit],
    }
