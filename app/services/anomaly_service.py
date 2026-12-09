from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.anomaly_flag import AnomalyFlag


IST = ZoneInfo("Asia/Kolkata")


def add_anomaly_flag(db: Session, checkin: Checkin, reason: str):
    existing = db.scalar(
        select(AnomalyFlag).where(
            AnomalyFlag.checkin_id == checkin.id,
            AnomalyFlag.reason == reason,
        )
    )

    if existing:
        return

    db.add(
        AnomalyFlag(
            checkin_id=checkin.id,
            user_id=checkin.user_id,
            reason=reason,
            status="open",
        )
    )


def detect_checkin_anomalies(db: Session, checkin: Checkin):
    local_time = checkin.started_at

    if local_time.tzinfo is None:
        local_time = local_time.replace(tzinfo=timezone.utc)

    local_time = local_time.astimezone(IST)

    # Rule 1: Three consecutive 240-minute check-ins on the same IST day
    day_start = datetime.combine(local_time.date(), time.min, tzinfo=IST)
    day_end = day_start + timedelta(days=1)

    day_checkins = db.scalars(
        select(Checkin)
        .where(
            Checkin.user_id == checkin.user_id,
            Checkin.voided_at.is_(None),
            Checkin.started_at >= day_start.astimezone(timezone.utc),
            Checkin.started_at < day_end.astimezone(timezone.utc),
        )
        .order_by(Checkin.started_at.asc())
    ).all()

    for index in range(len(day_checkins) - 2):
        group = day_checkins[index:index + 3]

        if (
            any(item.id == checkin.id for item in group)
            and all(item.duration_minutes == 240 for item in group)
        ):
            add_anomaly_flag(
                db,
                checkin,
                "three_240_minute_checkins_same_ist_day",
            )
            break

    # Rule 2: Exact duplicate topic note in the same IST week
    week_start_date = local_time.date() - timedelta(
        days=local_time.weekday()
    )

    week_start = datetime.combine(
        week_start_date, time.min, tzinfo=IST
    )
    week_end = week_start + timedelta(days=7)

    duplicate = db.scalar(
        select(Checkin.id).where(
            Checkin.user_id == checkin.user_id,
            Checkin.id != checkin.id,
            Checkin.voided_at.is_(None),
            Checkin.topic_note == checkin.topic_note,
            Checkin.started_at >= week_start.astimezone(timezone.utc),
            Checkin.started_at < week_end.astimezone(timezone.utc),
        ).limit(1)
    )

    if duplicate:
        add_anomaly_flag(
            db,
            checkin,
            "duplicate_topic_note_same_ist_week",
        )

    db.flush()
