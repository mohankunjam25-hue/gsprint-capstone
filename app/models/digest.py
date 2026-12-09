from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String
from app.database import Base


class WeeklyDigest(Base):
    __tablename__ = "digests"

    id = Column(Integer, primary_key=True, index=True)
    week_key = Column(String(10), nullable=False, index=True)
    campus_id = Column(
        Integer,
        ForeignKey("campuses.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    payload = Column(JSON, nullable=False)
    generated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
