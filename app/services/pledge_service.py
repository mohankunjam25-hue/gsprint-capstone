import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.pledge import WeeklyPledge
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue_credit import RescueCredit
from app.models.user import User
from app.schemas.pledge import PledgeCreate, PledgeUpdate

IST = ZoneInfo("Asia/Kolkata")


def get_current_week_window(
    now_ist: datetime | None = None,
) -> tuple[str, datetime, datetime, datetime]:
    """Return (week_key, week_start_utc, week_end_utc, now_ist) for IST week (Mon-Sun)."""
    if now_ist is None:
        now_ist = datetime.now(IST)
    elif now_ist.tzinfo is None:
        now_ist = now_ist.replace(tzinfo=IST)
    else:
        now_ist = now_ist.astimezone(IST)

    week_key = now_ist.strftime("%GW%V")
    week_start_ist = (now_ist - timedelta(days=now_ist.weekday())).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    week_end_ist = week_start_ist + timedelta(days=7)
    return (
        week_key,
        week_start_ist.astimezone(timezone.utc),
        week_end_ist.astimezone(timezone.utc),
        now_ist,
    )


def calculate_prorated_targets(
    target_sessions: int,
    target_minutes: int,
    now_ist: datetime,
) -> tuple[int, int, bool]:
    """Scale weekly session & minute targets by remaining days (ceil, min 1 session & 30 min)."""
    weekday = now_ist.weekday()  # 0=Mon .. 6=Sun
    if weekday == 0:
        return target_sessions, target_minutes, False
    days_remaining = 7 - weekday
    effective_sessions = max(1, math.ceil(target_sessions * days_remaining / 7))
    effective_minutes = max(30, math.ceil(target_minutes * days_remaining / 7))
    return effective_sessions, effective_minutes, True


def calculate_prorated_minutes(target_minutes: int, now_ist: datetime) -> tuple[int, bool]:
    """Prorate target_minutes based on remaining days in the IST week."""
    _, effective_minutes, is_prorated = calculate_prorated_targets(5, target_minutes, now_ist)
    return effective_minutes, is_prorated


def _ensure_active_pod_member(db: Session, pod_id: int, user_id: int) -> Pod:
    pod = db.get(Pod, pod_id)
    if pod is None or pod.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found.",
        )

    membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == user_id,
            PodMember.left_at.is_(None),
        )
        .first()
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an active member of this pod.",
        )
    return pod


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_member_weekly_progress(
    db: Session,
    user_id: int,
    week_start_utc: datetime,
    week_end_utc: datetime,
) -> tuple[int, int]:
    """Return (logged_sessions, logged_minutes) in [week_start_utc, week_end_utc) including rescue credits."""
    sessions = 0
    minutes = 0

    checkins = (
        db.query(Checkin)
        .filter(
            Checkin.user_id == user_id,
            Checkin.voided_at.is_(None),
        )
        .all()
    )
    for checkin in checkins:
        started = _normalize_utc(checkin.started_at)
        if week_start_utc <= started < week_end_utc:
            sessions += 1
            minutes += checkin.duration_minutes

    credits = (
        db.query(RescueCredit)
        .filter(RescueCredit.user_id == user_id)
        .all()
    )
    for credit in credits:
        created = _normalize_utc(credit.created_at)
        if week_start_utc <= created < week_end_utc:
            sessions += 1
            minutes += credit.credit_minutes

    return sessions, minutes


def _serialize_pledge(
    db: Session,
    pledge: WeeklyPledge,
    week_start_utc: datetime,
    week_end_utc: datetime,
) -> dict:
    logged_sessions, logged_minutes = get_member_weekly_progress(
        db,
        pledge.user_id,
        week_start_utc,
        week_end_utc,
    )
    met_pledge = (
        logged_sessions >= pledge.effective_target_sessions
        and logged_minutes >= pledge.effective_target_minutes
    )
    return {
        "id": pledge.id,
        "pod_id": pledge.pod_id,
        "user_id": pledge.user_id,
        "week_key": pledge.week_key,
        "target_sessions": pledge.target_sessions,
        "effective_target_sessions": pledge.effective_target_sessions,
        "target_minutes": pledge.target_minutes,
        "effective_target_minutes": pledge.effective_target_minutes,
        "is_prorated": pledge.is_prorated,
        "is_locked": pledge.is_locked,
        "logged_sessions": logged_sessions,
        "logged_minutes": logged_minutes,
        "met_pledge": met_pledge,
        "created_at": pledge.created_at,
        "updated_at": pledge.updated_at,
    }


def create_pledge(
    db: Session,
    user: User,
    pod_id: int,
    pledge_data: PledgeCreate,
    now_ist: datetime | None = None,
) -> dict:
    """Create a weekly study pledge for the user in a pod with midweek prorating."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, week_end_utc, current_ist = get_current_week_window(now_ist)

    existing = (
        db.query(WeeklyPledge)
        .filter(
            WeeklyPledge.pod_id == pod_id,
            WeeklyPledge.user_id == user.id,
            WeeklyPledge.week_key == week_key,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Weekly pledge already exists for this week.",
        )

    effective_sessions, effective_minutes, is_prorated = calculate_prorated_targets(
        pledge_data.target_sessions,
        pledge_data.target_minutes,
        current_ist,
    )
    logged_sessions, _ = get_member_weekly_progress(db, user.id, week_start_utc, week_end_utc)
    locked = logged_sessions > 0

    pledge = WeeklyPledge(
        pod_id=pod_id,
        user_id=user.id,
        week_key=week_key,
        target_sessions=pledge_data.target_sessions,
        effective_target_sessions=effective_sessions,
        target_minutes=pledge_data.target_minutes,
        effective_target_minutes=effective_minutes,
        is_prorated=is_prorated,
        is_locked=locked,
    )

    try:
        db.add(pledge)
        db.commit()
        db.refresh(pledge)
        return _serialize_pledge(db, pledge, week_start_utc, week_end_utc)
    except Exception:
        db.rollback()
        raise


def update_pledge(
    db: Session,
    user: User,
    pod_id: int,
    pledge_data: PledgeUpdate,
    now_ist: datetime | None = None,
) -> dict:
    """Update the user's current-week pledge; disallow lowering after logging a check-in (409)."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, week_end_utc, current_ist = get_current_week_window(now_ist)

    pledge = (
        db.query(WeeklyPledge)
        .filter(
            WeeklyPledge.pod_id == pod_id,
            WeeklyPledge.user_id == user.id,
            WeeklyPledge.week_key == week_key,
        )
        .first()
    )
    if pledge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weekly pledge not found for this week.",
        )

    new_sessions = (
        pledge_data.target_sessions
        if pledge_data.target_sessions is not None
        else pledge.target_sessions
    )
    logged_sessions, _ = get_member_weekly_progress(db, user.id, week_start_utc, week_end_utc)
    has_logged = pledge.is_locked or logged_sessions > 0

    if has_logged:
        if not pledge.is_locked:
            pledge.is_locked = True
            db.commit()
        if (
            pledge_data.target_minutes < pledge.target_minutes
            or new_sessions < pledge.target_sessions
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Pledge cannot be lowered after logging a check-in this week.",
            )

    effective_sessions, effective_minutes, is_prorated = calculate_prorated_targets(
        new_sessions,
        pledge_data.target_minutes,
        current_ist,
    )
    pledge.target_sessions = new_sessions
    pledge.effective_target_sessions = effective_sessions
    pledge.target_minutes = pledge_data.target_minutes
    pledge.effective_target_minutes = effective_minutes
    pledge.is_prorated = is_prorated
    pledge.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(pledge)
        return _serialize_pledge(db, pledge, week_start_utc, week_end_utc)
    except Exception:
        db.rollback()
        raise


def get_my_pledge(
    db: Session,
    user: User,
    pod_id: int,
    now_ist: datetime | None = None,
) -> dict:
    """Fetch the authenticated user's pledge and progress for the current week."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, week_end_utc, _ = get_current_week_window(now_ist)

    pledge = (
        db.query(WeeklyPledge)
        .filter(
            WeeklyPledge.pod_id == pod_id,
            WeeklyPledge.user_id == user.id,
            WeeklyPledge.week_key == week_key,
        )
        .first()
    )
    if pledge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weekly pledge not found for this week.",
        )

    logged_sessions, _ = get_member_weekly_progress(db, user.id, week_start_utc, week_end_utc)
    if not pledge.is_locked and logged_sessions > 0:
        pledge.is_locked = True
        db.commit()
        db.refresh(pledge)

    return _serialize_pledge(db, pledge, week_start_utc, week_end_utc)


def list_pod_pledges(
    db: Session,
    user: User,
    pod_id: int,
    now_ist: datetime | None = None,
) -> list[dict]:
    """List all current-week pledges for a pod (visible to active pod members)."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, week_end_utc, _ = get_current_week_window(now_ist)

    pledges = (
        db.query(WeeklyPledge)
        .filter(
            WeeklyPledge.pod_id == pod_id,
            WeeklyPledge.week_key == week_key,
        )
        .all()
    )
    return [_serialize_pledge(db, p, week_start_utc, week_end_utc) for p in pledges]
