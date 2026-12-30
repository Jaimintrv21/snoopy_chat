from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SkillStatus(str, Enum):
    ENABLED = "enabled"
    DISABLED = "disabled"


@dataclass
class Skill:
    id: str = ""
    name: str = ""
    description: str = ""
    version: str = "1.0"
    author: str = ""
    status: SkillStatus = SkillStatus.ENABLED
    system_prompt: str = ""
    tools_required: list[str] = field(default_factory=list)
    needs_internet: bool = False
    files: dict[str, str] = field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""
    uploaded_by: str = ""


@dataclass
class SkillFrontmatter:
    name: str = ""
    description: str = ""
    version: str = "1.0"
    author: str = ""
    tools: list[str] = field(default_factory=list)
    needs_internet: bool = False


@dataclass
class SkillValidationResult:
    valid: bool = False
    name: str = ""
    description: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    frontmatter: SkillFrontmatter | None = None
    system_prompt: str = ""
    files: dict[str, str] = field(default_factory=dict)
