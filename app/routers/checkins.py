
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.checkin import CheckinCreate, CheckinResponse
from app.services.checkin_service import CheckinService

# अपनी shared authentication dependency के अनुसार import path adjust करें
from app.dependencies.auth import get_current_user


router = APIRouter(
    prefix="/checkins",
    tags=["Check-ins"],
)


@router.post(
    "/",
    response_model=CheckinResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_checkin(
    checkin_data: CheckinCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        return CheckinService.create_checkin(
            db=db,
            user_id=current_user.id,
            checkin_data=checkin_data,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


@router.patch(
    "/{checkin_id}/void",
    response_model=CheckinResponse,
)
def void_checkin(
    checkin_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        return CheckinService.void_checkin(
            db=db,
            user_id=current_user.id,
            checkin_id=checkin_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )
