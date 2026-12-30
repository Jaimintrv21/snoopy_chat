from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from ...domain.models.connector import ConnectorPC, ConnectorModel, PCStatus
from .mongodb import MongoDB

log = logging.getLogger(__name__)


class MongoConnectorRepository:
    def __init__(self, db: MongoDB):
        self._db = db

    @property
    def _col(self):
        return self._db.db.connectors

    def _pc_from_doc(self, doc: dict) -> ConnectorPC:
        models = [
            ConnectorModel(
                name=m["name"],
                category=m.get("category", "chat"),
                max_instances=m.get("max_instances", 1),
                enabled=m.get("enabled", True),
                current_load=m.get("current_load", 0),
            )
            for m in doc.get("models", [])
        ]
        return ConnectorPC(
            id=str(doc["_id"]),
            name=doc.get("name", ""),
            ip=doc["ip"],
            port=doc.get("port", 11436),
            status=PCStatus(doc.get("status", "pending")),
            enabled=doc.get("enabled", False),
            token=doc.get("token", ""),
            pairing_code=doc.get("pairing_code", ""),
            parallel=doc.get("parallel", 1),
            max_loaded=doc.get("max_loaded", 2),
            models=models,
            loaded_models=doc.get("loaded_models", []),
            allowed_users=doc.get("allowed_users", []),
            draining=doc.get("draining", False),
            last_heartbeat=doc.get("last_heartbeat"),
            latency_ms=doc.get("latency_ms", 0),
            created_at=doc.get("created_at", datetime.now(timezone.utc)),
            events=doc.get("events", [])[-50:],
        )

    async def add_pc(self, name: str, ip: str, port: int = 11436) -> ConnectorPC:
        now = datetime.now(timezone.utc)
        doc = {
            "name": name,
            "ip": ip,
            "port": port,
            "status": PCStatus.PENDING.value,
            "enabled": False,
            "token": "",
            "pairing_code": secrets.token_hex(6),
            "parallel": 1,
            "max_loaded": 2,
            "models": [],
            "loaded_models": [],
            "allowed_users": [],
            "draining": False,
            "last_heartbeat": None,
            "latency_ms": 0,
            "created_at": now,
            "events": [],
        }
        result = await self._col.insert_one(doc)
        doc["_id"] = result.inserted_id
        log.info("Connector PC added: %s (%s:%d)", name, ip, port,
                 extra={"component": "connector", "event": "pc_add"})
        return self._pc_from_doc(doc)

    async def get_pc(self, pc_id: str) -> Optional[ConnectorPC]:
        try:
            doc = await self._col.find_one({"_id": ObjectId(pc_id)})
        except Exception:
            return None
        return self._pc_from_doc(doc) if doc else None

    async def get_by_ip(self, ip: str) -> Optional[ConnectorPC]:
        doc = await self._col.find_one({"ip": ip})
        return self._pc_from_doc(doc) if doc else None

    async def list_pcs(self) -> list[ConnectorPC]:
        cursor = self._col.find({}).sort("created_at", 1)
        pcs = []
        async for doc in cursor:
            pcs.append(self._pc_from_doc(doc))
        return pcs

    async def update_pc(self, pc_id: str, **fields) -> bool:
        clean = {k: v for k, v in fields.items() if k not in ("id", "_id")}
        if "models" in clean and isinstance(clean["models"], list):
            clean["models"] = [
                m if isinstance(m, dict) else {
                    "name": m.name, "category": m.category,
                    "max_instances": m.max_instances, "enabled": m.enabled,
                    "current_load": m.current_load,
                }
                for m in clean["models"]
            ]
        result = await self._col.update_one(
            {"_id": ObjectId(pc_id)},
            {"$set": clean}
        )
        return result.modified_count > 0

    async def approve_pc(self, pc_id: str) -> Optional[str]:
        token = secrets.token_hex(32)
        updated = await self.update_pc(
            pc_id,
            status=PCStatus.APPROVED.value,
            enabled=True,
            token=token,
        )
        if updated:
            log.info("Connector PC approved: %s", pc_id,
                     extra={"component": "connector", "event": "pc_approve"})
            return token
        return None

    async def remove_pc(self, pc_id: str) -> bool:
        result = await self._col.delete_one({"_id": ObjectId(pc_id)})
        return result.deleted_count > 0

    async def drain_pc(self, pc_id: str) -> bool:
        return await self.update_pc(
            pc_id,
            draining=True,
            status=PCStatus.DRAINING.value,
        )

    async def undrain_pc(self, pc_id: str) -> bool:
        return await self.update_pc(
            pc_id,
            draining=False,
            status=PCStatus.APPROVED.value,
        )

    async def reject_pc(self, pc_id: str) -> bool:
        return await self.update_pc(
            pc_id,
            status=PCStatus.REJECTED.value,
            enabled=False,
            token="",
        )

    async def disable_pc(self, pc_id: str) -> bool:
        return await self.update_pc(
            pc_id,
            status=PCStatus.DISABLED.value,
            enabled=False,
        )

    async def enable_pc(self, pc_id: str) -> bool:
        return await self.update_pc(
            pc_id,
            status=PCStatus.APPROVED.value,
            enabled=True,
        )

    async def regenerate_pairing_code(self, pc_id: str) -> Optional[str]:
        code = secrets.token_hex(6)
        updated = await self.update_pc(pc_id, pairing_code=code)
        return code if updated else None

    async def revoke_token(self, pc_id: str) -> bool:
        new_token = secrets.token_hex(32)
        return await self.update_pc(pc_id, token=new_token)

    async def record_heartbeat(self, pc_id: str, models: list[str],
                                loaded: list[str], events: list[dict]) -> None:
        now = datetime.now(timezone.utc)
        await self._col.update_one(
            {"_id": ObjectId(pc_id)},
            {
                "$set": {
                    "last_heartbeat": now,
                    "loaded_models": loaded,
                },
                "$push": {
                    "events": {
                        "$each": events[-10:],
                        "$slice": -50,
                    }
                }
            }
        )
