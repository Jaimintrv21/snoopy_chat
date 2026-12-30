from __future__ import annotations

import re
from typing import Optional

from ..domain.interfaces.skill_store import SkillStore


def parse_slash_command(text: str) -> tuple[str, str] | None:
    match = re.match(r"^/([a-zA-Z][a-zA-Z0-9_-]*)\s*(.*)", text.strip())
    if match:
        return match.group(1), match.group(2).strip()
    return None


async def load_skill_for_command(
    skill_store: SkillStore, command_name: str
) -> Optional[dict]:
    skill = await skill_store.get_skill_by_name(command_name)
    if not skill:
        return None
    if skill.get("status") != "enabled":
        return None
    return skill


async def get_autocomplete_skills(skill_store: SkillStore, prefix: str = "") -> list[dict]:
    skills = await skill_store.list_skills(status="enabled")
    if prefix:
        prefix_lower = prefix.lower()
        skills = [s for s in skills if s["name"].lower().startswith(prefix_lower)]
    return [
        {"name": s["name"], "description": s["description"]}
        for s in skills
    ]


def build_skill_context(skill: dict, user_input: str) -> str:
    parts = []

    system_prompt = skill.get("system_prompt", "")
    if system_prompt:
        parts.append(system_prompt)

    warnings = []
    if skill.get("needs_internet"):
        warnings.append("This skill may require internet access.")
    if skill.get("tools_required"):
        missing = [t for t in skill["tools_required"] if t not in _available_tools()]
        if missing:
            warnings.append(f"Missing tools: {', '.join(missing)}")

    if warnings:
        parts.append("\nWarnings:\n" + "\n".join(f"- {w}" for w in warnings))

    if user_input:
        parts.append(f"\nUser request: {user_input}")

    return "\n".join(parts)


def _available_tools() -> set[str]:
    return {
        "list_dir", "read_file", "search_text", "find_symbol",
        "write_file", "edit_file", "run_command",
        "git_status", "git_diff", "run_tests",
    }
