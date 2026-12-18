"""Minimal, dependency-free MCP server (stdio, JSON-RPC 2.0) exposing the mindmap CLI as tools.

Run: ``python -m mindmap_design.mcp_server``. Tools: ``mindmap_build``, ``mindmap_query``,
``mindmap_flow``, ``mindmap_findings``, ``mindmap_review_context``. Scanned code is never
imported or executed (same guarantees as the CLI).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cli import main as cli_main
from .docs import format_findings, query_findings
from .flow import analyze_python_file
from .query import (
    QUERY_KINDS,
    format_query_result,
    format_review_context,
    load_graph_data,
    query_review_context,
    run_query,
)

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
MAX_OUTPUT_CHARS = 16000

_PROJECT = {
    "type": "string",
    "default": ".",
    "description": "Path to the project root directory (relative to workspace root or absolute path inside it).",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "mindmap_build",
        "description": (
            "Statically scan a project and write the offline 3-tab HTML studio "
            "(mindmap, architecture, flow), module-first Markdown docs, static_findings.md, "
            "static_findings.json, and code_graph.json (plus optional Markdown audit report via "
            "'report'). Use when generating HTML/docs artifacts (including when the user asks to "
            "investigate, review, or audit bottlenecks with mindmap-design and embed findings via "
            "'reviews'), refreshing docs (set refresh_readmes=true to overwrite module README.md files), "
            "or persisting code_graph.json / static_findings.json for repeated queries; for quick "
            "single-symbol lookups, mindmap_query works standalone and mindmap_flow handles single-file "
            "Python CFG JSON. Reads files as text only (never executes code or "
            "follows symlinks), writes/overwrites files inside output (idempotent, cached), "
            "enforces workspace-root confinement, and returns a plain-text build summary "
            "(truncated at 16,000 chars)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": {
                    "type": "string",
                    "default": "mindmap-out",
                    "description": (
                        "Output directory for generated HTML, Markdown docs, and code_graph.json. "
                        "Relative paths resolve inside 'project'."
                    ),
                },
                "lang": {
                    "type": "string",
                    "enum": ["en", "tr"],
                    "default": "en",
                    "description": (
                        "Language for generated UI, docs, and static findings ('en' or 'tr'). "
                        "Defaults to project config or 'en'."
                    ),
                },
                "hotspots": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 20,
                    "description": (
                        "Maximum number of highest-complexity functions included in the Flow Map tab "
                        "(>= 1). Defaults to project config or 20."
                    ),
                },
                "reviews": {
                    "type": "string",
                    "description": (
                        "Optional path to a reviews.json file or directory of module *.json review "
                        "files to embed into HTML and static_findings.md. Relative paths resolve inside 'project'."
                    ),
                },
                "scope": {
                    "type": "string",
                    "description": (
                        "Optional module slug (e.g. 'services') or file glob (e.g. 'src/shop/services/*') "
                        "to write sliced HTML, docs, and static_findings into <output>/scopes/<slug>/ "
                        "while keeping the full project code_graph.json at <output>/code_graph.json."
                    ),
                },
                "report": {
                    "type": "string",
                    "description": (
                        "Optional output path to write a structured Markdown audit report (--report) "
                        "from 'reviews'. Relative paths resolve inside 'project' (workspace-root "
                        "confined). Requires 'reviews' to be provided."
                    ),
                },
                "refresh_readmes": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "Overwrite existing hand-edited module README.md files under docs/modules/. "
                        "When false (default), existing module README.md files are preserved while "
                        "files.md, graph.md, and schema.md are regenerated."
                    ),
                },
                "include_tests": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "Include test files (role='test') in generated maps and static_findings.md. "
                        "When false (default), test files remain indexed in code_graph.json but are "
                        "hidden from maps and static findings."
                    ),
                },
            },
        },
        "annotations": {
            "title": "Build Mindmap & Docs",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "mindmap_query",
        "description": (
            "Standalone read-only query over a project's static code graph — does not require "
            "running mindmap_build first. Supports 'callers' (blast radius), 'callees' "
            "(downstream calls, optional 'depth' 1..5), 'trace' (upstream impact chain, optional "
            "'depth' 1..5), 'deps' (file imports/importers), 'file' (symbols, imports, tables), "
            "'search' (prefixes sym:, doc:, route:, table:, path: or path:line), 'overview' "
            "(compact repo summary; 'target' optional), 'tests_for' (related test files with "
            "confidence), and 'subclasses' (direct/indirect Python subclasses). Automatically "
            "reuses <project>/mindmap-out/code_graph.json when fresh or scans in memory, "
            "enforces workspace-root confinement, and returns plain text (truncated at 16,000 chars)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": list(QUERY_KINDS),
                    "description": (
                        "Query type: 'callers', 'callees', 'deps', 'file', 'search', "
                        "'overview', 'trace', 'tests_for', or 'subclasses'."
                    ),
                },
                "target": {
                    "type": "string",
                    "description": (
                        "Symbol name, file path, or search query (e.g. 'route:/orders', "
                        "'src/app.py:42', 'OrderService'). Optional when kind='overview'."
                    ),
                },
                "project": _PROJECT,
                "depth": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 5,
                    "description": (
                        "Optional traversal depth (1..5) for kind='trace' (default 3) "
                        "and kind='callees' (default 1)."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 40,
                    "description": "Maximum result entries to return (clamped to 1..200).",
                },
            },
            "required": ["kind"],
        },
        "annotations": {
            "title": "Query Code Graph",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "mindmap_flow",
        "description": (
            "Perform AST-based control-flow graph (CFG) and static bug-risk analysis on a "
            "single Python (.py) file. Use to inspect functions for unreachable code, swallowed "
            "exceptions, inconsistent returns, possible infinite loops, deep nesting (>= 4), "
            "or high cyclomatic complexity (>= 10); for cross-file callers, imports, or "
            "non-Python files use mindmap_query or mindmap_build. Read-only and side-effect "
            "free (parses AST without executing code), enforces workspace-root confinement, "
            "and returns valid bounded JSON without raw source_lines (summarizing lower-priority "
            "CFGs when needed to stay within 16,000 chars) or an error on missing/invalid files."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {
                    "type": "string",
                    "description": (
                        "Path to a Python (.py) source file (relative to workspace root or "
                        "absolute path inside it)."
                    ),
                },
                "function": {
                    "type": "string",
                    "description": (
                        "Optional filter for a single function or method (e.g. 'process_order' "
                        "or 'OrderService.cancel'). Omit to analyze all functions in the file."
                    ),
                },
            },
            "required": ["file"],
        },
        "annotations": {
            "title": "Analyze Python Control Flow",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "mindmap_findings",
        "description": (
            "Filter precomputed static bug-risk and maintainability candidates from "
            "static_findings.json without re-parsing Python AST. Requires a prior mindmap_build "
            "(returns a clear error if static_findings.json is missing). Checks per-file freshness "
            "and warns when source files changed since the last build, enforces workspace-root "
            "confinement, and returns compact plain text sorted by severity and cyclomatic "
            "complexity (truncated at 16,000 chars)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": {
                    "type": "string",
                    "default": "mindmap-out",
                    "description": (
                        "Build output directory containing static_findings.json. "
                        "Relative paths resolve inside 'project'."
                    ),
                },
                "scope": {
                    "type": "string",
                    "description": (
                        "Optional filter by module slug (e.g. 'services'), directory prefix, "
                        "or file glob (e.g. 'src/shop/*')."
                    ),
                },
                "flag": {
                    "type": "string",
                    "enum": [
                        "UNREACHABLE_CODE",
                        "INFINITE_LOOP_RISK",
                        "SWALLOWED_EXCEPTION",
                        "INCONSISTENT_RETURN",
                        "DEEP_NESTING",
                        "HIGH_COMPLEXITY",
                    ],
                    "description": "Optional static flag code filter.",
                },
                "min_cc": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Optional minimum cyclomatic complexity threshold (>= 1).",
                },
                "unreviewed_only": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "When true, omit findings whose function/line already matches an entry "
                        "in 'reviews'."
                    ),
                },
                "reviews": {
                    "type": "string",
                    "description": (
                        "Optional path to reviews.json or a directory of module *.json review files for matching "
                        "reviewed functions. Relative paths resolve inside 'project'."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 50,
                    "description": "Maximum number of findings to return (clamped to 1..200).",
                },
                "lang": {
                    "type": "string",
                    "enum": ["en", "tr"],
                    "description": "Output language ('en' or 'tr'). Defaults to static_findings.json language.",
                },
            },
        },
        "annotations": {
            "title": "Query Static Findings",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "mindmap_review_context",
        "description": (
            "Bundle source code slice, callers, related tests (tests_for), and static CFG "
            "findings for one or more symbols in a single read-only call. Uses static_findings.json "
            "when present (never re-parses the full repo) or single-file AST flow analysis, enforces "
            "workspace-root confinement and symlink safety, and returns plain text (truncated at "
            "16,000 chars)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbols": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "maxItems": 10,
                    "description": "List of 1 to 10 symbol names or IDs (e.g. 'OrderService.process_checkout').",
                },
                "project": _PROJECT,
                "output": {
                    "type": "string",
                    "default": "mindmap-out",
                    "description": (
                        "Build output directory containing code_graph.json / static_findings.json. "
                        "Relative paths resolve inside 'project'."
                    ),
                },
                "context_lines": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 50,
                    "default": 5,
                    "description": "Extra context lines before and after each symbol body (0..50).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "default": 15,
                    "description": "Maximum callers and test files per symbol (1..50).",
                },
                "lang": {
                    "type": "string",
                    "enum": ["en", "tr"],
                    "default": "en",
                    "description": "Output language ('en' or 'tr').",
                },
            },
            "required": ["symbols"],
        },
        "annotations": {
            "title": "Get Symbol Review Context",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


def _summarize_flow_fn(fn: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": fn["name"],
        "line": fn["line"],
        "end_line": fn["end_line"],
        "complexity": fn["complexity"],
        "max_depth": fn["max_depth"],
        "node_count": len(fn.get("nodes") or []),
        "edge_count": len(fn.get("edges") or []),
        "findings": fn.get("findings") or [],
        "cfg_omitted": True,
    }


def _format_flow_mcp(file_path: str, func_name: str | None = None, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    data = analyze_python_file(file_path, func_name=func_name)
    funcs = data["functions"]
    base: dict[str, Any] = {
        "file": data["file"],
        "lang": data["lang"],
        "total_functions": len(funcs),
        "functions": funcs,
    }
    text = json.dumps(base, ensure_ascii=False, separators=(",", ":"))
    if len(text) <= max_chars:
        return text

    entries = [_summarize_flow_fn(fn) for fn in funcs]
    for i, fn in enumerate(funcs):
        candidate = list(entries)
        candidate[i] = fn
        trial = json.dumps({**base, "functions": candidate, "truncated": True}, ensure_ascii=False, separators=(",", ":"))
        if len(trial) <= max_chars:
            entries = candidate
        else:
            break

    compact = json.dumps({**base, "functions": entries, "truncated": True}, ensure_ascii=False, separators=(",", ":"))
    if len(compact) <= max_chars:
        return compact

    kept: list[dict[str, Any]] = []
    for entry in entries:
        trial_list = [*kept, entry]
        trial = json.dumps(
            {**base, "functions": trial_list, "truncated": True, "omitted_functions": len(funcs) - len(trial_list)},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        if len(trial) > max_chars:
            break
        kept = trial_list
    return json.dumps(
        {**base, "functions": kept, "truncated": True, "omitted_functions": len(funcs) - len(kept)},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _truncate_text(text: str, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    cut = text.rfind("\n", 0, max_chars)
    if cut < max_chars // 2:
        cut = max_chars
    omitted = len(text) - cut
    return text[:cut].rstrip() + f"\n... [truncated: {omitted} chars omitted]"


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
    return _truncate_text(text, max_chars) or "ok"


def _resolve_confined(value: str, root: Path | str | None = None) -> str:
    """Resolve ``value`` inside ``root``, ``MINDMAP_MCP_ROOT``, or CWD (set ``*`` to disable)."""
    if root is not None:
        if str(root).strip() == "*":
            raw = Path(value)
            return str(raw.resolve()) if raw.is_absolute() else value
        effective_root = Path(root)
    else:
        env_root = os.environ.get("MINDMAP_MCP_ROOT", "").strip()
        if env_root == "*":
            raw = Path(value)
            return str(raw.resolve()) if raw.is_absolute() else value
        effective_root = Path(env_root) if env_root else Path.cwd()
    base = effective_root.resolve()
    raw = Path(value)
    target = (raw if raw.is_absolute() else base / raw).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"path escapes workspace root: {value}")
    return str(target)


def call_tool(name: str, args: dict[str, Any], workspace_root: Path | str | None = None) -> str:
    if name == "mindmap_build":
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        raw_out = str(args.get("output") or "mindmap-out")
        out_candidate = raw_out if Path(raw_out).is_absolute() else str(Path(project) / raw_out)
        try:
            output = _resolve_confined(out_candidate, workspace_root)
        except ValueError:
            raise ValueError(f"path escapes workspace root: {raw_out}") from None
        argv = ["build", project, "-o", output, "--docs", "--cache"]
        if args.get("lang") is not None:
            lang = str(args["lang"])
            if lang not in ("en", "tr"):
                raise ValueError("'lang' must be 'en' or 'tr'")
            argv.extend(["--lang", lang])
        if args.get("hotspots") is not None:
            raw_hotspots = args["hotspots"]
            if isinstance(raw_hotspots, bool) or int(raw_hotspots) < 1:
                raise ValueError("'hotspots' must be a positive integer")
            argv.extend(["--hotspots", str(int(raw_hotspots))])
        if args.get("reviews"):
            raw_reviews = str(args["reviews"])
            rev_candidate = raw_reviews if Path(raw_reviews).is_absolute() else str(Path(project) / raw_reviews)
            try:
                reviews_path = _resolve_confined(rev_candidate, workspace_root)
            except ValueError:
                raise ValueError(f"path escapes workspace root: {raw_reviews}") from None
            argv.extend(["--reviews", reviews_path])
        if args.get("report"):
            if not args.get("reviews"):
                raise ValueError("'report' requires 'reviews' to be provided")
            raw_report = str(args["report"])
            rep_candidate = raw_report if Path(raw_report).is_absolute() else str(Path(project) / raw_report)
            try:
                report_path = _resolve_confined(rep_candidate, workspace_root)
            except ValueError:
                raise ValueError(f"path escapes workspace root: {raw_report}") from None
            argv.extend(["--report", report_path])
        if args.get("scope") is not None:
            scope_val = str(args["scope"]).strip()
            if not scope_val:
                raise ValueError("'scope' must not be empty")
            argv.extend(["--scope", scope_val])
        if args.get("refresh_readmes") is not None:
            raw_refresh = args["refresh_readmes"]
            if not isinstance(raw_refresh, bool):
                raise ValueError("'refresh_readmes' must be a boolean")
            if raw_refresh:
                argv.append("--refresh-readmes")
        if args.get("include_tests") is not None:
            raw_tests = args["include_tests"]
            if not isinstance(raw_tests, bool):
                raise ValueError("'include_tests' must be a boolean")
            if raw_tests:
                argv.append("--include-tests")
    elif name == "mindmap_query":
        kind = args.get("kind")
        if kind not in QUERY_KINDS:
            raise ValueError(f"'kind' must be one of {', '.join(QUERY_KINDS)}")
        raw_target = args.get("target")
        if kind != "overview" and (raw_target is None or not str(raw_target).strip()):
            raise ValueError(f"'target' is required for kind='{kind}'")
        raw_limit = args.get("limit")
        if raw_limit is not None:
            if isinstance(raw_limit, bool):
                raise ValueError("'limit' must be an integer")
            limit = max(1, min(200, int(raw_limit)))
        else:
            limit = 40
        depth_val: int | None = None
        if args.get("depth") is not None:
            raw_depth = args["depth"]
            if isinstance(raw_depth, bool) or int(raw_depth) < 1 or int(raw_depth) > 5:
                raise ValueError("'depth' must be an integer between 1 and 5")
            depth_val = int(raw_depth)
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        data = load_graph_data(project_root=Path(project))
        res = run_query(
            data,
            str(kind),
            str(raw_target) if raw_target is not None else None,
            limit=limit,
            depth=depth_val,
        )
        return _truncate_text(format_query_result(res))
    elif name == "mindmap_flow":
        if not args.get("file"):
            raise ValueError("'file' is required")
        file_path = _resolve_confined(str(args["file"]), workspace_root)
        func_name = str(args["function"]) if args.get("function") else None
        return _format_flow_mcp(file_path, func_name=func_name)
    elif name == "mindmap_findings":
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        raw_out = str(args.get("output") or "mindmap-out")
        out_candidate = raw_out if Path(raw_out).is_absolute() else str(Path(project) / raw_out)
        try:
            output = _resolve_confined(out_candidate, workspace_root)
        except ValueError:
            raise ValueError(f"path escapes workspace root: {raw_out}") from None
        reviews_file: Path | None = None
        if args.get("reviews"):
            raw_reviews = str(args["reviews"])
            rev_candidate = raw_reviews if Path(raw_reviews).is_absolute() else str(Path(project) / raw_reviews)
            try:
                reviews_file = Path(_resolve_confined(rev_candidate, workspace_root))
            except ValueError:
                raise ValueError(f"path escapes workspace root: {raw_reviews}") from None
        flag_val = str(args["flag"]).upper() if args.get("flag") is not None else None
        valid_flags = {
            "UNREACHABLE_CODE", "INFINITE_LOOP_RISK", "SWALLOWED_EXCEPTION",
            "INCONSISTENT_RETURN", "DEEP_NESTING", "HIGH_COMPLEXITY",
        }
        if flag_val is not None and flag_val not in valid_flags:
            raise ValueError(f"invalid flag '{flag_val}'")
        min_cc_val: int | None = None
        if args.get("min_cc") is not None:
            raw_cc = args["min_cc"]
            if isinstance(raw_cc, bool) or int(raw_cc) < 1:
                raise ValueError("'min_cc' must be a positive integer")
            min_cc_val = int(raw_cc)
        unreviewed = False
        if args.get("unreviewed_only") is not None:
            if not isinstance(args["unreviewed_only"], bool):
                raise ValueError("'unreviewed_only' must be a boolean")
            unreviewed = args["unreviewed_only"]
        raw_limit = args.get("limit")
        if raw_limit is not None:
            if isinstance(raw_limit, bool):
                raise ValueError("'limit' must be an integer")
            limit_val = max(1, min(200, int(raw_limit)))
        else:
            limit_val = 50
        lang_val: str | None = None
        if args.get("lang") is not None:
            lang_val = str(args["lang"])
            if lang_val not in ("en", "tr"):
                raise ValueError("'lang' must be 'en' or 'tr'")
        res = query_findings(
            Path(project),
            output,
            scope=str(args["scope"]) if args.get("scope") else None,
            flag=flag_val,
            min_cc=min_cc_val,
            unreviewed_only=unreviewed,
            reviews_path=reviews_file,
            limit=limit_val,
            lang=lang_val,
        )
        text = format_findings(res)
        return _truncate_text(text)
    elif name == "mindmap_review_context":
        raw_syms = args.get("symbols")
        if not isinstance(raw_syms, list) or not raw_syms or len(raw_syms) > 10:
            raise ValueError("'symbols' must be a non-empty list of 1..10 symbol names")
        symbols = [str(s).strip() for s in raw_syms if isinstance(s, str) and s.strip()]
        if len(symbols) != len(raw_syms):
            raise ValueError("'symbols' must contain non-empty strings")
        project = _resolve_confined(str(args.get("project") or "."), workspace_root)
        raw_out = str(args.get("output") or "mindmap-out")
        out_candidate = raw_out if Path(raw_out).is_absolute() else str(Path(project) / raw_out)
        try:
            output = _resolve_confined(out_candidate, workspace_root)
        except ValueError:
            raise ValueError(f"path escapes workspace root: {raw_out}") from None
        ctx_lines = 5
        if args.get("context_lines") is not None:
            raw_ctx = args["context_lines"]
            if isinstance(raw_ctx, bool) or int(raw_ctx) < 0 or int(raw_ctx) > 50:
                raise ValueError("'context_lines' must be an integer between 0 and 50")
            ctx_lines = int(raw_ctx)
        lim = 15
        if args.get("limit") is not None:
            raw_lim = args["limit"]
            if isinstance(raw_lim, bool) or int(raw_lim) < 1 or int(raw_lim) > 50:
                raise ValueError("'limit' must be an integer between 1 and 50")
            lim = int(raw_lim)
        lang_val = str(args.get("lang") or "en")
        if lang_val not in ("en", "tr"):
            raise ValueError("'lang' must be 'en' or 'tr'")
        res = query_review_context(
            Path(project),
            symbols,
            output=output,
            context_lines=ctx_lines,
            limit=lim,
            lang=lang_val,
        )
        return _truncate_text(format_review_context(res))
    else:
        raise ValueError(f"unknown tool: {name}")
    return _run_cli(argv)


def handle(msg: Any, workspace_root: Path | str | None = None) -> dict[str, Any] | list[dict[str, Any]] | None:
    """Handle one JSON-RPC message or batch; return a response (None for notifications)."""
    if isinstance(msg, list):
        if not msg:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        out = [r for r in (handle(item, workspace_root=workspace_root) for item in msg) if r is not None]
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
            text = call_tool(params.get("name", ""), params.get("arguments") or {}, workspace_root=workspace_root)
            return ok({"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as exc:  # noqa: BLE001 — tool errors are reported in-band
            return ok({"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True})
    return fail(-32601, f"method not found: {method}")


def _make_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mindmap-mcp", description="Zero-dependency stdio MCP server for mindmap-design.")
    p.add_argument("--version", action="version", version=f"mindmap-design {__version__}")
    p.add_argument(
        "--root",
        help="confine project/output/file paths to this directory (default: MINDMAP_MCP_ROOT or CWD; '*' to disable)",
    )
    return p


def serve(argv: list[str] | None = None) -> int:
    parsed = _make_parser().parse_args(argv)
    workspace_root: Path | str | None = (
        ("*" if parsed.root.strip() == "*" else Path(parsed.root)) if parsed.root else None
    )
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            resp = handle(json.loads(line), workspace_root=workspace_root)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
