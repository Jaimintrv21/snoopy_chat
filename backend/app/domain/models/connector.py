from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
import ipaddress


class PCStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DISABLED = "disabled"
    REJECTED = "rejected"
    OFFLINE = "offline"
    DRAINING = "draining"


@dataclass
class ConnectorModel:
    name: str
    category: str = "chat"  # "chat" or "coding"
    max_instances: int = 1
    enabled: bool = True
    current_load: int = 0


@dataclass
class ConnectorPC:
    id: str = ""
    name: str = ""
    ip: str = ""
    port: int = 11436
    status: PCStatus = PCStatus.PENDING
    enabled: bool = False
    token: str = ""
    pairing_code: str = ""
    parallel: int = 1
    max_loaded: int = 2
    models: list[ConnectorModel] = field(default_factory=list)
    loaded_models: list[str] = field(default_factory=list)
    allowed_users: list[str] = field(default_factory=list)
    draining: bool = False
    last_heartbeat: Optional[datetime] = None
    latency_ms: float = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    events: list[dict] = field(default_factory=list)

    @property
    def is_online(self) -> bool:
        if not self.last_heartbeat:
            return False
        delta = (datetime.now(timezone.utc) - self.last_heartbeat).total_seconds()
        return delta < 35  # 3 missed heartbeats + margin

    @property
    def endpoint(self) -> str:
        return f"http://{self.ip}:{self.port}"

    def validate_ip(self) -> bool:
        try:
            addr = ipaddress.ip_address(self.ip)
            return addr.is_private
        except ValueError:
            return False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "ip": self.ip,
            "port": self.port,
            "status": self.status.value,
            "enabled": self.enabled,
            "parallel": self.parallel,
            "max_loaded": self.max_loaded,
            "models": [
                {
                    "name": m.name,
                    "category": m.category,
                    "max_instances": m.max_instances,
                    "enabled": m.enabled,
                    "current_load": m.current_load,
                }
                for m in self.models
            ],
            "loaded_models": self.loaded_models,
            "allowed_users": self.allowed_users,
            "draining": self.draining,
            "is_online": self.is_online,
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "latency_ms": self.latency_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "events": self.events[-20:],
        }
