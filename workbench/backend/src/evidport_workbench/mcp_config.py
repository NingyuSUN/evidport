"""Local stdio client configurations. JSON string quoting is also valid for TOML basic strings."""

import json
import sys
from pathlib import Path
from typing import Any

from .models import MCPConfig


def configurations(root: Path, python: str | None = None) -> MCPConfig:
    python = python or sys.executable
    servers: dict[str, dict[str, Any]] = {
        "evidport": {
            "command": python,
            "args": [
                "-m",
                "evidport.mcp_server",
                "--project-config",
                str(root / "examples/evidport-project.json"),
            ],
        },
        "bioai-evidence-validator": {
            "command": python,
            "args": ["-m", "evidport_workbench.mcp_adapter"],
            "env": {
                "PYTHONPATH": str(root / "backend/src"),
                "EVIDPORT_WORK_DIR": str(root / ".workbench/tmp"),
            },
        },
    }
    config = json.dumps({"mcpServers": servers}, indent=2)
    sections = []
    for name, server in servers.items():
        lines = [
            f"[mcp_servers.{name}]",
            f"command = {json.dumps(server['command'])}",
            f"args = {json.dumps(server['args'])}",
        ]
        env = server.get("env")
        if isinstance(env, dict):
            lines.append(f"[mcp_servers.{name}.env]")
            lines.extend(f"{key} = {json.dumps(value)}" for key, value in env.items())
        sections.append("\n".join(lines))
    return MCPConfig(claude_desktop=config, codex_cli="\n\n".join(sections), cursor=config)
