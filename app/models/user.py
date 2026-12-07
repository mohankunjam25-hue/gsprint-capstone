
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="student")

    campus_id = Column(
        Integer,
        ForeignKey("campuses.id"),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    # Relationships
    campus = relationship("Campus", back_populates="users")

    created_pods = relationship(
        "Pod",
        back_populates="creator",
        foreign_keys="Pod.created_by",
    )

    memberships = relationship(
        "PodMember",
        back_populates="user",
    )
