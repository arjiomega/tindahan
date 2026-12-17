# User

import uuid
from enum import StrEnum

from sqlalchemy import UUID, Boolean, CheckConstraint, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db.base import Base


class UserRole(StrEnum):
    OWNER = "owner"
    STAFF = "staff"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('owner', 'staff')",
            name="role_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid7,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
    )
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        String(20),
        default=UserRole.OWNER,
        server_default=UserRole.OWNER.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
    )
