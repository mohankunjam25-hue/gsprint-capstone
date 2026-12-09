
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.pledge import WeeklyPledge
from app.services.pledge_service import get_member_weekly_progress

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

    target_minutes = WEEKLY_TARGET_MINUTES

    if pod_id is not None:
        pledge = (
            db.query(WeeklyPledge)
            .filter(
                WeeklyPledge.pod_id == pod_id,
                WeeklyPledge.user_id == user_id,
                WeeklyPledge.week_key == week_key,
            )
            .first()
        )

        if pledge is not None:
            target_minutes = pledge.effective_target_minutes

    _, actual_minutes = get_member_weekly_progress(
        db,
        user_id,
        week_start_ist.astimezone(timezone.utc),
        week_end_ist.astimezone(timezone.utc),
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



