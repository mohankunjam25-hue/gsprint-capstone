
import secrets
import string

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


def generate_invite_code(length: int = 8) -> str:
    """Generate a random uppercase invite code."""
    characters = string.ascii_uppercase + string.digits

    return "".join(
        secrets.choice(characters)
        for _ in range(length)
    )


class Pod(Base):
    __tablename__ = "pods"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    invite_code = Column(
        String(8),
        unique=True,
        nullable=False,
        default=generate_invite_code,
        index=True,
    )

    created_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    campus_id = Column(
        Integer,
        ForeignKey("campuses.id"),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
        default="active",
    )

    current_streak = Column(Integer, nullable=False, default=0)
    best_streak = Column(Integer, nullable=False, default=0)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    creator = relationship(
        "User",
        back_populates="created_pods",
        foreign_keys=[created_by],
    )

    campus = relationship("Campus", back_populates="pods")

    members = relationship(
        "PodMember",
        back_populates="pod",
    )
