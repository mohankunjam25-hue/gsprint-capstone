from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.pod import (
    PodCreate,
    PodDetailResponse,
    PodJoin,
    PodOwnershipTransfer,
    PodResponse,
    PodSingleDetailResponse,
)
from app.services import pod_service


router = APIRouter(
    prefix="/pods",
    tags=["Study Pods"],
)


@router.get(
    "/",
    response_model=list[PodDetailResponse],
)
def get_my_pods(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return pod_service.list_user_pods(db=db, user=current_user)


@router.post(
    "/",
    response_model=PodResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_pod(
    pod_data: PodCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new study pod and add the creator as owner."""
    return pod_service.create_pod(db=db, creator=current_user, pod_data=pod_data)


@router.get("/{pod_id}", response_model=PodSingleDetailResponse)
def get_study_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get details and active members of a study pod."""
    return pod_service.get_pod_detail(db=db, user=current_user, pod_id=pod_id)


@router.post(
    "/join",
    response_model=PodResponse,
)
def join_pod(
    join_data: PodJoin,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Join an active study pod using an 8-character invite code."""
    return pod_service.join_pod(db=db, user=current_user, join_data=join_data)


@router.post("/{pod_id}/leave")
def leave_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Leave an active study pod."""
    return pod_service.leave_pod(db=db, user=current_user, pod_id=pod_id)


@router.post("/{pod_id}/transfer-ownership")
def transfer_pod_ownership(
    pod_id: int,
    transfer_data: PodOwnershipTransfer,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Transfer pod ownership to another active member."""
    return pod_service.transfer_ownership(
        db=db,
        current_owner=current_user,
        pod_id=pod_id,
        new_owner_id=transfer_data.new_owner_id,
    )
