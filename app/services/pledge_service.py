from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.pledge import WeeklyPledge
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.user import User
from app.schemas.pledge import PledgeCreate, PledgeUpdate

IST = ZoneInfo("Asia/Kolkata")


def get_current_week_window(now_ist: datetime | None = None) -> tuple[str, datetime, datetime]:
    """Return (week_key, week_start_utc, now_ist) for the current IST week (Mon-Sun)."""
    if now_ist is None:
        now_ist = datetime.now(IST)
    week_key = now_ist.strftime("%GW%V")
    week_start_ist = (now_ist - timedelta(days=now_ist.weekday())).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    return week_key, week_start_ist.astimezone(timezone.utc), now_ist


def calculate_prorated_minutes(target_minutes: int, now_ist: datetime) -> tuple[int, bool]:
    """Prorate target_minutes based on remaining days in the IST week."""
    weekday = now_ist.weekday()  # 0=Mon .. 6=Sun
    if weekday == 0:
        return target_minutes, False
    days_remaining = 7 - weekday
    effective = max(1, round(target_minutes * days_remaining / 7))
    return effective, True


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


def _has_active_checkin_this_week(
    db: Session,
    user_id: int,
    week_start_utc: datetime,
) -> bool:
    checkins = (
        db.query(Checkin)
        .filter(
            Checkin.user_id == user_id,
            Checkin.voided_at.is_(None),
        )
        .all()
    )
    for checkin in checkins:
        started = checkin.started_at
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if started >= week_start_utc:
            return True
    return False


def create_pledge(
    db: Session,
    user: User,
    pod_id: int,
    pledge_data: PledgeCreate,
    now_ist: datetime | None = None,
) -> WeeklyPledge:
    """Create a weekly study pledge for the user in a pod with midweek prorating."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, current_ist = get_current_week_window(now_ist)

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

    effective_minutes, is_prorated = calculate_prorated_minutes(
        pledge_data.target_minutes,
        current_ist,
    )
    locked = _has_active_checkin_this_week(db, user.id, week_start_utc)

    pledge = WeeklyPledge(
        pod_id=pod_id,
        user_id=user.id,
        week_key=week_key,
        target_minutes=pledge_data.target_minutes,
        effective_target_minutes=effective_minutes,
        is_prorated=is_prorated,
        is_locked=locked,
    )

    try:
        db.add(pledge)
        db.commit()
        db.refresh(pledge)
        return pledge
    except Exception:
        db.rollback()
        raise


def update_pledge(
    db: Session,
    user: User,
    pod_id: int,
    pledge_data: PledgeUpdate,
    now_ist: datetime | None = None,
) -> WeeklyPledge:
    """Update the user's current-week pledge unless locked by a check-in."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, current_ist = get_current_week_window(now_ist)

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

    if pledge.is_locked or _has_active_checkin_this_week(db, user.id, week_start_utc):
        if not pledge.is_locked:
            pledge.is_locked = True
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pledge is locked after your first check-in this week.",
        )

    effective_minutes, is_prorated = calculate_prorated_minutes(
        pledge_data.target_minutes,
        current_ist,
    )
    pledge.target_minutes = pledge_data.target_minutes
    pledge.effective_target_minutes = effective_minutes
    pledge.is_prorated = is_prorated
    pledge.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(pledge)
        return pledge
    except Exception:
        db.rollback()
        raise


def get_my_pledge(
    db: Session,
    user: User,
    pod_id: int,
    now_ist: datetime | None = None,
) -> WeeklyPledge:
    """Fetch the authenticated user's pledge for the current week."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, week_start_utc, _ = get_current_week_window(now_ist)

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

    if not pledge.is_locked and _has_active_checkin_this_week(db, user.id, week_start_utc):
        pledge.is_locked = True
        db.commit()
        db.refresh(pledge)

    return pledge


def list_pod_pledges(
    db: Session,
    user: User,
    pod_id: int,
    now_ist: datetime | None = None,
) -> list[WeeklyPledge]:
    """List all current-week pledges for a pod (visible to active pod members)."""
    _ensure_active_pod_member(db, pod_id, user.id)
    week_key, _, _ = get_current_week_window(now_ist)

    return (
        db.query(WeeklyPledge)
        .filter(
            WeeklyPledge.pod_id == pod_id,
            WeeklyPledge.week_key == week_key,
        )
        .all()
    )
