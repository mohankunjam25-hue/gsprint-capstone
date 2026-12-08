from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    text
)
from datetime import datetime, timezone
from app.database import Base

class Rescue(Base):
    __tablename__ = "rescues"

    id = Column(Integer, primary_key=True, index=True)

    pod_id = Column( Integer, ForeignKey("pods.id"),nullable=False )

    requester_id = Column( Integer, ForeignKey("users.id"), nullable=False )

    helper_id = Column( Integer, ForeignKey("users.id"), nullable=True )

    subject_id = Column( Integer, ForeignKey("subjects.id"), nullable=False )

    topic_note = Column( String(500), nullable=False )

    week_key = Column( String(8), nullable=False )

    status = Column( String(20), nullable=False, default="open" )

    completed_at = Column( DateTime(timezone=True), nullable=True )

    duration_minutes = Column(Integer, nullable=True)

    created_at = Column( DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False )

    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'completed', 'expired')",
            name="check_rescue_status"
        ),

        CheckConstraint(
            "helper_id IS NULL OR helper_id != requester_id",
            name="check_rescue_not_self"
        ),

        Index(
            "uq_rescue_one_open_per_week",
            "pod_id",
            "requester_id",
            "week_key",
            unique=True,
            postgresql_where=text("status = 'open'")
        ),
    )
