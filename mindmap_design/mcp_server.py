"""Minimal, dependency-free MCP server (stdio, JSON-RPC 2.0) exposing the mindmap CLI as tools.

Run: ``python -m mindmap_design.mcp_server``. Tools: ``mindmap_build``, ``mindmap_query``,
``mindmap_flow``, ``mindmap_findings``, ``mindmap_review_context``, ``mindmap_diff``,
``mindmap_audit``. Scanned code is never imported or executed (same guarantees as the CLI).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cli import build_project
from .config import load_config
from .diagnostics import format_audit_result, load_audit_findings, run_audit
from .docs import format_findings, query_findings
from .flow import analyze_python_file
from .modules import build_modules
from .query import (
    QUERY_KINDS,
    format_diff_result,
    format_query_result,
    format_review_context,
    load_graph_data,
    query_diff,
    query_review_context,
    run_query,
)
from .render import load_reviews
from .scanner import CodeGraph

PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
MAX_OUTPUT_CHARS = 16000
MAX_TOOL_INPUT_SCHEMA_BYTES = 5 * 1024
_FORBIDDEN_SCHEMA_COMBINATORS = frozenset({"oneOf", "allOf", "anyOf", "not"})

SERVER_INSTRUCTIONS = (
    "Static, zero-execution codebase graph & analysis server. "
    "Routing: (1) mindmap_review_context to inspect 1..10 symbols (bundles source, callers, hub contracts, tests, AST flags); "
    "(2) mindmap_query for single graph lookups (overview, callers, callees, trace, deps, file, search, tests_for, subclasses, dead_code); "
    "(3) mindmap_findings for repo/module static bug triage after mindmap_build, or mindmap_flow for single-file Python CFG without building; "
    "(4) mindmap_diff for git-change blast radius and mindmap_audit for SPOF/cycle architecture health; "
    "(5) mindmap_build to write/refresh offline HTML studio, module docs, static_findings.json, and audit reports (set no_html=true for fast headless refresh)."
)

_PROJECT = {
    "type": "string",
    "default": ".",
    "description": "Project root path.",
}

_OUTPUT = {
    "type": "string",
    "default": "mindmap-out",
    "description": "Build output dir.",
}

_REVIEWS = {
    "type": "string",
    "description": "Reviews JSON file or dir.",
}

_LANG = {
    "type": "string",
    "enum": ["en", "tr"],
    "default": "en",
    "description": "Language.",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "mindmap_build",
        "description": (
            "Statically scan 'project' (never executes code) and write HTML studio, docs, "
            "static_findings.{md,json}, and code_graph.json (no_html=true skips HTML)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": _OUTPUT,
                "lang": _LANG,
                "hotspots": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 20,
                    "description": "Max Flow Map functions.",
                },
                "reviews": _REVIEWS,
                "scope": {
                    "type": "string",
                    "description": "Module slug or glob slice.",
                },
                "report": {
                    "type": "string",
                    "description": "Audit report path (needs 'reviews').",
                },
                "refresh_readmes": {
                    "type": "boolean",
                    "default": False,
                    "description": "Overwrite module READMEs.",
                },
                "include_tests": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include test files.",
                },
                "strict_reviews": {
                    "type": "boolean",
                    "default": False,
                    "description": "Fail on ungrounded reviews.",
                },
                "no_html": {
                    "type": "boolean",
                    "default": False,
                    "description": "Skip HTML output.",
                },
                "plan": {
                    "type": "boolean",
                    "default": False,
                    "description": "Add plan to 'report'.",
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Status."},
                "output": {"type": "string", "description": "Output dir."},
                "summary": {"type": "string", "description": "Summary."},
                "files_scanned": {"type": "integer", "description": "Files."},
                "modules": {"type": "integer", "description": "Modules."},
                "truncated": {"type": "boolean", "description": "Trimmed."},
            },
            "required": ["status", "output", "summary"],
        },
    },
    {
        "name": "mindmap_query",
        "description": (
            "Query code graph by 'kind' (reuses fresh code_graph.json or scans in memory). "
            "Prefer mindmap_review_context for symbol source + callers + tests."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": list(QUERY_KINDS),
                    "description": "Mode ('target' optional for overview/dead_code).",
                },
                "target": {
                    "type": "string",
                    "description": "Symbol, path, or query.",
                },
                "project": _PROJECT,
                "depth": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 5,
                    "description": "Hops (trace/callees).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 40,
                    "description": "Max entries.",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Page offset (dead_code).",
                },
                "reviews": _REVIEWS,
                "unreviewed_only": {
                    "type": "boolean",
                    "default": False,
                    "description": "Skip reviewed (dead_code).",
                },
                "lang": _LANG,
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "Mode."},
                "stale": {"type": "boolean", "description": "Stale."},
                "truncated": {"type": "boolean", "description": "Capped."},
            },
            "required": ["kind"],
            "additionalProperties": True,
        },
    },
    {
        "name": "mindmap_flow",
        "description": (
            "Parse one .py file via AST for per-function CFGs and bug-risk flags without building."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {
                    "type": "string",
                    "description": "Python (.py) file path.",
                },
                "function": {
                    "type": "string",
                    "description": "Function or Class.method filter.",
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "File."},
                "lang": {"type": "string", "description": "Lang."},
                "total_functions": {"type": "integer", "description": "Functions."},
                "functions": {"type": "array", "description": "CFGs and flags."},
                "truncated": {"type": "boolean", "description": "Trimmed."},
            },
            "required": ["file", "lang", "total_functions", "functions"],
        },
    },
    {
        "name": "mindmap_findings",
        "description": (
            "Filter/page AST flags from static_findings.json (requires mindmap_build; read-only)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": _OUTPUT,
                "scope": {
                    "type": "string",
                    "description": "Module/folder/glob filter.",
                },
                "flag": {
                    "type": "string",
                    "enum": [
                        "UNREACHABLE_CODE",
                        "INFINITE_LOOP_RISK",
                        "ONE_ITERATION_LOOP",
                        "FINALLY_OVERRIDES_EXIT",
                        "SWALLOWED_EXCEPTION",
                        "INCONSISTENT_RETURN",
                        "MUTABLE_DEFAULT_ARG",
                        "QUADRATIC_LOOP_RISK",
                        "DEEP_NESTING",
                        "HIGH_COMPLEXITY",
                    ],
                    "description": "Flag code filter.",
                },
                "min_cc": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Min CC.",
                },
                "min_loc": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Min fn LOC.",
                },
                "min_depth": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Min nesting depth.",
                },
                "swallow_risk": {
                    "type": "string",
                    "enum": ["high", "medium", "low"],
                    "description": "Swallowed-except tier.",
                },
                "unreviewed_only": {
                    "type": "boolean",
                    "default": False,
                    "description": "Skip reviewed findings.",
                },
                "reviews": _REVIEWS,
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Page offset.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 50,
                    "description": "Max findings.",
                },
                "lang": _LANG,
            },
        },
        "annotations": {
            "title": "Query Static Findings",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string", "description": "JSON path."},
                "lang": {"type": "string", "description": "Lang."},
                "total_functions": {"type": "integer", "description": "Analyzed."},
                "flagged_functions": {"type": "integer", "description": "Flagged."},
                "total_findings": {"type": "integer", "description": "Total."},
                "matched": {"type": "integer", "description": "Matched."},
                "shown": {"type": "integer", "description": "Shown."},
                "truncated": {"type": "boolean", "description": "Capped."},
                "stale_count": {"type": "integer", "description": "Stale count."},
                "stale_files": {"type": "array", "description": "Stale files."},
                "filters": {"type": "object", "description": "Filters."},
                "findings": {"type": "array", "description": "Findings."},
            },
            "required": ["file", "lang", "total_findings", "matched", "shown", "truncated", "stale_count", "findings"],
        },
    },
    {
        "name": "mindmap_review_context",
        "description": (
            "Bundle source, callers, hub contracts, tests, and AST flags for 1..10 symbols."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbols": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "maxItems": 10,
                    "description": "1..10 symbols/IDs.",
                },
                "project": _PROJECT,
                "output": _OUTPUT,
                "context_lines": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 50,
                    "default": 5,
                    "description": "Padding lines.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "default": 15,
                    "description": "Max edges/tests.",
                },
                "max_source_lines": {
                    "type": "integer",
                    "minimum": 40,
                    "maximum": 500,
                    "default": 200,
                    "description": "Max lines (auto-split).",
                },
                "lang": _LANG,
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "lang": {"type": "string", "description": "Lang."},
                "stale": {"type": "boolean", "description": "Stale."},
                "items": {"type": "array", "description": "Bundles."},
            },
            "required": ["lang", "stale", "items"],
        },
    },
    {
        "name": "mindmap_diff",
        "description": (
            "Map 'git diff' vs 'base' to symbols, callers, tests, orphaned symbols, and upstream swallowed-exception hazards."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "base": {
                    "type": "string",
                    "default": "HEAD",
                    "description": "Git ref/range (default HEAD).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 40,
                    "description": "Max symbols/tests/files.",
                },
                "declared": {
                    "type": "string",
                    "description": "Expected symbols/files for drift check.",
                },
                "lang": _LANG,
            },
        },
        "annotations": {
            "title": "Analyze Git Diff Impact",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "description": "Kind."},
                "base": {"type": "string", "description": "Base ref."},
                "changed_files": {"type": "array", "description": "Files."},
                "total_changed_symbols": {"type": "integer", "description": "Count."},
                "changed_symbols": {"type": "array", "description": "Symbols."},
                "affected_modules": {"type": "array", "description": "Modules."},
                "related_tests": {"type": "array", "description": "Tests."},
                "truncated": {"type": "boolean", "description": "Capped."},
                "stale": {"type": "boolean", "description": "Stale."},
            },
            "required": [
                "kind", "base", "changed_files", "changed_symbols",
                "affected_modules", "related_tests", "truncated", "stale",
            ],
        },
    },
    {
        "name": "mindmap_audit",
        "description": (
            "Read-only structural graph audit (SPOFs, bridges, bottlenecks, MST, balance, blind spots, ghost nodes)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": _OUTPUT,
                "scope": {
                    "type": "string",
                    "description": "Module/glob scope.",
                },
                "preset": {
                    "type": "string",
                    "enum": ["quick_triage", "strict_audit"],
                    "default": "quick_triage",
                    "description": "'quick_triage' (top items) or 'strict_audit' (full lists).",
                },
                "include_mst": {
                    "type": "boolean",
                    "default": True,
                    "description": "Include backbone.",
                },
                "reviews": _REVIEWS,
                "lang": _LANG,
            },
        },
        "annotations": {
            "title": "Audit Structural Graph Health",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "schema_version": {"type": "integer", "description": "Version."},
                "preset": {"type": "string", "description": "Preset."},
                "stale": {"type": "boolean", "description": "Stale."},
                "summary": {"type": "object", "description": "Counts."},
                "articulation_points": {"type": "array", "description": "SPOFs."},
                "bridges": {"type": "array", "description": "Bridges."},
                "bottlenecks": {"type": "array", "description": "Bottlenecks."},
                "mst": {"type": "object", "description": "Backbone."},
                "tree_balance": {"type": "object", "description": "Balance."},
                "blind_spots": {"type": "object", "description": "Blind spots."},
                "ghost_nodes": {"type": "array", "description": "Missing."},
            },
            "required": [
                "schema_version", "preset", "stale", "summary",
                "articulation_points", "bridges", "bottlenecks", "mst",
                "tree_balance", "blind_spots", "ghost_nodes",
            ],
        },
    },
]

_TOOL_ALLOWED_KEYS: dict[str, tuple[str, ...]] = {
    t["name"]: tuple(t["inputSchema"]["properties"].keys()) for t in TOOLS
}

_QUERY_MODE_ALLOWED_KEYS: dict[str, tuple[str, ...]] = {
    "callers": ("kind", "target", "project", "limit"),
    "callees": ("kind", "target", "project", "depth", "limit"),
    "trace": ("kind", "target", "project", "depth", "limit"),
    "deps": ("kind", "target", "project"),
    "file": ("kind", "target", "project"),
    "search": ("kind", "target", "project", "limit"),
    "overview": ("kind", "target", "project", "limit"),
    "tests_for": ("kind", "target", "project", "limit"),
    "subclasses": ("kind", "target", "project", "limit"),
    "dead_code": ("kind", "target", "project", "limit", "offset", "reviews", "unreviewed_only", "lang"),
}


def _format_allowed_keys(allowed: tuple[str, ...]) -> str:
    return f"allowed_keys: [{', '.join(repr(k) for k in allowed)}]"


def _check_allowed_keys(
    args: dict[str, Any],
    allowed: tuple[str, ...],
    context: str,
    *,
    hint: str = "",
) -> None:
    allowed_set = set(allowed)
    unexpected = [str(k) for k in args if k not in allowed_set]
    if unexpected:
        extra = f" ({hint})" if hint else ""
        raise ValueError(
            f"unsupported parameter(s) {unexpected} for {context}{extra}; {_format_allowed_keys(allowed)}"
        )


def _summarize_flow_fn(fn: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": fn["name"],
        "line": fn["line"],
        "end_line": fn["end_line"],
        "loc": fn.get("loc", max(1, fn["end_line"] - fn["line"] + 1)),
        "complexity": fn["complexity"],
        "max_depth": fn["max_depth"],
        "refactor_tier": fn.get("refactor_tier", ""),
        "node_count": len(fn.get("nodes") or []),
        "edge_count": len(fn.get("edges") or []),
        "findings": fn.get("findings") or [],
        "cfg_omitted": True,
    }


def _format_flow_mcp_structured(
    file_path: str, func_name: str | None = None, max_chars: int = MAX_OUTPUT_CHARS
) -> tuple[str, dict[str, Any]]:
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
        return text, base

    entries = [_summarize_flow_fn(fn) for fn in funcs]
    for i, fn in enumerate(funcs):
        candidate = list(entries)
        candidate[i] = fn
        trial = json.dumps({**base, "functions": candidate, "truncated": True}, ensure_ascii=False, separators=(",", ":"))
        if len(trial) <= max_chars:
            entries = candidate
        else:
            break

    compact_obj = {**base, "functions": entries, "truncated": True}
    compact = json.dumps(compact_obj, ensure_ascii=False, separators=(",", ":"))
    if len(compact) <= max_chars:
        return compact, compact_obj

    kept: list[dict[str, Any]] = []
    for entry in entries:
        trial_list = [*kept, entry]
        trial_obj = {**base, "functions": trial_list, "truncated": True, "omitted_functions": len(funcs) - len(trial_list)}
        trial = json.dumps(trial_obj, ensure_ascii=False, separators=(",", ":"))
        if len(trial) > max_chars:
            break
        kept = trial_list
    final_obj = {**base, "functions": kept, "truncated": True, "omitted_functions": len(funcs) - len(kept)}
    return json.dumps(final_obj, ensure_ascii=False, separators=(",", ":")), final_obj


def _truncate_text(text: str, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    cut = text.rfind("\n", 0, max_chars)
    if cut < max_chars // 2:
        cut = max_chars
    omitted = len(text) - cut
    return text[:cut].rstrip() + f"\n... [truncated: {omitted} chars omitted]"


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


_VALID_FLAGS = frozenset({
    "UNREACHABLE_CODE", "INFINITE_LOOP_RISK", "ONE_ITERATION_LOOP", "FINALLY_OVERRIDES_EXIT",
    "SWALLOWED_EXCEPTION", "INCONSISTENT_RETURN", "MUTABLE_DEFAULT_ARG", "QUADRATIC_LOOP_RISK",
    "DEEP_NESTING", "HIGH_COMPLEXITY",
})


def _resolve_relative_confined(raw_path: str, project: str, workspace_root: Path | str | None) -> str:
    candidate = raw_path if Path(raw_path).is_absolute() else str(Path(project) / raw_path)
    try:
        return _resolve_confined(candidate, workspace_root)
    except ValueError:
        raise ValueError(f"path escapes workspace root: {raw_path}") from None


def _resolve_project(raw_value: str, workspace_root: Path | str | None) -> str:
    resolved_str = _resolve_confined(raw_value, workspace_root)
    confinement_disabled = (
        (workspace_root is not None and str(workspace_root).strip() == "*")
        or (workspace_root is None and os.environ.get("MINDMAP_MCP_ROOT", "").strip() == "*")
    )
    if confinement_disabled and not Path(raw_value).is_absolute():
        resolved = Path(raw_value).resolve()
        try:
            home_dir = Path.home().resolve()
        except (RuntimeError, OSError):
            home_dir = None
        if (home_dir is not None and resolved == home_dir) or resolved == resolved.parent:
            raise ValueError(
                f"project path '{raw_value}' resolves to '{resolved}' (home/root directory); "
                "pass an explicit absolute project path."
            )
    return resolved_str


def _validate_lang(raw: Any) -> str:
    lang = str(raw)
    if lang not in ("en", "tr"):
        raise ValueError("'lang' must be 'en' or 'tr'")
    return lang


def _validate_bool(raw: Any, name: str) -> bool:
    if not isinstance(raw, bool):
        raise ValueError(f"'{name}' must be a boolean")
    return raw


def _validate_int_range(raw: Any, name: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < minimum or (maximum is not None and raw > maximum):
        if maximum is not None:
            raise ValueError(f"'{name}' must be an integer between {minimum} and {maximum}")
        raise ValueError(f"'{name}' must be a positive integer")
    return raw


def _validate_clamped_limit(raw: Any, default: int) -> int:
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError("'limit' must be an integer")
    return max(1, min(200, raw))


def _call_build(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    proj_path = Path(project)
    cfg = load_config(proj_path)
    if args.get("lang") is not None:
        cfg.lang = _validate_lang(args["lang"])
    hotspots = _validate_int_range(args["hotspots"], "hotspots", 1) if args.get("hotspots") is not None else None
    reviews_path = _resolve_relative_confined(str(args["reviews"]), project, workspace_root) if args.get("reviews") else None
    if args.get("report"):
        if not args.get("reviews"):
            raise ValueError(
                f"'report' requires 'reviews' to be provided; "
                f"{_format_allowed_keys(_TOOL_ALLOWED_KEYS['mindmap_build'])}"
            )
        report_path: str | None = _resolve_relative_confined(str(args["report"]), project, workspace_root)
    else:
        report_path = None
    scope_val: str | None = None
    if args.get("scope") is not None:
        scope_val = str(args["scope"]).strip()
        if not scope_val:
            raise ValueError("'scope' must not be empty")
    refresh_readmes = bool(args.get("refresh_readmes") is not None and _validate_bool(args["refresh_readmes"], "refresh_readmes"))
    if args.get("include_tests") is not None and _validate_bool(args["include_tests"], "include_tests"):
        cfg.include_tests = True
    strict_reviews = bool(args.get("strict_reviews") is not None and _validate_bool(args["strict_reviews"], "strict_reviews"))
    no_html = bool(args.get("no_html") is not None and _validate_bool(args["no_html"], "no_html"))
    plan = bool(args.get("plan") is not None and _validate_bool(args["plan"], "plan"))

    res = build_project(
        proj_path,
        cfg,
        Path(output).resolve(),
        scope_arg=scope_val,
        use_cache=True,
        docs=True,
        refresh_readmes=refresh_readmes,
        reviews_arg=reviews_path,
        strict_reviews=strict_reviews,
        no_html=no_html,
        hotspots=hotspots,
        report_arg=report_path,
        plan=plan,
    )
    combined_lines = [*res.lines, *res.warnings]
    raw_text = "\n".join(combined_lines).strip()
    if res.failed:
        raise RuntimeError(res.error or raw_text or "build failed")
    text = _truncate_text(raw_text) or "ok"
    structured: dict[str, Any] = {
        "status": "ok",
        "output": output,
        "summary": text,
        "truncated": text.endswith("chars omitted]"),
        "files_scanned": res.files_scanned,
        "modules": res.modules_count,
    }
    return text, structured


def _call_query(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    kind = args.get("kind")
    if not isinstance(kind, str) or kind not in QUERY_KINDS:
        raise ValueError(
            f"'kind' must be one of {', '.join(QUERY_KINDS)}; "
            f"{_format_allowed_keys(_TOOL_ALLOWED_KEYS['mindmap_query'])}"
        )
    mode_keys = _QUERY_MODE_ALLOWED_KEYS[kind]
    hint = "use kind='trace' for multi-hop callers" if kind == "callers" and "depth" in args else ""
    _check_allowed_keys(args, mode_keys, f"mindmap_query (kind={kind!r})", hint=hint)
    raw_target = args.get("target")
    if kind not in ("overview", "dead_code") and (raw_target is None or not str(raw_target).strip()):
        raise ValueError(f"'target' is required for kind='{kind}'; {_format_allowed_keys(mode_keys)}")
    limit = _validate_clamped_limit(args.get("limit"), 100 if kind == "dead_code" else 40)
    depth_val = _validate_int_range(args["depth"], "depth", 1, 5) if args.get("depth") is not None else None
    offset_val = _validate_int_range(args["offset"], "offset", 0) if args.get("offset") is not None else 0
    unrev_only = bool(
        args.get("unreviewed_only") is not None and _validate_bool(args["unreviewed_only"], "unreviewed_only")
    )
    lang = _validate_lang(args["lang"]) if args.get("lang") is not None else "en"
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    proj_path = Path(project)
    revs: list[dict[str, Any]] | None = None
    if args.get("reviews"):
        rev_resolved = _resolve_relative_confined(str(args["reviews"]), project, workspace_root)
        revs = load_reviews(Path(rev_resolved))
    data = load_graph_data(project_root=proj_path)
    res = run_query(
        data,
        kind,
        str(raw_target) if raw_target is not None else None,
        limit=limit,
        depth=depth_val,
        project_root=proj_path,
        offset=offset_val,
        reviews=revs,
        unreviewed_only=unrev_only,
    )
    return _truncate_text(format_query_result(res, lang=lang)), res


def _call_flow(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    if not args.get("file"):
        raise ValueError(f"'file' is required; {_format_allowed_keys(_TOOL_ALLOWED_KEYS['mindmap_flow'])}")
    file_path = _resolve_confined(str(args["file"]), workspace_root)
    func_name = str(args["function"]) if args.get("function") else None
    return _format_flow_mcp_structured(file_path, func_name=func_name)


def _call_findings(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    reviews_file: Path | None = None
    if args.get("reviews"):
        reviews_file = Path(_resolve_relative_confined(str(args["reviews"]), project, workspace_root))
    flag_val = str(args["flag"]).upper() if args.get("flag") is not None else None
    if flag_val is not None and flag_val not in _VALID_FLAGS:
        raise ValueError(f"invalid flag '{flag_val}'")
    min_cc_val = _validate_int_range(args["min_cc"], "min_cc", 1) if args.get("min_cc") is not None else None
    min_loc_val = _validate_int_range(args["min_loc"], "min_loc", 1) if args.get("min_loc") is not None else None
    min_depth_val = _validate_int_range(args["min_depth"], "min_depth", 1) if args.get("min_depth") is not None else None
    srisk_val: str | None = None
    if args.get("swallow_risk") is not None:
        srisk_val = str(args["swallow_risk"]).strip().lower()
        if srisk_val not in ("high", "medium", "low"):
            raise ValueError("'swallow_risk' must be 'high', 'medium', or 'low'")
    unreviewed = _validate_bool(args["unreviewed_only"], "unreviewed_only") if args.get("unreviewed_only") is not None else False
    offset_val = _validate_int_range(args["offset"], "offset", 0) if args.get("offset") is not None else 0
    limit_val = _validate_clamped_limit(args.get("limit"), 50)
    lang_val = _validate_lang(args["lang"]) if args.get("lang") is not None else None
    res = query_findings(
        Path(project),
        output,
        scope=str(args["scope"]) if args.get("scope") else None,
        flag=flag_val,
        min_cc=min_cc_val,
        min_loc=min_loc_val,
        min_depth=min_depth_val,
        swallow_risk=srisk_val,
        unreviewed_only=unreviewed,
        reviews_path=reviews_file,
        offset=offset_val,
        limit=limit_val,
        lang=lang_val,
    )
    return _truncate_text(format_findings(res)), res


def _call_review_context(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    raw_syms = args.get("symbols")
    if not isinstance(raw_syms, list) or not raw_syms or len(raw_syms) > 10:
        raise ValueError(
            f"'symbols' must be a non-empty list of 1..10 symbol names; "
            f"{_format_allowed_keys(_TOOL_ALLOWED_KEYS['mindmap_review_context'])}"
        )
    symbols = [str(s).strip() for s in raw_syms if isinstance(s, str) and s.strip()]
    if len(symbols) != len(raw_syms):
        raise ValueError("'symbols' must contain non-empty strings")
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    ctx_lines = _validate_int_range(args["context_lines"], "context_lines", 0, 50) if args.get("context_lines") is not None else 5
    lim = _validate_int_range(args["limit"], "limit", 1, 50) if args.get("limit") is not None else 15
    max_src = (
        _validate_int_range(args["max_source_lines"], "max_source_lines", 40, 500)
        if args.get("max_source_lines") is not None
        else (200 if len(symbols) == 1 else max(40, 240 // len(symbols)))
    )
    lang_val = _validate_lang(args.get("lang") or "en")
    res = query_review_context(
        Path(project),
        symbols,
        output=output,
        context_lines=ctx_lines,
        limit=lim,
        max_source_lines=max_src,
        lang=lang_val,
    )
    return _truncate_text(format_review_context(res)), res


def _call_diff(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    base = str(args.get("base") or "HEAD")
    limit = _validate_clamped_limit(args.get("limit"), 40)
    lang_val = _validate_lang(args.get("lang") or "en")
    declared = str(args["declared"]) if args.get("declared") is not None else None
    proj_path = Path(project)
    data = load_graph_data(project_root=proj_path)
    res = query_diff(data, proj_path, base=base, limit=limit, declared=declared)
    return _truncate_text(format_diff_result(res, lang=lang_val)), res


def _call_audit(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_project(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    preset = str(args.get("preset") or "quick_triage")
    if preset not in ("quick_triage", "strict_audit"):
        raise ValueError("'preset' must be 'quick_triage' or 'strict_audit'")
    include_mst = _validate_bool(args["include_mst"], "include_mst") if args.get("include_mst") is not None else True
    lang_val = _validate_lang(args.get("lang") or "en")
    scope = str(args["scope"]).strip() if args.get("scope") else None

    proj_path = Path(project)
    out_path = Path(output)
    data = load_graph_data(project_root=proj_path, output_dir=out_path)
    cfg = load_config(proj_path)
    gview = CodeGraph(cfg)
    gview.files = data.get("files") or {}
    gview.edges = {(a, b): int(w) for a, b, w in data.get("edges") or []}
    modules = build_modules(gview, cfg)

    findings_data = load_audit_findings(out_path, scope, gview, modules, cfg)

    reviews_items: list[dict[str, Any]] | None = None
    if args.get("reviews"):
        rev_path = _resolve_relative_confined(str(args["reviews"]), project, workspace_root)
        reviews_items = load_reviews(rev_path)

    res = run_audit(
        data,
        modules,
        scope=scope,
        preset=preset,
        include_mst=include_mst,
        findings_data=findings_data,
        reviews_items=reviews_items,
        include_tests=cfg.include_tests,
    )
    return _truncate_text(format_audit_result(res, lang=lang_val)), res


_TOOL_HANDLERS = {
    "mindmap_build": _call_build,
    "mindmap_query": _call_query,
    "mindmap_flow": _call_flow,
    "mindmap_findings": _call_findings,
    "mindmap_review_context": _call_review_context,
    "mindmap_diff": _call_diff,
    "mindmap_audit": _call_audit,
}


def _ser_len(obj: Any) -> int:
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def _trim_source_field(it: dict[str, Any], char_cap: int) -> bool:
    src = it.get("source")
    if isinstance(src, str) and len(src) > char_cap:
        cut = src.rfind("\n", 0, char_cap)
        if cut < char_cap // 2:
            cut = char_cap
        it["source"] = src[:cut].rstrip() + "\n... [truncated]"
        it["source_truncated"] = True
        return True
    if isinstance(src, list) and src:
        kept: list[Any] = []
        total = 0
        for ln in src:
            cost = len(str(ln)) + 4
            if kept and total + cost > char_cap:
                break
            kept.append(ln)
            total += cost
        if len(kept) < len(src):
            it["source"] = kept
            it["source_truncated"] = True
            return True
    return False


def _trim_review_context_items(copy: dict[str, Any], max_chars: int) -> bool:
    """Phase A of ``_bound_structured``: trim per-item source slices and edge lists."""
    items = copy.get("items")
    if not isinstance(items, list) or not items:
        return False
    was_trimmed = False
    found_items = [it for it in items if isinstance(it, dict) and isinstance(it.get("source"), (str, list))]
    if found_items:
        per_item_cap = max(400, (max_chars // max(1, len(found_items))) // 2)
        for it in found_items:
            if _trim_source_field(it, per_item_cap):
                was_trimmed = True
    for cap in (8, 4, 2):
        if _ser_len(copy) <= max_chars:
            break
        for it in items:
            if not isinstance(it, dict):
                continue
            was_trimmed |= _trim_review_item_lists(it, cap)
    for src_cap in (4000, 1500, 400):
        if _ser_len(copy) <= max_chars:
            break
        for it in found_items:
            if _trim_source_field(it, src_cap):
                was_trimmed = True
    return was_trimmed


def _trim_review_item_lists(it: dict[str, Any], cap: int) -> bool:
    trimmed = False
    for lk in ("callees", "findings"):
        lst = it.get(lk)
        if isinstance(lst, list) and len(lst) > cap:
            it[lk] = lst[:cap]
            trimmed = True
    for dk, subk in (("callers", "callers"), ("tests_for", "tests")):
        dobj = it.get(dk)
        if isinstance(dobj, dict) and isinstance(dobj.get(subk), list) and len(dobj[subk]) > cap:
            dobj[subk] = dobj[subk][:cap]
            dobj["truncated"] = True
            trimmed = True
    for c in it.get("callees") or []:
        if isinstance(c, dict) and isinstance(c.get("contract"), str) and len(c["contract"]) > 260:
            c["contract"] = c["contract"][:257] + "..."
            trimmed = True
    return trimmed


def _halve_largest_nested_list(copy: dict[str, Any]) -> bool:
    """Phase B of ``_bound_structured``: halve the largest top-level or 1-level nested list."""
    best_holder: dict[str, Any] | None = None
    best_key: str | None = None
    best_len = 1
    for k, v in copy.items():
        if isinstance(v, list) and len(v) > best_len:
            best_holder, best_key, best_len = copy, k, len(v)
        elif isinstance(v, dict):
            for nk, nv in v.items():
                if isinstance(nv, list) and len(nv) > best_len:
                    best_holder, best_key, best_len = v, nk, len(nv)
    if best_holder is None or best_key is None:
        return False
    best_holder[best_key] = best_holder[best_key][: max(1, best_len // 2)]
    return True


def _bound_structured(obj: dict[str, Any], max_chars: int = MAX_OUTPUT_CHARS) -> dict[str, Any]:
    """Ensure ``structuredContent`` stays within ``max_chars`` while preserving required keys."""
    if _ser_len(obj) <= max_chars:
        return obj
    copy: dict[str, Any] = json.loads(json.dumps(obj, ensure_ascii=False))
    was_trimmed = _trim_review_context_items(copy, max_chars)
    while _ser_len(copy) > max_chars:
        if not _halve_largest_nested_list(copy):
            break
        was_trimmed = True
    if was_trimmed:
        copy["truncated"] = True
    return copy


def call_tool_structured(
    name: str, args: dict[str, Any], workspace_root: Path | str | None = None
) -> tuple[str, dict[str, Any]]:
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise ValueError(f"unknown tool: {name}")
    allowed = _TOOL_ALLOWED_KEYS[name]
    if not isinstance(args, dict):
        raise ValueError(f"'arguments' for {name} must be a JSON object; {_format_allowed_keys(allowed)}")
    if name != "mindmap_query":
        _check_allowed_keys(args, allowed, name)
    text, structured = handler(args, workspace_root)
    return text, _bound_structured(structured, MAX_OUTPUT_CHARS)


def call_tool(name: str, args: dict[str, Any], workspace_root: Path | str | None = None) -> str:
    return call_tool_structured(name, args, workspace_root=workspace_root)[0]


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
            "instructions": SERVER_INSTRUCTIONS,
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        raw_args = params.get("arguments")
        call_args = {} if raw_args is None else raw_args
        try:
            text, structured = call_tool_structured(
                params.get("name", ""), call_args, workspace_root=workspace_root
            )
            return ok({"content": [{"type": "text", "text": text}], "structuredContent": structured, "isError": False})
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
