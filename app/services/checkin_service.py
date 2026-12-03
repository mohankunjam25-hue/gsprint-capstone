from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.schemas.checkin import CheckinCreate


def create_checkin(db: Session, checkin_data: CheckinCreate):
    duration = int(
        (checkin_data.ended_at - checkin_data.started_at).total_seconds() // 60
    )

    checkin = Checkin(
        user_id=1,  # Temporary: authentication is not implemented yet
        started_at=checkin_data.started_at,
        ended_at=checkin_data.ended_at,
        duration_minutes=duration,
        topic_note=checkin_data.topic_note,
    )

    db.add(checkin)
    db.commit()
    db.refresh(checkin)

    return checkin


def get_checkin(db: Session, checkin_id: int):
    return (
        db.query(Checkin)
        .filter(Checkin.id == checkin_id)
        .first()
    )


def get_all_checkins(db: Session):
    return (
        db.query(Checkin)
        .order_by(Checkin.created_at.desc())
        .all()
    )


def update_checkin(
    db: Session,
    checkin_id: int,
    checkin_data: CheckinCreate,
):
    checkin = get_checkin(db, checkin_id)

    if checkin is None:
        return None

    duration = int(
        (checkin_data.ended_at - checkin_data.started_at).total_seconds() // 60
    )

    checkin.started_at = checkin_data.started_at
    checkin.ended_at = checkin_data.ended_at
    checkin.duration_minutes = duration
    checkin.topic_note = checkin_data.topic_note

    db.commit()
    db.refresh(checkin)

    return checkin


def delete_checkin(db: Session, checkin_id: int):
    checkin = get_checkin(db, checkin_id)

    if checkin is None:
        return None

    db.delete(checkin)
    db.commit()

    return checkin
