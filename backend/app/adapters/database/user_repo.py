from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
import argon2

from ...domain.interfaces import UserRepository
from ...domain.models import User, UserRole, UserStatus
from .mongodb import MongoDB

log = logging.getLogger(__name__)

_hasher = argon2.PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    type=argon2.Type.ID,
)


def _user_from_doc(doc: dict) -> User:
    return User(
        id=str(doc["_id"]),
        username=doc["username"],
        first_name=doc.get("first_name", ""),
        surname=doc.get("surname", ""),
        email=doc.get("email", ""),
        role=UserRole(doc.get("role", "user")),
        status=UserStatus(doc.get("status", "active")),
        password_hash=doc.get("password_hash", ""),
        temp_password=doc.get("temp_password", False),
        suspended_until=doc.get("suspended_until"),
        created_at=doc.get("created_at", datetime.now(timezone.utc)),
        password_changed_at=doc.get("password_changed_at"),
        last_login=doc.get("last_login"),
        last_active=doc.get("last_active"),
        avatar=doc.get("avatar", ""),
        settings=doc.get("settings", {}),
        allowed_workspaces=doc.get("allowed_workspaces", []),
    )


class MongoUserRepository(UserRepository):
    def __init__(self, db: MongoDB):
        self._db = db

    @property
    def _col(self):
        return self._db.db.users

    async def create_user(self, username: str, password: str, first_name: str = "",
                          surname: str = "", email: str = "", role: str = "user") -> dict:
        now = datetime.now(timezone.utc)
        doc = {
            "username": username.strip().lower(),
            "first_name": first_name.strip(),
            "surname": surname.strip(),
            "email": email.strip(),
            "role": role,
            "status": "active",
            "password_hash": _hasher.hash(password),
            "temp_password": False,
            "created_at": now,
            "password_changed_at": now,
            "settings": {"theme": "dark"},
        }
        result = await self._col.insert_one(doc)
        doc["_id"] = result.inserted_id
        user = _user_from_doc(doc)
        log.info("User created: %s (role=%s)", username, role,
                 extra={"component": "auth", "event": "user_create"})
        return user.to_public_dict()

    async def get_user(self, user_id: str) -> Optional[dict]:
        try:
            doc = await self._col.find_one({"_id": ObjectId(user_id)})
        except Exception:
            return None
        return _user_from_doc(doc).to_admin_dict() if doc else None

    async def get_by_username(self, username: str) -> Optional[dict]:
        doc = await self._col.find_one({"username": username.strip().lower()})
        if not doc:
            return None
        u = _user_from_doc(doc)
        d = u.to_admin_dict()
        d["password_hash"] = u.password_hash
        d["temp_password"] = u.temp_password
        return d

    async def update_user(self, user_id: str, **fields) -> bool:
        clean = {k: v for k, v in fields.items()
                 if k not in ("id", "_id", "password_hash")}
        if not clean:
            return False
        result = await self._col.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": clean}
        )
        return result.modified_count > 0

    async def delete_user(self, user_id: str) -> bool:
        result = await self._col.delete_one({"_id": ObjectId(user_id)})
        if result.deleted_count > 0:
            db = self._db.db
            await db.chats.delete_many({"user_id": user_id})
            await db.messages.delete_many({"user_id": user_id})
            await db.activity_events.delete_many({"user_id": user_id})
            await db.heartbeats.delete_many({"user_id": user_id})
            await db.ratings.delete_many({"user_id": user_id})
            log.info("User deleted: %s", user_id,
                     extra={"component": "auth", "event": "user_delete"})
            return True
        return False

    async def list_users(self, skip: int = 0, limit: int = 50,
                         search: str = "", sort_by: str = "created_at",
                         sort_dir: int = -1) -> tuple[list[dict], int]:
        query = {}
        if search:
            query["$or"] = [
                {"username": {"$regex": search, "$options": "i"}},
                {"first_name": {"$regex": search, "$options": "i"}},
                {"surname": {"$regex": search, "$options": "i"}},
            ]
        total = await self._col.count_documents(query)
        cursor = self._col.find(query).sort(sort_by, sort_dir).skip(skip).limit(limit)
        users = []
        async for doc in cursor:
            users.append(_user_from_doc(doc).to_admin_dict())
        return users, total

    async def count_users(self) -> int:
        return await self._col.count_documents({})

    async def verify_password(self, user_id: str, password: str) -> bool:
        doc = await self._col.find_one({"_id": ObjectId(user_id)})
        if not doc or not doc.get("password_hash"):
            return False
        try:
            _hasher.verify(doc["password_hash"], password)
            if _hasher.check_needs_rehash(doc["password_hash"]):
                new_hash = _hasher.hash(password)
                await self._col.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$set": {"password_hash": new_hash}}
                )
            return True
        except argon2.exceptions.VerifyMismatchError:
            return False

    async def set_password(self, user_id: str, password: str,
                           temporary: bool = False) -> bool:
        now = datetime.now(timezone.utc)
        result = await self._col.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {
                "password_hash": _hasher.hash(password),
                "temp_password": temporary,
                "password_changed_at": now,
            }}
        )
        return result.modified_count > 0

    async def record_login_attempt(self, username: str, success: bool, ip: str = "") -> None:
        db = self._db.db
        if success:
            await db.login_attempts.delete_many({"username": username.lower()})
        else:
            await db.login_attempts.insert_one({
                "username": username.lower(),
                "ip": ip,
                "attempted_at": datetime.now(timezone.utc),
            })

    async def get_failed_attempts(self, username: str) -> int:
        db = self._db.db
        return await db.login_attempts.count_documents({"username": username.lower()})

    async def clear_failed_attempts(self, username: str) -> None:
        db = self._db.db
        await db.login_attempts.delete_many({"username": username.lower()})
