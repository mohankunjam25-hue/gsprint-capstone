
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.rescue import Rescue
from app.models.rescue_credit import RescueCredit
from app.models.user import User
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.subject import Subject

from app.schemas.rescue import (
    RescueCreate,
    RescueResponse,
    RescueComplete,
)

from app.dependencies.auth import get_current_user
from app.services.rescue_service import check_linear_pace


router = APIRouter(tags=["Rescues"])


# CREATE RESCUE REQUEST
@router.post(
    "/pods/{pod_id}/rescues",
    response_model=RescueResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_rescue(
    pod_id: int,
    rescue_data: RescueCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    now = datetime.now(ZoneInfo("Asia/Kolkata"))

    # Allow requests only after Wednesday 12 PM IST
    if now.weekday() < 2 or (
        now.weekday() == 2 and now.hour < 12
    ):
        raise HTTPException(
            status_code=400,
            detail="Rescue requests are allowed after Wednesday 12 PM IST",
        )

    # Check pod exists
    pod = db.query(Pod).filter(
        Pod.id == pod_id
    ).first()

    if not pod:
        raise HTTPException(
            status_code=404,
            detail="Pod not found",
        )

    # Check requester is an active pod member
    membership = db.query(PodMember).filter(
        PodMember.pod_id == pod_id,
        PodMember.user_id == current_user.id,
        PodMember.left_at.is_(None),
    ).first()

    if not membership:
        raise HTTPException(
            status_code=403,
            detail="You are not an active member of this pod",
        )

    # Check subject exists
    subject = db.query(Subject).filter(
        Subject.id == rescue_data.subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Subject not found",
        )

    # Check weekly learning pace
    pace = check_linear_pace(
        db,
        current_user.id,
        now,
    )

    if not pace["is_behind"]:
        raise HTTPException(
            status_code=400,
            detail="You are not behind the weekly learning pace",
        )

    week_key = now.strftime("%GW%V")

    # Check existing active rescue
    existing_rescue = db.query(Rescue).filter(
        Rescue.pod_id == pod_id,
        Rescue.requester_id == current_user.id,
        Rescue.week_key == week_key,
        Rescue.status == "open",
    ).first()

    if existing_rescue:
        raise HTTPException(
            status_code=409,
            detail="You already have an active rescue request this week",
        )

    new_rescue = Rescue(
        pod_id=pod_id,
        requester_id=current_user.id,
        subject_id=rescue_data.subject_id,
        topic_note=rescue_data.topic_note,
        week_key=week_key,
        status="open",
    )

    try:
        db.add(new_rescue)
        db.commit()
        db.refresh(new_rescue)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An active rescue request already exists",
        )

    return new_rescue


# COMPLETE RESCUE SESSION
@router.post(
    "/rescues/{rescue_id}/complete",
    response_model=RescueResponse,
)
def complete_rescue(
    rescue_id: int,
    complete_data: RescueComplete,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Lock rescue row to prevent simultaneous completion
    rescue = (
        db.query(Rescue)
        .filter(Rescue.id == rescue_id)
        .with_for_update()
        .first()
    )

    if not rescue:
        raise HTTPException(
            status_code=404,
            detail="Rescue request not found",
        )

    # Check rescue is still open
    if rescue.status != "open":
        raise HTTPException(
            status_code=409,
            detail="Rescue is already closed",
        )

    # Requester cannot help themselves
    if rescue.requester_id == current_user.id:
        raise HTTPException(
            status_code=409,
            detail="You cannot complete your own rescue",
        )

    # Check helper is an active member
    helper_membership = db.query(PodMember).filter(
        PodMember.pod_id == rescue.pod_id,
        PodMember.user_id == current_user.id,
        PodMember.left_at.is_(None),
    ).first()

    if not helper_membership:
        raise HTTPException(
            status_code=403,
            detail="You are not an active member of this pod",
        )

    # Check requester is still an active member
    requester_membership = db.query(PodMember).filter(
        PodMember.pod_id == rescue.pod_id,
        PodMember.user_id == rescue.requester_id,
        PodMember.left_at.is_(None),
    ).first()

    if not requester_membership:
        raise HTTPException(
            status_code=403,
            detail="Rescue requester is not an active member of this pod",
        )

    # Update rescue details
    rescue.helper_id = current_user.id
    rescue.status = "completed"
    rescue.completed_at = datetime.now(
        ZoneInfo("Asia/Kolkata")
    )
    rescue.duration_minutes = complete_data.duration_minutes

    # Requester gets progress credit
    requester_credit = RescueCredit(
        rescue_id=rescue.id,
        user_id=rescue.requester_id,
        credit_minutes=complete_data.duration_minutes,
        assist_points=0,
    )

    helper_credit = RescueCredit(
        rescue_id=rescue.id,
        user_id=current_user.id,
        credit_minutes=complete_data.duration_minutes,
        assist_points=1,
    )

    db.add_all([
        requester_credit,
        helper_credit,
    ])

    # Save rescue and both credits together
    db.commit()
    db.refresh(rescue)

    return rescue