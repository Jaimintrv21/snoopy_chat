from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"


class UserStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    BLOCKED = "blocked"


@dataclass
class User:
    id: str = ""
    username: str = ""
    first_name: str = ""
    surname: str = ""
    email: str = ""
    role: UserRole = UserRole.USER
    status: UserStatus = UserStatus.ACTIVE
    password_hash: str = ""
    temp_password: bool = False
    suspended_until: Optional[datetime] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    password_changed_at: Optional[datetime] = None
    last_login: Optional[datetime] = None
    last_active: Optional[datetime] = None
    avatar: str = ""
    settings: dict = field(default_factory=dict)
    allowed_workspaces: list[str] = field(default_factory=list)

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    @property
    def is_active(self) -> bool:
        if self.status == UserStatus.BLOCKED:
            return False
        if self.status == UserStatus.SUSPENDED and self.suspended_until:
            return datetime.now(timezone.utc) >= self.suspended_until
        return self.status == UserStatus.ACTIVE

    @property
    def display_name(self) -> str:
        if self.first_name:
            parts = [self.first_name]
            if self.surname:
                parts.append(self.surname)
            return " ".join(parts)
        return self.username

    def to_public_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "first_name": self.first_name,
            "surname": self.surname,
            "display_name": self.display_name,
            "role": self.role.value,
            "status": self.status.value,
            "avatar_url": f"/api/auth/avatar/{self.id}" if self.id else "",
        }

    def to_admin_dict(self) -> dict:
        d = self.to_public_dict()
        d.update({
            "email": self.email,
            "avatar": self.avatar,
            "settings": self.settings,
            "temp_password": self.temp_password,
            "suspended_until": self.suspended_until.isoformat() if self.suspended_until else None,
            "created_at": self.created_at.isoformat(),
            "password_changed_at": self.password_changed_at.isoformat() if self.password_changed_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
            "last_active": self.last_active.isoformat() if self.last_active else None,
        })
        return d
