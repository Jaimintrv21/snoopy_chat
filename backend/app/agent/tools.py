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
        "name": "get_time",
        "description": "Get the current date, time, and day of the week.",
        "parameters": {},
    },
    {
        "name": "list_tasks",
        "description": "List the user's tasks. Optionally filter by status (pending, completed) or date range.",
        "parameters": {
            "status": {"type": "string", "default": ""},
            "from_date": {"type": "string", "default": ""},
            "to_date": {"type": "string", "default": ""},
        },
    },
    {
        "name": "create_task",
        "description": "Create a task with a title, optional description, due date (YYYY-MM-DD), time (HH:MM), reminder datetime (ISO format), and priority (low/medium/high).",
        "parameters": {
            "title": {"type": "string", "required": True},
            "description": {"type": "string", "default": ""},
            "due_date": {"type": "string", "default": ""},
            "due_time": {"type": "string", "default": ""},
            "reminder_at": {"type": "string", "default": ""},
            "priority": {"type": "string", "default": "medium"},
            "tags": {"type": "array", "default": []},
        },
    },
    {
        "name": "update_task",
        "description": "Update a task by its task_id. Can change title, status, priority, due_date, due_time, reminder_at.",
        "parameters": {
            "task_id": {"type": "string", "required": True},
            "title": {"type": "string"},
            "status": {"type": "string"},
            "priority": {"type": "string"},
            "due_date": {"type": "string"},
            "due_time": {"type": "string"},
            "reminder_at": {"type": "string"},
        },
    },
    {
        "name": "delete_task",
        "description": "Delete a task by its task_id.",
        "parameters": {"task_id": {"type": "string", "required": True}},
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

        elif name == "get_time":
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            return {
                "utc": now.isoformat(),
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S"),
                "day": now.strftime("%A"),
            }

        elif name == "list_tasks":
            if not hasattr(workspace, "_task_repo") or not workspace._task_repo:
                return {"error": "Task system not available"}
            tasks, total = await workspace._task_repo.list_tasks(
                workspace._user_id or "",
                args.get("status", ""),
                args.get("from_date", ""),
                args.get("to_date", ""),
            )
            return {"tasks": tasks, "total": total}

        elif name == "create_task":
            if not hasattr(workspace, "_task_repo") or not workspace._task_repo:
                return {"error": "Task system not available"}
            task = await workspace._task_repo.create(
                user_id=workspace._user_id or "",
                title=args["title"],
                description=args.get("description", ""),
                due_date=args.get("due_date") or None,
                due_time=args.get("due_time") or None,
                reminder_at=args.get("reminder_at") or None,
                priority=args.get("priority", "medium"),
                tags=args.get("tags", []),
            )
            return {"task": task}

        elif name == "update_task":
            if not hasattr(workspace, "_task_repo") or not workspace._task_repo:
                return {"error": "Task system not available"}
            updates = {k: v for k, v in args.items() if k != "task_id" and v}
            task = await workspace._task_repo.update(args["task_id"], workspace._user_id or "", updates)
            return {"task": task} if task else {"error": "Task not found"}

        elif name == "delete_task":
            if not hasattr(workspace, "_task_repo") or not workspace._task_repo:
                return {"error": "Task system not available"}
            ok = await workspace._task_repo.delete(args["task_id"], workspace._user_id or "")
            return {"ok": ok}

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
