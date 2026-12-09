from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.pledge import PledgeCreate, PledgeResponse, PledgeUpdate
from app.services.pledge_service import (
    create_pledge,
    get_my_pledge,
    list_pod_pledges,
    update_pledge,
)

router = APIRouter(prefix="/pods/{pod_id}/pledges", tags=["Weekly Pledges"])


@router.post(
    "/",
    response_model=PledgeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_weekly_pledge(
    pod_id: int,
    pledge_data: PledgeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a weekly pledge for the current week (with midweek prorating)."""
    return create_pledge(
        db=db,
        user=current_user,
        pod_id=pod_id,
        pledge_data=pledge_data,
    )


@router.get("/me", response_model=PledgeResponse)
def get_my_weekly_pledge(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the current user's weekly pledge and completion progress."""
    return get_my_pledge(db=db, user=current_user, pod_id=pod_id)


@router.put("/me", response_model=PledgeResponse)
def update_my_weekly_pledge(
    pod_id: int,
    pledge_data: PledgeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update the current user's weekly pledge (lowering blocked after first check-in)."""
    return update_pledge(
        db=db,
        user=current_user,
        pod_id=pod_id,
        pledge_data=pledge_data,
    )


@router.get("/", response_model=list[PledgeResponse])
def get_pod_weekly_pledges(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all members' weekly pledges in this pod for the current week."""
    return list_pod_pledges(db=db, user=current_user, pod_id=pod_id)
