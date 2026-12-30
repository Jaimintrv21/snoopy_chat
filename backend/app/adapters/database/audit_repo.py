from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone
from typing import Optional

from .mongodb import MongoDB

log = logging.getLogger(__name__)


class AuditLog:
    def __init__(self, db: MongoDB):
        self._db = db
        self._col = db.db["audit_log"]

    async def record(self, admin_id: str, action: str,
                     target_type: str = "", target_id: str = "",
                     details: dict | None = None, ip: str = "") -> str:
        doc = {
            "admin_id": admin_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "details": details or {},
            "ip": ip,
            "created_at": datetime.now(timezone.utc),
        }
        result = await self._col.insert_one(doc)
        return str(result.inserted_id)

    async def list_entries(self, skip: int = 0, limit: int = 50,
                           admin_id: str = "", action: str = "",
                           start: Optional[datetime] = None,
                           end: Optional[datetime] = None) -> tuple[list[dict], int]:
        query: dict = {}
        if admin_id:
            query["admin_id"] = admin_id
        if action:
            query["action"] = action

        if start or end:
            date_filter: dict = {}
            if start:
                date_filter["$gte"] = start
            if end:
                date_filter["$lte"] = end
            query["created_at"] = date_filter

        total = await self._col.count_documents(query)
        cursor = self._col.find(query).sort("created_at", -1).skip(skip).limit(limit)

        entries = []
        async for doc in cursor:
            entries.append({
                "id": str(doc["_id"]),
                "admin_id": doc["admin_id"],
                "action": doc["action"],
                "target_type": doc.get("target_type", ""),
                "target_id": doc.get("target_id", ""),
                "details": doc.get("details", {}),
                "ip": doc.get("ip", ""),
                "created_at": doc["created_at"].isoformat(),
            })

        return entries, total

    async def export_csv(self, start: Optional[datetime] = None,
                         end: Optional[datetime] = None) -> str:
        entries, _ = await self.list_entries(skip=0, limit=10000, start=start, end=end)
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "id", "admin_id", "action", "target_type", "target_id", "details", "ip", "created_at",
        ])
        writer.writeheader()
        for entry in entries:
            entry["details"] = str(entry["details"])
            writer.writerow(entry)
        return output.getvalue()
