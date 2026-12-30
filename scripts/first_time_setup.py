"""Snoopy Chat — First-time setup.
Run from the project root: python scripts/first_time_setup.py

Creates the admin account, verifies all services, and seeds default skills.
"""
import asyncio
import getpass
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.adapters.database.mongodb import MongoDB
from backend.app.adapters.database.user_repo import MongoUserRepository
from backend.app.adapters.memory.neo4j_store import Neo4jMemoryStore
from backend.app.config import AppConfig


def _banner(msg: str) -> None:
    print(f"\n{'=' * 50}")
    print(f"  {msg}")
    print(f"{'=' * 50}")


def _ok(msg: str) -> None:
    print(f"  [OK]  {msg}")


def _warn(msg: str) -> None:
    print(f"  [!!]  {msg}")


def _fail(msg: str) -> None:
    print(f"  [FAIL] {msg}")


async def check_mongodb(config: AppConfig) -> MongoDB | None:
    db = MongoDB(config.database.mongo_uri, config.database.mongo_db)
    if await db.connect():
        _ok(f"MongoDB connected ({config.database.mongo_uri})")
        return db
    _fail("MongoDB is not running. Start it first (start.bat or manually).")
    return None


async def check_neo4j(config: AppConfig) -> bool:
    if not config.database.neo4j_password:
        _warn("No Neo4j password found in runtime/secrets.env — memory features will be disabled")
        return False
    store = Neo4jMemoryStore(
        config.database.neo4j_uri,
        config.database.neo4j_user,
        config.database.neo4j_password,
    )
    ok = await store.connect()
    if ok:
        _ok(f"Neo4j connected ({config.database.neo4j_uri}) — schema created")
        await store.close()
        return True
    _warn("Neo4j is not running — memory features will be disabled until started")
    return False


def check_ollama(config: AppConfig) -> bool:
    import httpx
    try:
        r = httpx.get(f"{config.models.ollama_host}/api/tags", timeout=5)
        models = r.json().get("models", [])
        names = [m["name"] for m in models]
        _ok(f"Ollama connected ({config.models.ollama_host}) — {len(names)} models: {', '.join(names[:5])}")
        return True
    except Exception:
        _warn("Ollama is not running — AI chat will not work until started")
        return False


async def create_admin(db: MongoDB) -> bool:
    repo = MongoUserRepository(db)

    users, _ = await repo.list_users(limit=100)
    admins = [u for u in users if u.get("role") == "admin"]

    if admins:
        _ok(f"Admin account already exists: {admins[0]['username']}")
        return True

    print("\n  No admin account found. Let's create one.")
    username = input("  Admin username: ").strip()
    if not username:
        _fail("Username cannot be empty.")
        return False

    password = getpass.getpass("  Admin password (min 6 chars): ")
    if len(password) < 6:
        _fail("Password too short (minimum 6 characters).")
        return False

    confirm = getpass.getpass("  Confirm password: ")
    if password != confirm:
        _fail("Passwords do not match.")
        return False

    try:
        await repo.create_user(username, password, role="admin")
        _ok(f"Admin account created: {username}")
        return True
    except Exception as e:
        _fail(f"Failed to create admin: {e}")
        return False


async def seed_skills(db: MongoDB) -> None:
    from backend.app.adapters.database.skill_repo import MongoSkillRepository
    from backend.app.skills.validator import validate_zip

    skills_dir = os.environ.get("SKILLS_DIR", r"C:\SKILLS-AI")
    if not Path(skills_dir).exists():
        _warn(f"Skills directory not found: {skills_dir} — skipping skill seeding")
        return

    skill_files = list(Path(skills_dir).glob("*.skill"))
    if not skill_files:
        _warn(f"No .skill files found in {skills_dir}")
        return

    repo = MongoSkillRepository(db)
    imported = 0
    skipped = 0

    for f in skill_files:
        data = f.read_bytes()
        result = validate_zip(data)
        if not result.valid:
            _warn(f"  Invalid skill {f.name}: {', '.join(result.errors)}")
            continue

        existing = await repo.get_skill_by_name(result.name)
        if existing:
            skipped += 1
            continue

        from datetime import datetime, timezone
        skill_doc = {
            "name": result.name,
            "description": result.description,
            "version": result.frontmatter.version if result.frontmatter else "1.0",
            "author": result.frontmatter.author if result.frontmatter else "",
            "status": "enabled",
            "system_prompt": result.system_prompt or "",
            "tools_required": result.frontmatter.tools if result.frontmatter else [],
            "needs_internet": result.frontmatter.needs_internet if result.frontmatter else False,
            "files": result.files,
            "created_at": datetime.now(timezone.utc),
            "uploaded_by": "system",
        }
        await repo.save_skill(skill_doc)
        imported += 1

    _ok(f"Skills: {imported} imported, {skipped} already existed (from {len(skill_files)} files)")


async def main() -> None:
    _banner("Snoopy Chat — First-Time Setup")

    config = AppConfig.load()

    # 1. Check MongoDB
    print("\n[1/4] Checking MongoDB...")
    db = await check_mongodb(config)
    if not db:
        print("\nSetup cannot continue without MongoDB. Run start.bat first.")
        return

    # 2. Check Neo4j
    print("\n[2/4] Checking Neo4j...")
    await check_neo4j(config)

    # 3. Check Ollama
    print("\n[3/4] Checking Ollama...")
    check_ollama(config)

    # 4. Create admin
    print("\n[4/4] Setting up admin account...")
    admin_ok = await create_admin(db)

    # 5. Seed skills
    print("\n[Bonus] Seeding default skills...")
    await seed_skills(db)

    await db.close()

    _banner("Setup Complete")
    if admin_ok:
        print("  You can now open http://127.0.0.1:8000 and sign in.")
    else:
        print("  Admin setup incomplete — run this script again or use:")
        print("    python scripts/reset_admin_password.py")
    print()


if __name__ == "__main__":
    asyncio.run(main())
