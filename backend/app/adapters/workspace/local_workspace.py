from __future__ import annotations

import asyncio
import difflib
import logging
import os
import shutil
import uuid
from pathlib import Path

from ...domain.interfaces.workspace import (
    Workspace, FileEntry, SearchResult, SymbolInfo, DiffEntry,
    CommandRequest, CommandResult, TaskBackup,
)
from .indexer import FileIndex, detect_language

log = logging.getLogger(__name__)


class LocalWorkspace(Workspace):
    def __init__(self, backup_dir: str = ""):
        self._root: Path | None = None
        self._index: FileIndex | None = None
        self._backup_dir = Path(backup_dir) if backup_dir else None
        self._backups: dict[str, TaskBackup] = {}
        self._allowed_dirs: dict[str, set[str]] = {}

    @property
    def root(self) -> Path:
        if not self._root:
            raise RuntimeError("No workspace directory set")
        return self._root

    def _resolve_safe(self, relative_path: str) -> Path:
        cleaned = relative_path.replace("\\", "/").strip("/")
        resolved = (self.root / cleaned).resolve()
        if not str(resolved).startswith(str(self.root)):
            raise PermissionError(f"Path escapes workspace: {relative_path}")
        return resolved

    async def set_directory(self, path: str, user_id: str) -> bool:
        target = Path(path).resolve()
        if not target.is_dir():
            return False

        for part in target.parts:
            if part.startswith(".."):
                return False

        if user_id in self._allowed_dirs and self._allowed_dirs[user_id]:
            allowed = False
            for allowed_dir in self._allowed_dirs[user_id]:
                if str(target).startswith(allowed_dir):
                    allowed = True
                    break
            if not allowed:
                return False

        self._root = target
        self._index = FileIndex(target)
        log.info("Workspace set to %s by user %s", target, user_id,
                 extra={"component": "workspace", "event": "set_directory"})
        return True

    def set_allowed_dirs(self, user_id: str, dirs: set[str]) -> None:
        self._allowed_dirs[user_id] = dirs

    async def index(self, incremental: bool = False) -> int:
        if not self._index:
            raise RuntimeError("No workspace directory set")
        return self._index.index(incremental)

    async def list_dir(self, relative_path: str = "") -> list[FileEntry]:
        target = self._resolve_safe(relative_path) if relative_path else self.root
        if not target.is_dir():
            return []

        entries = []
        try:
            for item in sorted(target.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower())):
                rel = str(item.relative_to(self.root)).replace("\\", "/")
                entries.append(FileEntry(
                    path=str(item),
                    relative_path=rel,
                    is_dir=item.is_dir(),
                    size=item.stat().st_size if item.is_file() else 0,
                    language=detect_language(item.name) if item.is_file() else "",
                ))
        except PermissionError:
            pass
        return entries

    async def read_file(self, relative_path: str, max_lines: int = 500) -> str:
        target = self._resolve_safe(relative_path)
        if not target.is_file():
            raise FileNotFoundError(f"Not a file: {relative_path}")

        content = target.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines(keepends=True)
        if len(lines) > max_lines:
            truncated = "".join(lines[:max_lines])
            truncated += f"\n... ({len(lines) - max_lines} more lines truncated)"
            return truncated
        return content

    async def search_text(self, query: str, file_glob: str = "*") -> list[SearchResult]:
        if not self._index:
            raise RuntimeError("Workspace not indexed")
        raw = self._index.search(query, file_glob)
        return [SearchResult(
            file=r["file"], line=r["line"], column=r["column"],
            text=r["text"],
            context_before=r.get("context_before", []),
            context_after=r.get("context_after", []),
        ) for r in raw]

    async def find_symbol(self, name: str) -> list[SymbolInfo]:
        if not self._index:
            raise RuntimeError("Workspace not indexed")
        raw = self._index.find_symbols(name)
        return [SymbolInfo(
            name=r["name"], kind=r["kind"], file=r["file"],
            line=r["line"], signature=r.get("signature", ""),
        ) for r in raw]

    async def write_file(self, relative_path: str, content: str) -> DiffEntry:
        target = self._resolve_safe(relative_path)
        old_content = ""
        action = "create"
        if target.exists():
            old_content = target.read_text(encoding="utf-8", errors="replace")
            action = "modify"

        diff_lines = list(difflib.unified_diff(
            old_content.splitlines(keepends=True),
            content.splitlines(keepends=True),
            fromfile=f"a/{relative_path}",
            tofile=f"b/{relative_path}",
            lineterm="",
        ))

        return DiffEntry(
            file=relative_path,
            action=action,
            old_content=old_content,
            new_content=content,
            hunks=[{"diff": "\n".join(diff_lines)}],
        )

    async def edit_file(self, relative_path: str, old_text: str, new_text: str) -> DiffEntry:
        target = self._resolve_safe(relative_path)
        if not target.is_file():
            raise FileNotFoundError(f"Not a file: {relative_path}")

        content = target.read_text(encoding="utf-8", errors="replace")
        if old_text not in content:
            raise ValueError(f"Text to replace not found in {relative_path}")

        count = content.count(old_text)
        if count > 1:
            raise ValueError(f"Text to replace occurs {count} times in {relative_path} — must be unique")

        new_content = content.replace(old_text, new_text, 1)
        return await self.write_file(relative_path, new_content)

    async def apply_diff(self, diff: DiffEntry) -> bool:
        target = self._resolve_safe(diff.file)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(diff.new_content, encoding="utf-8")

        if self._index:
            self._index.index(incremental=True)

        log.info("Applied diff to %s", diff.file,
                 extra={"component": "workspace", "event": "apply_diff"})
        return True

    async def run_command(self, request: CommandRequest) -> CommandResult:
        cwd = self._resolve_safe("") if not request.cwd else Path(request.cwd).resolve()
        if not str(cwd).startswith(str(self.root)):
            raise PermissionError("Command cwd must be within workspace")

        try:
            proc = await asyncio.create_subprocess_shell(
                request.command,
                cwd=str(cwd),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(), timeout=request.timeout
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return CommandResult(
                    exit_code=-1, stdout="", stderr="Command timed out",
                    timed_out=True,
                )

            stdout = stdout_bytes.decode("utf-8", errors="replace")[:request.max_output]
            stderr = stderr_bytes.decode("utf-8", errors="replace")[:request.max_output]

            return CommandResult(
                exit_code=proc.returncode or 0,
                stdout=stdout,
                stderr=stderr,
            )
        except Exception as e:
            return CommandResult(exit_code=-1, stdout="", stderr=str(e))

    async def git_status(self) -> str:
        result = await self.run_command(CommandRequest(
            command="git status --porcelain", cwd=str(self.root),
        ))
        return result.stdout if result.exit_code == 0 else result.stderr

    async def git_diff(self) -> str:
        result = await self.run_command(CommandRequest(
            command="git diff", cwd=str(self.root),
        ))
        return result.stdout if result.exit_code == 0 else result.stderr

    async def run_tests(self, command: str = "") -> CommandResult:
        if not command:
            if (self.root / "package.json").exists():
                command = "npm test"
            elif (self.root / "pytest.ini").exists() or (self.root / "pyproject.toml").exists():
                command = "python -m pytest -x --tb=short"
            elif (self.root / "Cargo.toml").exists():
                command = "cargo test"
            else:
                command = "echo 'No test runner detected'"

        return await self.run_command(CommandRequest(
            command=command, cwd=str(self.root), timeout=120,
        ))

    async def backup_files(self, task_id: str, files: list[str]) -> TaskBackup:
        backup = TaskBackup(task_id=task_id)
        for rel_path in files:
            target = self._resolve_safe(rel_path)
            if target.is_file():
                backup.files[rel_path] = target.read_text(encoding="utf-8", errors="replace")

        if self._backup_dir:
            backup_path = self._backup_dir / task_id
            backup_path.mkdir(parents=True, exist_ok=True)
            for rel_path, content in backup.files.items():
                dest = backup_path / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(content, encoding="utf-8")

        self._backups[task_id] = backup
        log.info("Backed up %d files for task %s", len(backup.files), task_id,
                 extra={"component": "workspace", "event": "backup"})
        return backup

    async def restore_backup(self, backup: TaskBackup) -> bool:
        for rel_path, content in backup.files.items():
            target = self._resolve_safe(rel_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        if self._index:
            self._index.index(incremental=True)

        log.info("Restored %d files from task %s", len(backup.files), backup.task_id,
                 extra={"component": "workspace", "event": "restore"})
        return True

    def get_backup(self, task_id: str) -> TaskBackup | None:
        return self._backups.get(task_id)
