from __future__ import annotations

import logging
import os
import re
from pathlib import Path, PurePosixPath

log = logging.getLogger(__name__)

BINARY_EXTENSIONS = frozenset({
    ".exe", ".dll", ".so", ".dylib", ".bin", ".obj", ".o", ".a", ".lib",
    ".pyc", ".pyo", ".class", ".jar", ".war",
    ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg", ".webp",
    ".mp3", ".mp4", ".wav", ".avi", ".mov", ".mkv", ".flac",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".db", ".sqlite", ".sqlite3", ".mdb",
    ".gguf", ".safetensors", ".pt", ".pth", ".onnx",
})

SECRET_PATTERNS = [
    re.compile(r"\.env(\.[a-z]+)?$", re.I),
    re.compile(r"secrets?\.(json|yaml|yml|toml|env)$", re.I),
    re.compile(r"credentials?\.(json|yaml|yml)$", re.I),
    re.compile(r"\.pem$", re.I),
    re.compile(r"\.key$", re.I),
    re.compile(r"id_rsa", re.I),
    re.compile(r"\.p12$", re.I),
    re.compile(r"\.pfx$", re.I),
]

MAX_FILE_SIZE = 2 * 1024 * 1024  # 2 MB

LANGUAGE_MAP = {
    ".py": "python", ".js": "javascript", ".ts": "typescript",
    ".tsx": "typescriptreact", ".jsx": "javascriptreact",
    ".java": "java", ".c": "c", ".cpp": "cpp", ".h": "c",
    ".cs": "csharp", ".go": "go", ".rs": "rust", ".rb": "ruby",
    ".php": "php", ".swift": "swift", ".kt": "kotlin",
    ".scala": "scala", ".r": "r", ".R": "r",
    ".html": "html", ".css": "css", ".scss": "scss",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml",
    ".toml": "toml", ".xml": "xml", ".md": "markdown",
    ".sh": "bash", ".bat": "batch", ".ps1": "powershell",
    ".sql": "sql", ".graphql": "graphql",
    ".dockerfile": "dockerfile", ".tf": "hcl",
}


def detect_language(path: str) -> str:
    ext = Path(path).suffix.lower()
    name = Path(path).name.lower()
    if name == "dockerfile":
        return "dockerfile"
    if name == "makefile":
        return "makefile"
    return LANGUAGE_MAP.get(ext, "")


def is_binary(path: str) -> bool:
    return Path(path).suffix.lower() in BINARY_EXTENSIONS


def is_secret(path: str) -> bool:
    name = Path(path).name
    return any(p.search(name) for p in SECRET_PATTERNS)


def parse_gitignore(gitignore_path: Path) -> list[re.Pattern]:
    patterns = []
    if not gitignore_path.exists():
        return patterns
    for line in gitignore_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        regex = gitignore_to_regex(line)
        if regex:
            patterns.append(re.compile(regex))
    return patterns


def gitignore_to_regex(pattern: str) -> str:
    negate = pattern.startswith("!")
    if negate:
        pattern = pattern[1:]
    pattern = pattern.rstrip("/")

    parts = []
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "*":
            if i + 1 < len(pattern) and pattern[i + 1] == "*":
                parts.append(".*")
                i += 2
                if i < len(pattern) and pattern[i] == "/":
                    i += 1
                continue
            parts.append("[^/]*")
        elif c == "?":
            parts.append("[^/]")
        elif c == "[":
            j = pattern.index("]", i + 1) if "]" in pattern[i + 1:] else len(pattern)
            parts.append(pattern[i:j + 1])
            i = j
        elif c in r"\.+^${}()|":
            parts.append("\\" + c)
        else:
            parts.append(c)
        i += 1

    regex = "".join(parts)
    if "/" not in pattern:
        regex = "(.*/)?" + regex
    regex = "^" + regex + "(/.*)?$"
    return regex


def is_ignored(relative_path: str, patterns: list[re.Pattern]) -> bool:
    posix_path = PurePosixPath(relative_path).as_posix()
    for p in patterns:
        if p.match(posix_path):
            return True
    return False


ALWAYS_IGNORE = {
    "node_modules", ".git", "__pycache__", ".venv", "venv",
    ".tox", ".pytest_cache", ".mypy_cache", "dist", "build",
    ".next", ".nuxt", "coverage", ".idea", ".vscode",
    "target", "out", ".gradle", ".cache",
}


class FileIndex:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.files: dict[str, dict] = {}
        self._gitignore_patterns: list[re.Pattern] = []

    def _load_gitignore(self) -> None:
        self._gitignore_patterns = parse_gitignore(self.root / ".gitignore")

    def index(self, incremental: bool = False) -> int:
        if not incremental:
            self.files.clear()
        self._load_gitignore()

        count = 0
        for entry in self._walk(self.root, ""):
            rel = entry["relative_path"]
            if incremental and rel in self.files:
                if self.files[rel].get("mtime") == entry.get("mtime"):
                    continue
            self.files[rel] = entry
            count += 1

        log.info("Indexed %d files in %s", count, self.root,
                 extra={"component": "workspace", "event": "index"})
        return count

    def _walk(self, directory: Path, prefix: str):
        try:
            entries = sorted(directory.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
        except PermissionError:
            return

        for entry in entries:
            name = entry.name
            rel = f"{prefix}/{name}" if prefix else name

            if name in ALWAYS_IGNORE:
                continue
            if name.startswith(".") and name not in (".gitignore", ".env.example"):
                continue
            if is_ignored(rel, self._gitignore_patterns):
                continue

            if entry.is_dir():
                yield from self._walk(entry, rel)
            elif entry.is_file():
                if is_binary(name) or is_secret(name):
                    continue
                try:
                    stat = entry.stat()
                except OSError:
                    continue
                if stat.st_size > MAX_FILE_SIZE:
                    continue

                yield {
                    "relative_path": rel,
                    "absolute_path": str(entry),
                    "size": stat.st_size,
                    "mtime": stat.st_mtime,
                    "language": detect_language(name),
                }

    def search(self, query: str, file_glob: str = "*") -> list[dict]:
        results = []
        query_lower = query.lower()
        import fnmatch

        for rel, info in self.files.items():
            if file_glob != "*" and not fnmatch.fnmatch(rel, file_glob):
                continue
            try:
                content = Path(info["absolute_path"]).read_text(encoding="utf-8", errors="ignore")
            except (OSError, UnicodeDecodeError):
                continue

            for i, line in enumerate(content.splitlines()):
                if query_lower in line.lower():
                    lines = content.splitlines()
                    results.append({
                        "file": rel,
                        "line": i + 1,
                        "column": line.lower().index(query_lower) + 1,
                        "text": line.strip(),
                        "context_before": [l.strip() for l in lines[max(0, i - 2):i]],
                        "context_after": [l.strip() for l in lines[i + 1:i + 3]],
                    })
                    if len(results) >= 100:
                        return results
        return results

    def find_symbols(self, name: str) -> list[dict]:
        results = []
        name_lower = name.lower()
        symbol_patterns = [
            (re.compile(r"^(?:def|async\s+def)\s+(\w+)"), "function"),
            (re.compile(r"^class\s+(\w+)"), "class"),
            (re.compile(r"^(?:export\s+)?(?:function|const|let|var|class)\s+(\w+)"), "symbol"),
            (re.compile(r"^(?:pub\s+)?(?:fn|struct|enum|trait|impl)\s+(\w+)"), "symbol"),
        ]

        for rel, info in self.files.items():
            try:
                content = Path(info["absolute_path"]).read_text(encoding="utf-8", errors="ignore")
            except (OSError, UnicodeDecodeError):
                continue

            for i, line in enumerate(content.splitlines()):
                for pattern, kind in symbol_patterns:
                    m = pattern.match(line.strip())
                    if m and m.group(1).lower() == name_lower:
                        results.append({
                            "name": m.group(1),
                            "kind": kind,
                            "file": rel,
                            "line": i + 1,
                            "signature": line.strip()[:120],
                        })
        return results
