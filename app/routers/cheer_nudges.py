from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select, exists
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.checkin import Checkin
from app.models.checkin_reaction import CheckinReaction
from app.models.pod_member import PodMember


router = APIRouter(
    prefix="/cheer-nudges",
    tags=["Cheer Nudges"],
)


@router.get("/")
def get_cheer_nudges(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    my_pod_ids = select(PodMember.pod_id).where(
        PodMember.user_id == current_user.id,
        PodMember.left_at.is_(None),
    )

    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)

    has_reaction = exists().where(
        CheckinReaction.checkin_id == Checkin.id
    )

    query = (
        select(Checkin)
        .join(PodMember, PodMember.user_id == Checkin.user_id)
        .where(
            PodMember.pod_id.in_(my_pod_ids),
            PodMember.left_at.is_(None),
            Checkin.user_id != current_user.id,
            Checkin.voided_at.is_(None),
            Checkin.ended_at <= cutoff,
            ~has_reaction,
        )
        .distinct()
        .order_by(Checkin.ended_at.desc())
    )

    checkins = db.scalars(query).all()

    return [
        {
            "checkin_id": checkin.id,
            "user_id": checkin.user_id,
            "topic_note": checkin.topic_note,
            "duration_minutes": checkin.duration_minutes,
            "ended_at": checkin.ended_at,
            "message": "Send some encouragement!",
        }
        for checkin in checkins
    ]
