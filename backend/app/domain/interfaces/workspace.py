from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum


class ToolCallStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentStepType(str, Enum):
    PLAN = "plan"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    MESSAGE = "message"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class FileEntry:
    path: str
    relative_path: str
    is_dir: bool
    size: int = 0
    language: str = ""
    indexed: bool = False


@dataclass
class SearchResult:
    file: str
    line: int
    column: int
    text: str
    context_before: list[str] = field(default_factory=list)
    context_after: list[str] = field(default_factory=list)


@dataclass
class SymbolInfo:
    name: str
    kind: str
    file: str
    line: int
    signature: str = ""


@dataclass
class DiffEntry:
    file: str
    action: str
    old_content: str = ""
    new_content: str = ""
    hunks: list[dict] = field(default_factory=list)


@dataclass
class CommandRequest:
    command: str
    cwd: str
    timeout: int = 30
    max_output: int = 50000


@dataclass
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False


@dataclass
class TaskBackup:
    task_id: str
    files: dict[str, str] = field(default_factory=dict)


@dataclass
class AgentStep:
    step_type: AgentStepType
    content: str
    tool_name: str = ""
    tool_args: dict = field(default_factory=dict)
    tool_result: str = ""
    status: ToolCallStatus = ToolCallStatus.PENDING
    requires_approval: bool = False


class Workspace(ABC):
    @abstractmethod
    async def set_directory(self, path: str, user_id: str) -> bool:
        """Validate and set the working directory. Returns True if allowed."""

    @abstractmethod
    async def index(self, incremental: bool = False) -> int:
        """Index files in the workspace. Returns count of indexed files."""

    @abstractmethod
    async def list_dir(self, relative_path: str = "") -> list[FileEntry]:
        """List directory contents."""

    @abstractmethod
    async def read_file(self, relative_path: str, max_lines: int = 500) -> str:
        """Read file contents. Refuses paths outside workspace."""

    @abstractmethod
    async def search_text(self, query: str, file_glob: str = "*") -> list[SearchResult]:
        """Search for text across indexed files."""

    @abstractmethod
    async def find_symbol(self, name: str) -> list[SymbolInfo]:
        """Find symbol definitions (functions, classes, variables)."""

    @abstractmethod
    async def write_file(self, relative_path: str, content: str) -> DiffEntry:
        """Write file, returning diff for approval."""

    @abstractmethod
    async def edit_file(self, relative_path: str, old_text: str, new_text: str) -> DiffEntry:
        """Edit file by replacing text, returning diff for approval."""

    @abstractmethod
    async def apply_diff(self, diff: DiffEntry) -> bool:
        """Apply an approved diff."""

    @abstractmethod
    async def run_command(self, request: CommandRequest) -> CommandResult:
        """Execute a command in the workspace."""

    @abstractmethod
    async def git_status(self) -> str:
        """Get git status of the workspace."""

    @abstractmethod
    async def git_diff(self) -> str:
        """Get git diff of the workspace."""

    @abstractmethod
    async def run_tests(self, command: str = "") -> CommandResult:
        """Run tests in the workspace."""

    @abstractmethod
    async def backup_files(self, task_id: str, files: list[str]) -> TaskBackup:
        """Backup files before modification for undo."""

    @abstractmethod
    async def restore_backup(self, backup: TaskBackup) -> bool:
        """Restore files from a backup (undo)."""
