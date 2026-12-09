
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.campus import Campus
from app.schemas.campus import (
    CampusCreate,
    CampusResponse,
    CampusUpdate,
)
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import require_role


router = APIRouter(
    prefix="/campuses",
    tags=["Campus Management"]
)


# 1. Create Campus (Admin only)
@router.post(
    "/",
    response_model=CampusResponse,
    status_code=status.HTTP_201_CREATED
)
def create_campus(
    campus_data: CampusCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    existing_campus = db.query(Campus).filter(
        Campus.name == campus_data.name
    ).first()

    if existing_campus:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Campus already exists"
        )

    new_campus = Campus(
        name=campus_data.name,
        location=campus_data.location
    )

    db.add(new_campus)
    db.commit()
    db.refresh(new_campus)

    return new_campus


# 2. Get All Campuses (Authenticated users)
@router.get("/", response_model=list[CampusResponse])
def get_all_campuses(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    return db.query(Campus).all()


# 3. Get Campus by ID (Authenticated users)
@router.get("/{campus_id}", response_model=CampusResponse)
def get_campus(
    campus_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    campus = db.query(Campus).filter(
        Campus.id == campus_id
    ).first()

    if not campus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus not found"
        )

    return campus


# 4. Update Campus (Admin only)
@router.put("/{campus_id}", response_model=CampusResponse)
def update_campus(
    campus_id: int,
    campus_data: CampusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    campus = db.query(Campus).filter(
        Campus.id == campus_id
    ).first()

    if not campus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus not found"
        )

    if campus_data.name is not None:
        campus.name = campus_data.name

    if campus_data.location is not None:
        campus.location = campus_data.location

    db.commit()
    db.refresh(campus)

    return campus


# 5. Delete Campus (Admin only)
@router.delete("/{campus_id}")
def delete_campus(
    campus_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    campus = db.query(Campus).filter(
        Campus.id == campus_id
    ).first()

    if not campus:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus not found"
        )

    db.delete(campus)
    db.commit()

    return {"message": "Campus deleted successfully"}
