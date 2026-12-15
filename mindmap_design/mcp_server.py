"""Minimal, dependency-free MCP server (stdio, JSON-RPC 2.0) exposing the mindmap CLI as tools.

Run: ``python -m mindmap_design.mcp_server``. Tools: ``mindmap_build``, ``mindmap_query``,
``mindmap_flow``. Scanned code is never imported or executed (same guarantees as the CLI).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cli import main as cli_main

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
MAX_OUTPUT_CHARS = 16000

_PROJECT = {"type": "string", "description": "Project directory (default: current directory)"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "mindmap_build",
        "description": "Scan a project and write mindmap/architecture HTML, Markdown docs and code_graph.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": {"type": "string", "description": "Output directory (default: mindmap-out)"},
            },
        },
    },
    {
        "name": "mindmap_query",
        "description": "Look up callers of a symbol, dependencies of a file, or details of a file in the code graph.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["callers", "deps", "file"]},
                "target": {"type": "string", "description": "Symbol name or file path"},
                "project": _PROJECT,
                "limit": {"type": "integer", "description": "Max caller entries to return (default: 40, max: 200)"},
            },
            "required": ["kind", "target"],
        },
    },
    {
        "name": "mindmap_flow",
        "description": "Control-flow analysis of a Python file: returns CFG and static bug flags as JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "Python source file"},
                "function": {"type": "string", "description": "Optional function or Class.method"},
            },
            "required": ["file"],
        },
    },
]


def _run_cli(argv: list[str], max_chars: int = MAX_OUTPUT_CHARS) -> str:
    """Run the CLI in-process, capturing stdout/stderr so the JSON-RPC stream stays clean."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli_main(argv)
        except SystemExit as exc:  # argparse errors
            code = exc.code if isinstance(exc.code, int) else 1
    text = (out.getvalue() + err.getvalue()).strip()
    if code:
        raise RuntimeError(text or f"command failed with exit code {code}")
    if len(text) > max_chars:
        cut = text.rfind("\n", 0, max_chars)
        if cut < max_chars // 2:
            cut = max_chars
        omitted = len(text) - cut
        text = text[:cut].rstrip() + f"\n... [truncated: {omitted} chars omitted]"
    return text or "ok"


def _resolve_confined(value: str, root: Path | None = None) -> str:
    """Resolve ``value`` inside ``root``, ``MINDMAP_MCP_ROOT``, or CWD (set ``*`` to disable)."""
    if root is not None:
        effective_root = root
    else:
        env_root = os.environ.get("MINDMAP_MCP_ROOT", "").strip()
        if env_root == "*":
            return value
        effective_root = Path(env_root) if env_root else Path.cwd()
    base = effective_root.resolve()
    raw = Path(value)
    target = (raw if raw.is_absolute() else base / raw).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"path escapes workspace root: {value}")
    return str(target)


def call_tool(name: str, args: dict[str, Any], workspace_root: Path | None = None) -> str:
    if name == "mindmap_build":
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        output = _resolve_confined(str(args.get("output") or "mindmap-out"), workspace_root)
        argv = ["build", project, "-o", output, "--docs", "--cache"]
    elif name == "mindmap_query":
        if args.get("kind") not in ("callers", "deps", "file") or not args.get("target"):
            raise ValueError("'kind' (callers|deps|file) and 'target' are required")
        limit = max(1, min(200, int(args.get("limit") or 40)))
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        argv = ["query", args["kind"], str(args["target"]), "-p", project, "--limit", str(limit)]
    elif name == "mindmap_flow":
        if not args.get("file"):
            raise ValueError("'file' is required")
        file_path = _resolve_confined(str(args["file"]), workspace_root)
        argv = ["flow", file_path]
        if args.get("function"):
            argv.append(str(args["function"]))
        argv.append("--json")
    else:
        raise ValueError(f"unknown tool: {name}")
    return _run_cli(argv)


def handle(msg: Any) -> dict[str, Any] | list[dict[str, Any]] | None:
    """Handle one JSON-RPC message or batch; return a response (None for notifications)."""
    if isinstance(msg, list):
        if not msg:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        out = [r for r in (handle(item) for item in msg) if r is not None]
        return out or None
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}

    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # notification (e.g. notifications/initialized)
        return None

    def ok(result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def fail(code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}

    if method == "initialize":
        requested = (msg.get("params") or {}).get("protocolVersion")
        version = requested if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS else PROTOCOL_VERSION
        return ok({
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "mindmap-design", "version": __version__},
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            text = call_tool(params.get("name", ""), params.get("arguments") or {})
            return ok({"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as exc:  # noqa: BLE001 — tool errors are reported in-band
            return ok({"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True})
    return fail(-32601, f"method not found: {method}")


def serve() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line))
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
