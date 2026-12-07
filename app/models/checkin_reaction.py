
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CheckinReaction(Base):
    __tablename__ = "checkin_reactions"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    checkin_id: Mapped[int] = mapped_column(
        ForeignKey("checkins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    reaction: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "checkin_id",
            "user_id",
            name="uq_checkin_user_reaction",
        ),
        CheckConstraint(
            "reaction IN ('clap', 'fire', 'muscle', 'star')",
            name="check_valid_reaction",
        ),
    )
