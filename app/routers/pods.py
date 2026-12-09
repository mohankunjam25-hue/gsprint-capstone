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
)
from app.services.pod_service import (
    create_pod,
    get_pod_detail,
    join_pod,
    leave_pod,
    list_user_pods,
    transfer_ownership,
)

router = APIRouter(prefix="/pods", tags=["Study Pods"])


@router.post(
    "/",
    response_model=PodResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_study_pod(
    pod_data: PodCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new study pod and add the creator as owner."""
    return create_pod(db=db, creator=current_user, pod_data=pod_data)


@router.get("/", response_model=list[PodResponse])
def get_my_pods(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all active study pods the current user belongs to."""
    return list_user_pods(db=db, user=current_user)


@router.get("/{pod_id}", response_model=PodDetailResponse)
def get_study_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get details and active members of a study pod."""
    return get_pod_detail(db=db, user=current_user, pod_id=pod_id)


@router.post("/join", response_model=PodResponse)
def join_study_pod(
    join_data: PodJoin,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Join an active study pod using an 8-character invite code."""
    return join_pod(db=db, user=current_user, join_data=join_data)


@router.post("/{pod_id}/leave")
def leave_study_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Leave an active study pod."""
    return leave_pod(db=db, user=current_user, pod_id=pod_id)


@router.post("/{pod_id}/transfer-ownership")
def transfer_pod_ownership(
    pod_id: int,
    transfer_data: PodOwnershipTransfer,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Transfer pod ownership to another active member."""
    return transfer_ownership(
        db=db,
        current_owner=current_user,
        pod_id=pod_id,
        new_owner_id=transfer_data.new_owner_id,
    )
