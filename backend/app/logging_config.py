from __future__ import annotations

import json
import logging
import re
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Any, Optional

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
session_id_var: ContextVar[str] = ContextVar("session_id", default="")
user_id_var: ContextVar[str] = ContextVar("user_id", default="")

REDACT_PATTERNS = [
    re.compile(r"(password|passwd|secret|token|cookie|authorization|api.key|hash|argon2)"
               r"\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"\$argon2[a-z]*\$[^\s]+", re.IGNORECASE),
]


def redact(text: str) -> str:
    for pat in REDACT_PATTERNS:
        text = pat.sub("[REDACTED]", text)
    return text


def generate_request_id() -> str:
    return uuid.uuid4().hex[:12]


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "component": getattr(record, "component", record.name.split(".")[-1]),
            "event": getattr(record, "event", record.funcName or ""),
            "msg": redact(record.getMessage()),
        }

        rid = request_id_var.get("")
        if rid:
            entry["request_id"] = rid
        sid = session_id_var.get("")
        if sid:
            entry["session_id"] = sid
        uid = user_id_var.get("")
        if uid:
            entry["user_id"] = uid

        for key in ("model", "duration_ms", "pc", "status_code"):
            val = getattr(record, key, None)
            if val is not None:
                entry[key] = val

        if record.exc_info and record.exc_info[1]:
            exc = record.exc_info[1]
            entry["error"] = {
                "type": type(exc).__name__,
                "message": redact(str(exc)),
                "file": record.pathname,
                "line": record.lineno,
                "function": record.funcName,
            }
            if exc.__cause__:
                entry["error"]["cause"] = redact(str(exc.__cause__))

        return json.dumps(entry, ensure_ascii=False)


def setup_logging(log_dir: str, level: str = "INFO", max_mb: int = 50, max_files: int = 10) -> None:
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    fmt = StructuredFormatter()

    file_handler = RotatingFileHandler(
        log_path / "snoopychat.jsonl",
        maxBytes=max_mb * 1024 * 1024,
        backupCount=max_files,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("pymongo").setLevel(logging.WARNING)
