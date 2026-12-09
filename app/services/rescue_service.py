from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.rescue_credit import RescueCredit

WEEKLY_TARGET_MINUTES = 600


def check_linear_pace(
    db: Session,
    user_id: int,
    now: datetime | None = None
):
    if now is None:
        now = datetime.now(ZoneInfo("Asia/Kolkata"))

    week_start = (
        now.replace(hour=0, minute=0, second=0, microsecond=0)
        - timedelta(days=now.weekday())
    )

    week_end = week_start + timedelta(days=7)


    actual_minutes = (
        db.query(func.coalesce(func.sum(Checkin.duration_minutes), 0))
        .filter(
            Checkin.user_id == user_id,
            Checkin.started_at >= week_start,
            Checkin.started_at < week_end,
            Checkin.voided_at.is_(None),
        )
        .scalar()
    )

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

    expected_minutes = WEEKLY_TARGET_MINUTES * elapsed_ratio

    is_behind = actual_minutes < expected_minutes

    return {
        "is_behind": is_behind,
        "actual_minutes": actual_minutes,
        "expected_minutes": round(expected_minutes, 2),
        "weekly_target_minutes": WEEKLY_TARGET_MINUTES,
    }
