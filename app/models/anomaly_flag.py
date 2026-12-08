from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    func,
)

from app.database import Base


class AnomalyFlag(Base):
    __tablename__ = "anomaly_flags"

    __table_args__ = (
        UniqueConstraint(
            "checkin_id",
            "reason",
            name="uq_anomaly_checkin_reason",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    checkin_id = Column(
        Integer,
        ForeignKey("checkins.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    reason = Column(String(100), nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default="open",
    )

    reviewed_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    )

    reviewed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolution_note = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
