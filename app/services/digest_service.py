from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.digest import WeeklyDigest
from app.models.pod import Pod
from app.models.rescue import Rescue
from app.models.rescue_credit import RescueCredit
from app.models.streak import PodStreakEvaluation
from app.models.subject import Subject
from app.models.user import User
from app.services.streak_service import StreakService

IST = ZoneInfo("Asia/Kolkata")


def normalize_week_key(week_key: str | None = None) -> tuple[str, datetime, datetime, object]:
    """Return (canonical_week_key, week_start_utc, week_end_utc, week_start_date)."""
    if not week_key:
        week_start_date = StreakService.get_week_start(datetime.now(IST))
    else:
        cleaned = week_key.strip().upper().replace("-", "")
        if "W" not in cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="week_key must look like 2026W50 or 2026-W50.",
            )
        try:
            week_start_date = datetime.strptime(f"{cleaned}-1", "%GW%V-%u").date()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid ISO week_key.",
            )

    canonical_key = week_start_date.strftime("%GW%V")
    week_start_utc, week_end_utc = StreakService.get_week_bounds_utc(week_start_date)
    return canonical_key, week_start_utc, week_end_utc, week_start_date


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_weekly_digest(
    db: Session,
    week_key: str | None = None,
    campus_id: int | None = None,
) -> WeeklyDigest:
    """Generate or replace a weekly digest for one campus or the whole organization (BR-15)."""
    canonical_key, week_start_utc, week_end_utc, week_start_date = normalize_week_key(week_key)

    campus_name = "All Campuses (Org-wide)"
    if campus_id is not None:
        campus = db.get(Campus, campus_id)
        if campus is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Campus not found.",
            )
        campus_name = campus.name

    pod_query = db.query(Pod).filter(Pod.status == "active")
    if campus_id is not None:
        pod_query = pod_query.filter(Pod.campus_id == campus_id)
    active_pods = pod_query.all()
    active_pod_ids = [p.id for p in active_pods]

    kept_streak_count = 0
    if active_pod_ids:
        evals = (
            db.query(PodStreakEvaluation)
            .filter(
                PodStreakEvaluation.pod_id.in_(active_pod_ids),
                PodStreakEvaluation.week_start == week_start_date,
            )
            .all()
        )
        if evals:
            kept_streak_count = sum(1 for e in evals if e.successful)
        else:
            kept_streak_count = sum(1 for p in active_pods if getattr(p, "current_streak", 0) > 0)

    # Filter users in campus if campus_id specified
    scoped_user_ids = None
    if campus_id is not None:
        scoped_user_ids = {
            u.id for u in db.query(User).filter(User.campus_id == campus_id).all()
        }

    checkins = db.query(Checkin).filter(Checkin.voided_at.is_(None)).all()
    total_minutes = 0
    subject_minutes: dict[int, int] = {}

    for c in checkins:
        started = _to_utc(c.started_at)
        if not (week_start_utc <= started < week_end_utc):
            continue
        if scoped_user_ids is not None and c.user_id not in scoped_user_ids:
            continue
        total_minutes += c.duration_minutes
        if c.subject_id is not None:
            subject_minutes[c.subject_id] = subject_minutes.get(c.subject_id, 0) + c.duration_minutes

    # Include completed rescue credits in total study hours & top helpers
    credits = db.query(RescueCredit).all()
    helper_points: dict[int, int] = {}
    for cr in credits:
        created = _to_utc(cr.created_at)
        if not (week_start_utc <= created < week_end_utc):
            continue
        if scoped_user_ids is not None and cr.user_id not in scoped_user_ids:
            continue
        if cr.assist_points > 0:
            helper_points[cr.user_id] = helper_points.get(cr.user_id, 0) + cr.assist_points
        else:
            total_minutes += cr.credit_minutes

    # Fallback: also count completed rescues if no RescueCredit rows had assist_points
    if not helper_points:
        rescues = db.query(Rescue).filter(
            Rescue.status == "completed",
            Rescue.week_key == canonical_key,
            Rescue.helper_id.isnot(None),
        ).all()
        for r in rescues:
            if campus_id is not None and r.pod_id not in active_pod_ids:
                continue
            helper_points[r.helper_id] = helper_points.get(r.helper_id, 0) + 1

    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    top_subjects = [
        {
            "subject_id": sid,
            "subject_name": subject_map.get(sid, f"Subject #{sid}"),
            "total_hours": round(mins / 60, 2),
        }
        for sid, mins in sorted(subject_minutes.items(), key=lambda x: x[1], reverse=True)[:3]
    ]

    helper_users = (
        {u.id: u.name for u in db.query(User).filter(User.id.in_(helper_points.keys())).all()}
        if helper_points
        else {}
    )
    top_rescue_helpers = [
        {
            "user_id": uid,
            "name": helper_users.get(uid, f"User #{uid}"),
            "assist_points": pts,
        }
        for uid, pts in sorted(helper_points.items(), key=lambda x: x[1], reverse=True)[:3]
    ]

    payload = {
        "week_key": canonical_key,
        "campus_id": campus_id,
        "campus_name": campus_name,
        "active_pods_count": len(active_pods),
        "pods_kept_streak_count": kept_streak_count,
        "total_study_hours": round(total_minutes / 60, 2),
        "top_subjects": top_subjects,
        "top_rescue_helpers": top_rescue_helpers,
    }

    # Replace existing digest for the same (week_key, campus_id) including NULL campus_id
    existing_query = db.query(WeeklyDigest).filter(WeeklyDigest.week_key == canonical_key)
    if campus_id is None:
        existing_query = existing_query.filter(WeeklyDigest.campus_id.is_(None))
    else:
        existing_query = existing_query.filter(WeeklyDigest.campus_id == campus_id)

    existing = existing_query.first()
    if existing is not None:
        existing.payload = payload
        existing.generated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        return existing

    digest = WeeklyDigest(
        week_key=canonical_key,
        campus_id=campus_id,
        payload=payload,
    )
    db.add(digest)
    db.commit()
    db.refresh(digest)
    return digest


def get_weekly_digest(
    db: Session,
    week_key: str | None = None,
    campus_id: int | None = None,
) -> WeeklyDigest:
    query = db.query(WeeklyDigest)
    if week_key:
        canonical_key, _, _, _ = normalize_week_key(week_key)
        query = query.filter(WeeklyDigest.week_key == canonical_key)
    if campus_id is not None:
        query = query.filter(WeeklyDigest.campus_id == campus_id)
    elif week_key:
        query = query.filter(WeeklyDigest.campus_id.is_(None))

    digest = query.order_by(WeeklyDigest.generated_at.desc(), WeeklyDigest.id.desc()).first()
    if digest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weekly digest not found.",
        )
    return digest
