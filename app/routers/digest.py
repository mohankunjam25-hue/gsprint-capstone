from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import require_role
from app.services.digest_service import generate_weekly_digest, get_weekly_digest

router = APIRouter(prefix="/digest", tags=["Weekly Digest"])


class DigestGenerateRequest(BaseModel):
    week_key: str | None = None
    campus_id: int | None = None


class DigestResponse(BaseModel):
    id: int
    week_key: str
    campus_id: int | None = None
    payload: dict
    generated_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.post("/generate", response_model=DigestResponse)
def generate_digest_endpoint(
    body: DigestGenerateRequest = DigestGenerateRequest(),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("admin", "org_admin")),
):
    """Generate or replace the weekly digest for a campus or the whole organization."""
    return generate_weekly_digest(
        db=db,
        week_key=body.week_key,
        campus_id=body.campus_id,
    )


@router.get("/", response_model=DigestResponse)
def fetch_digest_endpoint(
    week_key: str | None = Query(default=None),
    campus_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Fetch a generated weekly digest by week_key and campus_id, or the latest."""
    return get_weekly_digest(db=db, week_key=week_key, campus_id=campus_id)
