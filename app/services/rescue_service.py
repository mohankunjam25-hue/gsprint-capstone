from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.rescue_credit import RescueCredit

WEEKLY_TARGET_MINUTES = 600


def check_linear_pace(
    db: Session,
    user_id: int,
    now: datetime | None = None,
    pod_id: int | None = None,
) -> dict:
    ist = ZoneInfo("Asia/Kolkata")
    if now is None:
        now = datetime.now(ist)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=ist)
    else:
        now = now.astimezone(ist)

    week_key = now.strftime("%GW%V")
    week_start_ist = (
        now.replace(hour=0, minute=0, second=0, microsecond=0)
        - timedelta(days=now.weekday())
    )
    week_end_ist = week_start_ist + timedelta(days=7)

    week_end = week_start + timedelta(days=7)


    actual_minutes = (
        db.query(func.coalesce(func.sum(Checkin.duration_minutes), 0))
        .filter(
            Checkin.user_id == user_id,
            Checkin.started_at >= week_start,
            Checkin.started_at < week_end,
            Checkin.voided_at.is_(None),
        )
        if pledge is not None:
            target_minutes = pledge.effective_target_minutes

    rescue_minutes = (
        db.query(func.coalesce(func.sum(RescueCredit.credit_minutes), 0))
        .filter(
            RescueCredit.user_id == user_id,
            RescueCredit.created_at >= week_start,
            RescueCredit.created_at < week_end,
        )
        .scalar()
    )

    actual_minutes += rescue_minutes



    elapsed_seconds = (now - week_start).total_seconds()
    total_week_seconds = 7 * 24 * 60 * 60

    elapsed_ratio = min(
        max(elapsed_seconds / total_week_seconds, 0),
        1
    )

    elapsed_seconds = (now - week_start_ist).total_seconds()
    total_week_seconds = 7 * 24 * 60 * 60

    elapsed_ratio = min(max(elapsed_seconds / total_week_seconds, 0), 1)
    expected_minutes = target_minutes * elapsed_ratio
    is_behind = actual_minutes < expected_minutes

    return {
        "is_behind": is_behind,
        "actual_minutes": actual_minutes,
        "expected_minutes": round(expected_minutes, 2),
        "weekly_target_minutes": target_minutes,
    }
