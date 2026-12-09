
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)

from app.database import Base


class PodStreak(Base):
    __tablename__ = "pod_streaks"

    id = Column(Integer, primary_key=True, index=True)

    pod_id = Column(
        Integer,
        ForeignKey("pods.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    current_streak = Column(Integer, nullable=False, default=0)
    best_streak = Column(Integer, nullable=False, default=0)
    last_evaluated_week = Column(Date, nullable=True)

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "current_streak >= 0",
            name="check_current_streak_non_negative",
        ),
        CheckConstraint(
            "best_streak >= 0",
            name="check_best_streak_non_negative",
        ),
    )


class PodStreakEvaluation(Base):
    __tablename__ = "pod_streak_evaluations"

    id = Column(Integer, primary_key=True, index=True)

    pod_id = Column(
        Integer,
        ForeignKey("pods.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    week_start = Column(Date, nullable=False)
    active_member_count = Column(Integer, nullable=False)
    pledged_member_count = Column(Integer, nullable=False)
    successful = Column(Boolean, nullable=False)
    streak_after_evaluation = Column(Integer, nullable=False)

    evaluated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint(
            "pod_id",
            "week_start",
            name="uq_pod_streak_evaluation_week",
        ),
        CheckConstraint(
            "active_member_count >= 0",
            name="check_active_member_count_non_negative",
        ),
        CheckConstraint(
            "pledged_member_count >= 0",
            name="check_pledged_member_count_non_negative",
        ),
        CheckConstraint(
            "streak_after_evaluation >= 0",
            name="check_streak_after_non_negative",
        ),
        CheckConstraint(
           "pledged_member_count <= active_member_count",
            name="check_pledged_not_above_active",
        ),
    )
