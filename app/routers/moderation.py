
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.anomaly_flag import AnomalyFlag
from app.models.checkin import Checkin
from app.models.user import User


router = APIRouter(
    prefix="/moderation",
    tags=["Moderation"],
)


def check_admin_access(current_user, checkin_owner):
    if current_user.role in ("admin", "org_admin"):
        return

    if current_user.role == "campus_admin":
        if (
            current_user.campus_id is not None
            and current_user.campus_id == checkin_owner.campus_id
        ):
            return

        raise HTTPException(
            status_code=403,
            detail="You cannot moderate another campus.",
        )

    raise HTTPException(
        status_code=403,
        detail="Admin permission required.",
    )


@router.get("/flags")
def get_anomaly_flags(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if current_user.role not in (
        "admin", "org_admin", "campus_admin"
    ):
        raise HTTPException(
            status_code=403,
            detail="Admin permission required.",
        )

    query = (
        select(AnomalyFlag, Checkin, User)
        .join(
            Checkin,
            Checkin.id == AnomalyFlag.checkin_id,
        )
        .join(
            User,
            User.id == Checkin.user_id,
        )
        .where(AnomalyFlag.status == "open")
        .order_by(AnomalyFlag.created_at.desc())
    )

    results = db.execute(query).all()

    response = []

    for flag, checkin, owner in results:
        try:
            check_admin_access(current_user, owner)
        except HTTPException:
            continue

        response.append({
            "flag_id": flag.id,
            "checkin_id": checkin.id,
            "student_id": owner.id,
            "student_name": owner.name,
            "campus_id": owner.campus_id,
            "reason": flag.reason,
            "status": flag.status,
            "topic_note": checkin.topic_note,
            "duration_minutes": checkin.duration_minutes,
            "created_at": flag.created_at,
        })

    return response


@router.patch("/flags/{flag_id}")
def resolve_anomaly_flag(
    flag_id: int,
    resolution: str = Body(..., embed=True),
    note: str | None = Body(default=None, embed=True),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if resolution not in ("dismiss", "invalidate"):
        raise HTTPException(
            status_code=400,
            detail="Resolution must be dismiss or invalidate.",
        )

    flag = db.get(AnomalyFlag, flag_id)

    if not flag:
        raise HTTPException(
            status_code=404,
            detail="Flag not found.",
        )

    if flag.status != "open":
        raise HTTPException(
            status_code=409,
            detail="This flag has already been resolved.",
        )

    checkin = db.get(Checkin, flag.checkin_id)
    owner = db.get(User, flag.user_id)

    if not checkin or not owner:
        raise HTTPException(
            status_code=404,
            detail="Check-in or user not found.",
        )

    check_admin_access(current_user, owner)

    if resolution == "invalidate":
        checkin.voided_at = datetime.now(timezone.utc)
        flag.status = "invalidated"
    else:
        flag.status = "dismissed"

    flag.reviewed_by = current_user.id
    flag.reviewed_at = datetime.now(timezone.utc)
    flag.resolution_note = note

    db.commit()
    db.refresh(flag)

    return {
        "message": "Flag resolved successfully.",
        "flag_id": flag.id,
        "status": flag.status,
        "checkin_id": checkin.id,
    }
