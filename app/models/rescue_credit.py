from sqlalchemy import (
    Column,
    Integer,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.sql import func

from app.database import Base


class RescueCredit(Base):
    __tablename__ = "rescue_credits"

    id = Column(Integer, primary_key=True, index=True)

    rescue_id = Column(
        Integer,
        ForeignKey("rescues.id", ondelete="CASCADE"),
        nullable=False,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    credit_minutes = Column(Integer, nullable=False, default=0)
    assist_points = Column(Integer, nullable=False, default=0)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "rescue_id",
            "user_id",
            name="uq_rescue_credit_user",
        ),
        CheckConstraint(
            "credit_minutes >= 0 AND assist_points >= 0",
            name="check_rescue_credit_values",
        ),
    )
