from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.rescue import Rescue
from app.models.user import User
from app.models.pod_member import PodMember
from app.schemas.rescue import ( RescueCreate,RescueResponse, RescueComplete)
from app.dependencies.auth import get_current_user
from app.services.rescue_service import check_linear_pace
from app.schemas.rescue import RescueCreate, RescueResponse
from app.dependencies.auth import get_current_user


router = APIRouter(tags=["Rescues"])


@router.post(
    "/pods/{pod_id}/rescues",
    response_model=RescueResponse,
    status_code=status.HTTP_201_CREATED
)
def create_rescue(
    pod_id: int,
    rescue_data: RescueCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    now = datetime.now(ZoneInfo("Asia/Kolkata"))

    if now.weekday() < 2 or (
        now.weekday() == 2 and now.hour < 12
    ):
        raise HTTPException(
            status_code=400,
            detail="Rescue requests are allowed after Wednesday 12 PM IST"
        )

    week_key = now.strftime("%GW%V")

    existing_rescue = db.query(Rescue).filter(
        Rescue.pod_id == pod_id,
        Rescue.requester_id == current_user.id,
        Rescue.week_key == week_key,
        Rescue.status == "open"
    ).first()

    if existing_rescue:
        raise HTTPException(
            status_code=409,
            detail="You already have an active rescue request this week"
        )

    new_rescue = Rescue(
        pod_id=pod_id,
        requester_id=current_user.id,
        subject_id=rescue_data.subject_id,
        topic_note=rescue_data.topic_note,
        week_key=week_key,
        status="open"
    )

    try:
        db.add(new_rescue)
        db.commit()
        db.refresh(new_rescue)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An active rescue request already exists"
        )

    return new_rescue


@router.post(
    "/rescues/{rescue_id}/complete",
    response_model=RescueResponse
)
def complete_rescue(
    rescue_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    rescue = db.query(Rescue).filter(
        Rescue.id == rescue_id
    ).first()

    if not rescue:
        raise HTTPException(
            status_code=404,
            detail="Rescue request not found"
        )

    if rescue.status != "open":
        raise HTTPException(
            status_code=409,
            detail="Rescue is already closed"
        )

    if rescue.requester_id == current_user.id:
        raise HTTPException(
            status_code=409,
            detail="You cannot complete your own rescue"
        )

    rescue.helper_id = current_user.id
    rescue.status = "completed"
    rescue.completed_at = datetime.now(ZoneInfo("Asia/Kolkata"))

    db.commit()
    db.refresh(rescue)

    return rescue
