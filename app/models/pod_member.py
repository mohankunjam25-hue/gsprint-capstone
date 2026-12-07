
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


class PodMember(Base):
    __tablename__ = "pod_members"

    __table_args__ = (
        UniqueConstraint(
            "pod_id",
            "user_id",
            name="uq_pod_member",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    pod_id = Column(
        Integer,
        ForeignKey("pods.id"),
        nullable=False,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    role = Column(
        String(20),
        nullable=False,
        default="member",
    )

    joined_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    left_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    pod = relationship("Pod", back_populates="members")
    user = relationship("User", back_populates="memberships")
