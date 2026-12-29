from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from ...domain.interfaces import ChatRepository
from .mongodb import MongoDB

log = logging.getLogger(__name__)


class MongoChatRepository(ChatRepository):
    def __init__(self, db: MongoDB):
        self._db = db

    @property
    def _chats(self):
        return self._db.db.chats

    @property
    def _messages(self):
        return self._db.db.messages

    async def create_chat(self, user_id: str, title: str, mode: str = "chat",
                          project_id: str = "") -> dict:
        now = datetime.now(timezone.utc)
        doc = {
            "user_id": user_id,
            "title": title,
            "mode": mode,
            "model": "",
            "project_id": project_id,
            "pinned": False,
            "created_at": now,
            "updated_at": now,
            "message_count": 0,
        }
        result = await self._chats.insert_one(doc)
        doc["id"] = str(result.inserted_id)
        return doc

    async def get_chat(self, chat_id: str, user_id: str) -> Optional[dict]:
        try:
            doc = await self._chats.find_one({
                "_id": ObjectId(chat_id),
                "user_id": user_id,
            })
        except Exception:
            return None
        if doc:
            doc["id"] = str(doc.pop("_id"))
        return doc

    async def list_chats(self, user_id: str, project_id: str = "",
                         skip: int = 0, limit: int = 50) -> list[dict]:
        query: dict = {"user_id": user_id}
        if project_id:
            query["project_id"] = project_id
        cursor = (self._chats.find(query)
                  .sort([("pinned", -1), ("updated_at", -1)])
                  .skip(skip).limit(limit))
        chats = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            chats.append(doc)
        return chats

    async def update_chat(self, chat_id: str, user_id: str, **fields) -> bool:
        clean = {k: v for k, v in fields.items() if k not in ("id", "_id", "user_id")}
        clean["updated_at"] = datetime.now(timezone.utc)
        result = await self._chats.update_one(
            {"_id": ObjectId(chat_id), "user_id": user_id},
            {"$set": clean}
        )
        return result.modified_count > 0

    async def delete_chat(self, chat_id: str, user_id: str) -> bool:
        result = await self._chats.delete_one({
            "_id": ObjectId(chat_id),
            "user_id": user_id,
        })
        if result.deleted_count > 0:
            await self._messages.delete_many({"chat_id": chat_id})
            return True
        return False

    async def add_message(self, chat_id: str, user_id: str, message: dict) -> dict:
        now = datetime.now(timezone.utc)
        doc = {
            "chat_id": chat_id,
            "user_id": user_id,
            "role": message.get("role", "user"),
            "content": message.get("content", ""),
            "model": message.get("model", ""),
            "pc_name": message.get("pc_name", "main"),
            "mode": message.get("mode", "chat"),
            "tool_calls": message.get("tool_calls", []),
            "tool_call_id": message.get("tool_call_id", ""),
            "usage": message.get("usage"),
            "generation_stats": message.get("generation_stats"),
            "rating": "",
            "rating_tags": [],
            "created_at": now,
        }
        result = await self._messages.insert_one(doc)
        doc["id"] = str(result.inserted_id)

        await self._chats.update_one(
            {"_id": ObjectId(chat_id)},
            {"$set": {"updated_at": now}, "$inc": {"message_count": 1}}
        )
        return doc

    async def get_messages(self, chat_id: str, user_id: str,
                           skip: int = 0, limit: int = 100) -> list[dict]:
        chat = await self.get_chat(chat_id, user_id)
        if not chat:
            return []
        cursor = (self._messages.find({"chat_id": chat_id})
                  .sort("created_at", 1)
                  .skip(skip).limit(limit))
        msgs = []
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            msgs.append(doc)
        return msgs

    async def update_message(self, chat_id: str, message_id: str,
                             user_id: str, **fields) -> bool:
        chat = await self.get_chat(chat_id, user_id)
        if not chat:
            return False
        clean = {k: v for k, v in fields.items() if k not in ("id", "_id", "chat_id", "user_id")}
        result = await self._messages.update_one(
            {"_id": ObjectId(message_id), "chat_id": chat_id},
            {"$set": clean}
        )
        return result.modified_count > 0
