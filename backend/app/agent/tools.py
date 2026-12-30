from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict
from typing import Any

from ..adapters.workspace.local_workspace import LocalWorkspace
from ..domain.interfaces.workspace import CommandRequest

log = logging.getLogger(__name__)

TOOL_DEFINITIONS = [
    {
        "name": "list_dir",
        "description": "List files and directories at a path relative to the workspace root.",
        "parameters": {"path": {"type": "string", "default": ""}},
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file. Path is relative to workspace root.",
        "parameters": {
            "path": {"type": "string", "required": True},
            "max_lines": {"type": "integer", "default": 500},
        },
    },
    {
        "name": "search_text",
        "description": "Search for text across indexed files. Returns matching lines with context.",
        "parameters": {
            "query": {"type": "string", "required": True},
            "file_glob": {"type": "string", "default": "*"},
        },
    },
    {
        "name": "find_symbol",
        "description": "Find definitions of a symbol (function, class, variable) by name.",
        "parameters": {"name": {"type": "string", "required": True}},
    },
    {
        "name": "write_file",
        "description": "Write content to a file. Returns a diff for approval before applying.",
        "parameters": {
            "path": {"type": "string", "required": True},
            "content": {"type": "string", "required": True},
        },
    },
    {
        "name": "edit_file",
        "description": "Edit a file by replacing exact text. The old_text must appear exactly once.",
        "parameters": {
            "path": {"type": "string", "required": True},
            "old_text": {"type": "string", "required": True},
            "new_text": {"type": "string", "required": True},
        },
    },
    {
        "name": "run_command",
        "description": "Run a shell command in the workspace. Requires approval.",
        "parameters": {
            "command": {"type": "string", "required": True},
            "timeout": {"type": "integer", "default": 30},
        },
    },
    {
        "name": "git_status",
        "description": "Show git status of the workspace.",
        "parameters": {},
    },
    {
        "name": "git_diff",
        "description": "Show git diff of the workspace.",
        "parameters": {},
    },
    {
        "name": "run_tests",
        "description": "Run the project's test suite. Auto-detects the test runner.",
        "parameters": {"command": {"type": "string", "default": ""}},
    },
]

TOOLS_REQUIRING_APPROVAL = {"write_file", "edit_file", "run_command"}


def parse_file_mentions(text: str) -> list[str]:
    return re.findall(r"@file\(([^)]+)\)", text)


async def execute_tool(workspace: LocalWorkspace, name: str, args: dict[str, Any]) -> dict:
    try:
        if name == "list_dir":
            entries = await workspace.list_dir(args.get("path", ""))
            return {"entries": [asdict(e) for e in entries]}

        elif name == "read_file":
            content = await workspace.read_file(args["path"], args.get("max_lines", 500))
            return {"content": content}

        elif name == "search_text":
            results = await workspace.search_text(args["query"], args.get("file_glob", "*"))
            return {"results": [asdict(r) for r in results]}

        elif name == "find_symbol":
            symbols = await workspace.find_symbol(args["name"])
            return {"symbols": [asdict(s) for s in symbols]}

        elif name == "write_file":
            diff = await workspace.write_file(args["path"], args["content"])
            return {"diff": asdict(diff), "requires_approval": True}

        elif name == "edit_file":
            diff = await workspace.edit_file(args["path"], args["old_text"], args["new_text"])
            return {"diff": asdict(diff), "requires_approval": True}

        elif name == "run_command":
            result = await workspace.run_command(CommandRequest(
                command=args["command"],
                cwd=str(workspace.root),
                timeout=args.get("timeout", 30),
            ))
            return {"result": asdict(result)}

        elif name == "git_status":
            status = await workspace.git_status()
            return {"status": status}

        elif name == "git_diff":
            diff = await workspace.git_diff()
            return {"diff": diff}

        elif name == "run_tests":
            result = await workspace.run_tests(args.get("command", ""))
            return {"result": asdict(result)}

        else:
            return {"error": f"Unknown tool: {name}"}

    except PermissionError as e:
        return {"error": f"Permission denied: {e}"}
    except FileNotFoundError as e:
        return {"error": f"File not found: {e}"}
    except ValueError as e:
        return {"error": f"Invalid input: {e}"}
    except Exception as e:
        log.exception("Tool execution error: %s", name)
        return {"error": f"Tool error: {e}"}


def build_tool_call_json(name: str, args: dict) -> str:
    return json.dumps({"tool": name, "arguments": args})


def parse_tool_call(text: str) -> tuple[str, dict] | None:
    patterns = [
        re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL),
        re.compile(r"(\{\"tool\".*?\})", re.DOTALL),
    ]
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            try:
                data = json.loads(match.group(1))
                if "tool" in data:
                    return data["tool"], data.get("arguments", {})
            except json.JSONDecodeError:
                continue
    return None
