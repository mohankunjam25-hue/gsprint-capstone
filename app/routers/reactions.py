from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.checkin import Checkin
from app.models.checkin_reaction import CheckinReaction
from app.dependencies.auth import get_current_user

router = APIRouter(tags=["Check-in Reactions"])


@router.post("/checkins/{checkin_id}/reaction")
def toggle_reaction(
    checkin_id: int,
    reaction: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    allowed_reactions = ["clap", "fire", "muscle", "star"]

    if reaction not in allowed_reactions:
        raise HTTPException(
            status_code=400,
            detail="Invalid reaction"
        )

    checkin = db.query(Checkin).filter(
        Checkin.id == checkin_id
    ).first()

    if not checkin:
        raise HTTPException(
            status_code=404,
            detail="Check-in not found"
        )

    if checkin.voided_at is not None:
        raise HTTPException(
            status_code=409,
            detail="Cannot react to a voided check-in"
        )

    existing = db.query(CheckinReaction).filter(
        CheckinReaction.checkin_id == checkin_id,
        CheckinReaction.user_id == current_user.id
    ).first()

    if existing:
        if existing.reaction == reaction:
            db.delete(existing)
            db.commit()
            return {"message": "Reaction removed"}

        existing.reaction = reaction
        db.commit()
        return {"message": "Reaction updated"}

    new_reaction = CheckinReaction(
        checkin_id=checkin_id,
        user_id=current_user.id,
        reaction=reaction
    )

    db.add(new_reaction)
    db.commit()

    return {"message": "Reaction added"}
