"""Seed the skills collection from .skill files in a directory."""
from __future__ import annotations

import asyncio
import io
import logging
import os
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.skills.validator import validate_zip

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

SKILLS_DIR = os.environ.get("SKILLS_DIR", r"C:\SKILLS-AI")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "snoopy_chat")


async def seed():
    from pymongo import AsyncMongoClient

    client = AsyncMongoClient(MONGO_URI)
    db = client[DB_NAME]
    col = db["skills"]

    skills_path = Path(SKILLS_DIR)
    if not skills_path.exists():
        log.error("Skills directory not found: %s", SKILLS_DIR)
        return

    files = list(skills_path.glob("*.skill"))
    if not files:
        log.info("No .skill files found in %s", SKILLS_DIR)
        return

    log.info("Found %d .skill files", len(files))

    for f in files:
        data = f.read_bytes()
        result = validate_zip(data)

        if not result.valid:
            log.warning("Skipping %s: %s", f.name, result.errors)
            continue

        existing = await col.find_one({"name": result.name})
        if existing:
            log.info("Skill '%s' already exists, skipping", result.name)
            continue

        fm = result.frontmatter
        now = datetime.now(timezone.utc).isoformat()
        doc = {
            "_id": str(uuid.uuid4()),
            "name": result.name,
            "description": result.description,
            "version": fm.version if fm else "1.0",
            "author": fm.author if fm else "",
            "status": "enabled",
            "system_prompt": result.system_prompt,
            "tools_required": fm.tools if fm else [],
            "needs_internet": fm.needs_internet if fm else False,
            "files": result.files,
            "uploaded_by": "system",
            "created_at": now,
            "updated_at": now,
        }
        await col.insert_one(doc)
        log.info("Imported skill: %s", result.name)

    client.close()
    log.info("Done seeding skills")


if __name__ == "__main__":
    asyncio.run(seed())
