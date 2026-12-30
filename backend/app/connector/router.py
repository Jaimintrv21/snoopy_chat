from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

log = logging.getLogger(__name__)


@dataclass
class Slot:
    pc_id: str
    pc_name: str
    model: str
    user_id: str
    started_at: float = field(default_factory=time.monotonic)
    first_token: bool = False


class ModelRouter:
    def __init__(self, connector_repo):
        self._repo = connector_repo
        self._active_slots: dict[str, Slot] = {}  # slot_id -> Slot
        self._slot_counter = 0

    @property
    def active_count(self) -> int:
        return len(self._active_slots)

    def get_active_slots(self, pc_id: str = "") -> list[dict]:
        slots = []
        for sid, slot in self._active_slots.items():
            if pc_id and slot.pc_id != pc_id:
                continue
            slots.append({
                "slot_id": sid,
                "pc_id": slot.pc_id,
                "pc_name": slot.pc_name,
                "model": slot.model,
                "user_id": slot.user_id,
                "elapsed": round(time.monotonic() - slot.started_at, 1),
                "first_token": slot.first_token,
            })
        return slots

    async def route(self, model: str, user_id: str) -> dict | None:
        pcs = await self._repo.list_pcs()

        candidates = []
        for pc in pcs:
            if not pc.enabled or not pc.is_online:
                continue
            if pc.status.value not in ("approved",):
                continue
            if pc.draining:
                continue

            if pc.allowed_users and user_id not in pc.allowed_users:
                continue

            has_model = any(
                m.name == model and m.enabled
                for m in pc.models
            )
            if not has_model:
                continue

            pc_slots = sum(1 for s in self._active_slots.values() if s.pc_id == pc.id)
            model_obj = next((m for m in pc.models if m.name == model), None)
            max_slots = model_obj.max_instances if model_obj else pc.parallel

            if pc_slots >= max_slots:
                continue

            model_loaded = model in pc.loaded_models
            candidates.append((pc, pc_slots, model_loaded))

        if not candidates:
            return None

        # Prefer loaded model, then least busy
        candidates.sort(key=lambda c: (not c[2], c[1]))
        best_pc = candidates[0][0]

        self._slot_counter += 1
        slot_id = f"slot_{self._slot_counter}"
        self._active_slots[slot_id] = Slot(
            pc_id=best_pc.id,
            pc_name=best_pc.name,
            model=model,
            user_id=user_id,
        )

        log.info("Routed %s to %s (%s)", model, best_pc.name, best_pc.ip,
                 extra={"component": "connector", "event": "route", "model": model, "pc": best_pc.name})

        return {
            "slot_id": slot_id,
            "pc_id": best_pc.id,
            "pc_name": best_pc.name,
            "endpoint": best_pc.endpoint,
            "model": model,
        }

    def mark_first_token(self, slot_id: str) -> None:
        slot = self._active_slots.get(slot_id)
        if slot:
            slot.first_token = True

    def release_slot(self, slot_id: str) -> None:
        self._active_slots.pop(slot_id, None)

    async def try_failover(self, slot_id: str, user_id: str) -> dict | None:
        slot = self._active_slots.get(slot_id)
        if not slot:
            return None

        if slot.first_token:
            # Already got tokens — keep partial, don't retry
            self.release_slot(slot_id)
            return None

        failed_pc = slot.pc_id
        model = slot.model
        self.release_slot(slot_id)

        pcs = await self._repo.list_pcs()
        for pc in pcs:
            if pc.id == failed_pc:
                continue
            if not pc.enabled or not pc.is_online:
                continue
            if pc.status.value != "approved":
                continue
            if pc.allowed_users and user_id not in pc.allowed_users:
                continue

            has_model = any(m.name == model and m.enabled for m in pc.models)
            if not has_model:
                continue

            pc_slots = sum(1 for s in self._active_slots.values() if s.pc_id == pc.id)
            model_obj = next((m for m in pc.models if m.name == model), None)
            max_slots = model_obj.max_instances if model_obj else pc.parallel
            if pc_slots >= max_slots:
                continue

            self._slot_counter += 1
            new_slot_id = f"slot_{self._slot_counter}"
            self._active_slots[new_slot_id] = Slot(
                pc_id=pc.id,
                pc_name=pc.name,
                model=model,
                user_id=user_id,
            )

            log.info("Failover %s from %s to %s", model, failed_pc, pc.name,
                     extra={"component": "connector", "event": "failover"})

            return {
                "slot_id": new_slot_id,
                "pc_id": pc.id,
                "pc_name": pc.name,
                "endpoint": pc.endpoint,
                "model": model,
            }

        return None

    def get_queue_position(self, model: str, user_id: str) -> int:
        waiting = 0
        for slot in self._active_slots.values():
            if slot.model == model:
                waiting += 1
        return waiting
