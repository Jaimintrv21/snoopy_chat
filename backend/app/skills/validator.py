from __future__ import annotations

import io
import logging
import os
import re
import zipfile
from pathlib import PurePosixPath

from ..domain.models.skill import SkillFrontmatter, SkillValidationResult

log = logging.getLogger(__name__)

MAX_ARCHIVE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_FILE_SIZE = 1 * 1024 * 1024  # 1 MB per file
MAX_FILES = 50
MAX_TOTAL_EXTRACTED = 20 * 1024 * 1024  # 20 MB total extracted

INTERNET_KEYWORDS = ["http://", "https://", "fetch(", "curl ", "wget ",
                     "requests.get", "urllib", "aiohttp"]


def validate_zip(data: bytes) -> SkillValidationResult:
    result = SkillValidationResult()

    if len(data) > MAX_ARCHIVE_SIZE:
        result.errors.append(f"Archive too large: {len(data)} bytes (max {MAX_ARCHIVE_SIZE})")
        return result

    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        result.errors.append("Invalid zip file")
        return result

    members = zf.namelist()
    if len(members) > MAX_FILES:
        result.errors.append(f"Too many files: {len(members)} (max {MAX_FILES})")
        return result

    for name in members:
        if _is_zip_slip(name):
            result.errors.append(f"Zip-slip attack detected: {name}")
            return result

    total_size = 0
    files: dict[str, str] = {}
    skill_md_content = ""

    for info in zf.infolist():
        if info.is_dir():
            continue

        if info.file_size > MAX_FILE_SIZE:
            result.errors.append(f"File too large: {info.filename} ({info.file_size} bytes)")
            return result

        total_size += info.file_size
        if total_size > MAX_TOTAL_EXTRACTED:
            result.errors.append(f"Total extracted size exceeds limit ({MAX_TOTAL_EXTRACTED} bytes)")
            return result

        clean_name = _clean_path(info.filename)
        content = zf.read(info.filename)

        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            result.errors.append(f"Non-text file found: {clean_name}")
            return result

        files[clean_name] = text

        if clean_name.lower() == "skill.md" or clean_name.lower().endswith("/skill.md"):
            skill_md_content = text

    zf.close()

    if not skill_md_content:
        result.errors.append("Missing SKILL.md — every skill must have a SKILL.md with YAML frontmatter")
        return result

    return _validate_skill_md(skill_md_content, files)


def validate_folder(files: dict[str, str]) -> SkillValidationResult:
    skill_md = files.get("SKILL.md", "")
    if not skill_md:
        result = SkillValidationResult()
        result.errors.append("Missing SKILL.md")
        return result
    return _validate_skill_md(skill_md, files)


def _validate_skill_md(content: str, files: dict[str, str]) -> SkillValidationResult:
    result = SkillValidationResult(files=files)

    frontmatter, body = _parse_frontmatter(content)
    if not frontmatter:
        result.errors.append("SKILL.md must start with YAML frontmatter (--- delimited)")
        return result

    fm = _parse_yaml_simple(frontmatter)

    if not fm.get("name"):
        result.errors.append("Frontmatter missing required field: name")
    if not fm.get("description"):
        result.errors.append("Frontmatter missing required field: description")

    if result.errors:
        return result

    parsed = SkillFrontmatter(
        name=str(fm.get("name", "")),
        description=str(fm.get("description", "")),
        version=str(fm.get("version", "1.0")),
        author=str(fm.get("author", "")),
        tools=fm.get("tools", []) if isinstance(fm.get("tools"), list) else [],
        needs_internet=bool(fm.get("needs_internet", False)),
    )

    name = parsed.name
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9_-]{0,49}$", name):
        result.errors.append("Skill name must be 1-50 alphanumeric characters, starting with a letter")
        return result

    result.valid = True
    result.name = parsed.name
    result.description = parsed.description
    result.frontmatter = parsed
    result.system_prompt = body.strip()

    for file_content in files.values():
        for kw in INTERNET_KEYWORDS:
            if kw in file_content:
                result.warnings.append(f"Skill may need internet access (found '{kw}')")
                parsed.needs_internet = True
                break

    return result


def _is_zip_slip(name: str) -> bool:
    cleaned = PurePosixPath(name)
    try:
        cleaned.relative_to(".")
    except ValueError:
        pass

    parts = name.replace("\\", "/").split("/")
    for part in parts:
        if part == "..":
            return True

    if name.startswith("/") or name.startswith("\\"):
        return True

    resolved = os.path.normpath(name)
    if resolved.startswith("..") or os.path.isabs(resolved):
        return True

    return False


def _clean_path(name: str) -> str:
    parts = name.replace("\\", "/").split("/")
    if len(parts) > 1 and parts[0]:
        return "/".join(parts[1:])
    return name


def _parse_frontmatter(content: str) -> tuple[str, str]:
    if not content.startswith("---"):
        return "", content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return "", content

    return parts[1].strip(), parts[2].strip()


def _parse_yaml_simple(text: str) -> dict:
    result: dict = {}
    current_list_key = ""

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if stripped.startswith("- ") and current_list_key:
            if not isinstance(result.get(current_list_key), list):
                result[current_list_key] = []
            result[current_list_key].append(stripped[2:].strip().strip('"').strip("'"))
            continue

        if ":" in stripped:
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            current_list_key = key

            if value.lower() in ("true", "yes"):
                result[key] = True
            elif value.lower() in ("false", "no"):
                result[key] = False
            elif value:
                result[key] = value
            else:
                result[key] = []
        else:
            current_list_key = ""

    return result
