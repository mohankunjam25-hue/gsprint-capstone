from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class WeeklyPledge(Base):
    __tablename__ = "weekly_pledges"

    __table_args__ = (
        UniqueConstraint(
            "pod_id",
            "user_id",
            "week_key",
            name="uq_weekly_pledge",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    pod_id = Column(
        Integer,
        ForeignKey("pods.id"),
        nullable=False,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    week_key = Column(String(10), nullable=False, index=True)

    target_sessions = Column(Integer, nullable=False, default=5)
    effective_target_sessions = Column(Integer, nullable=False, default=5)
    target_minutes = Column(Integer, nullable=False)
    effective_target_minutes = Column(Integer, nullable=False)

    is_prorated = Column(Boolean, nullable=False, default=False)
    is_locked = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    pod = relationship("Pod")
    user = relationship("User")
