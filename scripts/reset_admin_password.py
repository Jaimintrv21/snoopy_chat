"""Reset the admin password from the command line.
Run from the project root: python scripts/reset_admin_password.py
"""
import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.adapters.database.mongodb import MongoDB
from backend.app.adapters.database.user_repo import MongoUserRepository


async def main():
    print("Snoopy Chat — Admin Password Reset")
    print("=" * 40)

    db = MongoDB()
    if not await db.connect():
        print("ERROR: Cannot connect to MongoDB. Is it running?")
        return

    repo = MongoUserRepository(db)

    users, _ = await repo.list_users(limit=100)
    admins = [u for u in users if u.get("role") == "admin"]

    if not admins:
        print("No admin accounts found.")
        return

    if len(admins) == 1:
        admin = admins[0]
        print(f"Admin account: {admin['username']}")
    else:
        print("Admin accounts:")
        for i, a in enumerate(admins):
            print(f"  {i + 1}. {a['username']}")
        choice = input("Select (number): ").strip()
        try:
            admin = admins[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

    new_password = getpass.getpass("New password (min 6 chars): ")
    if len(new_password) < 6:
        print("Password too short.")
        return

    confirm = getpass.getpass("Confirm password: ")
    if new_password != confirm:
        print("Passwords do not match.")
        return

    await repo.set_password(admin["id"], new_password, temporary=True)
    print(f"\nPassword reset for '{admin['username']}'. They must change it on next sign-in.")

    await db.close()


if __name__ == "__main__":
    asyncio.run(main())
