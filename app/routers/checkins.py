from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.checkin import CheckinCreate, CheckinResponse
from app.services import checkin_service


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
):
    return checkin_service.create_checkin(db, checkin_data)


@router.get(
    "/",
    response_model=list[CheckinResponse],
)
def get_all_checkins(
    db: Session = Depends(get_db),
):
    return checkin_service.get_all_checkins(db)


@router.get(
    "/{checkin_id}",
    response_model=CheckinResponse,
)
def get_checkin(
    checkin_id: int,
    db: Session = Depends(get_db),
):
    checkin = checkin_service.get_checkin(db, checkin_id)

    if checkin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check-in not found",
        )

    return checkin


@router.put(
    "/{checkin_id}",
    response_model=CheckinResponse,
)
def update_checkin(
    checkin_id: int,
    checkin_data: CheckinCreate,
    db: Session = Depends(get_db),
):
    checkin = checkin_service.update_checkin(
        db,
        checkin_id,
        checkin_data,
    )

    if checkin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check-in not found",
        )

    return checkin


@router.delete(
    "/{checkin_id}",
    status_code=status.HTTP_200_OK,
)
def delete_checkin(
    checkin_id: int,
    db: Session = Depends(get_db),
):
    checkin = checkin_service.delete_checkin(db, checkin_id)

    if checkin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check-in not found",
        )

    return {
        "message": "Check-in deleted successfully",
        "checkin_id": checkin_id,
    }