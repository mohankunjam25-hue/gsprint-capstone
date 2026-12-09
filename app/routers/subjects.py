
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.subject import Subject
from app.schemas.subject import (
    SubjectCreate,
    SubjectResponse,
    SubjectUpdate,
)
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import require_role

router = APIRouter(
    prefix="/subjects",
    tags=["Subject Management"]
)


def _make_slug(name: str) -> str:
    return "-".join(name.strip().lower().split())


# 1. Create Subject (Admin / Org Admin only)
@router.post(
    "/",
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED
)
def create_subject(
    subject_data: SubjectCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    existing_subject = db.query(Subject).filter(
        Subject.name == subject_data.name
    ).first()

    if existing_subject:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Subject already exists"
        )

    slug = subject_data.slug or _make_slug(subject_data.name)
    new_subject = Subject(
        name=subject_data.name,
        slug=slug,
        description=subject_data.description,
        is_active=True,
    )

    db.add(new_subject)
    db.commit()
    db.refresh(new_subject)

    return new_subject


# 2. Get All Subjects (Authenticated users)
@router.get("/", response_model=list[SubjectResponse])
def get_all_subjects(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    return db.query(Subject).all()


# 3. Get Subject by ID (Authenticated users)
@router.get("/{subject_id}", response_model=SubjectResponse)
def get_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found"
        )

    return subject


# 4. Update Subject (Admin / Org Admin only)
@router.put("/{subject_id}", response_model=SubjectResponse)
@router.patch("/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: int,
    subject_data: SubjectUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found"
        )

    if subject_data.name is not None:
        subject.name = subject_data.name

    if subject_data.description is not None:
        subject.description = subject_data.description

    if subject_data.is_active is not None:
        subject.is_active = subject_data.is_active

    db.commit()
    db.refresh(subject)

    return subject


# 5. Delete Subject (Admin only)
@router.delete("/{subject_id}")
def delete_subject(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin"))
):
    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subject not found"
        )

    db.delete(subject)
    db.commit()

    return {"message": "Subject deleted successfully"}
