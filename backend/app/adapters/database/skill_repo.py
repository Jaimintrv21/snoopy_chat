from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from ...domain.interfaces.skill_store import SkillStore
from .mongodb import MongoDB

log = logging.getLogger(__name__)


class MongoSkillRepository(SkillStore):
    def __init__(self, db: MongoDB):
        self._db = db
        self._col = db.db["skills"]

    async def save_skill(self, skill_data: dict) -> str:
        skill_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        doc = {
            "_id": skill_id,
            "name": skill_data["name"],
            "description": skill_data.get("description", ""),
            "version": skill_data.get("version", "1.0"),
            "author": skill_data.get("author", ""),
            "status": "enabled",
            "system_prompt": skill_data.get("system_prompt", ""),
            "tools_required": skill_data.get("tools_required", []),
            "needs_internet": skill_data.get("needs_internet", False),
            "files": skill_data.get("files", {}),
            "uploaded_by": skill_data.get("uploaded_by", ""),
            "created_at": now,
            "updated_at": now,
        }
        await self._col.insert_one(doc)
        return skill_id

    async def get_skill(self, skill_id: str) -> Optional[dict]:
        doc = await self._col.find_one({"_id": skill_id})
        if not doc:
            return None
        return self._to_dict(doc)

    async def get_skill_by_name(self, name: str) -> Optional[dict]:
        doc = await self._col.find_one({"name": name})
        if not doc:
            return None
        return self._to_dict(doc)

    async def list_skills(self, status: str = "") -> list[dict]:
        query = {}
        if status:
            query["status"] = status
        cursor = self._col.find(query).sort("name", 1)
        result = []
        async for doc in cursor:
            result.append(self._to_dict(doc))
        return result

    async def update_skill(self, skill_id: str, updates: dict) -> bool:
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        result = await self._col.update_one(
            {"_id": skill_id},
            {"$set": updates},
        )
        return result.modified_count > 0

    async def delete_skill(self, skill_id: str) -> bool:
        result = await self._col.delete_one({"_id": skill_id})
        return result.deleted_count > 0

    async def enable_skill(self, skill_id: str) -> bool:
        return await self.update_skill(skill_id, {"status": "enabled"})

    async def disable_skill(self, skill_id: str) -> bool:
        return await self.update_skill(skill_id, {"status": "disabled"})

    def _to_dict(self, doc: dict) -> dict:
        return {
            "id": doc["_id"],
            "name": doc["name"],
            "description": doc.get("description", ""),
            "version": doc.get("version", "1.0"),
            "author": doc.get("author", ""),
            "status": doc.get("status", "enabled"),
            "system_prompt": doc.get("system_prompt", ""),
            "tools_required": doc.get("tools_required", []),
            "needs_internet": doc.get("needs_internet", False),
            "files": doc.get("files", {}),
            "uploaded_by": doc.get("uploaded_by", ""),
            "created_at": doc.get("created_at", ""),
            "updated_at": doc.get("updated_at", ""),
        }
