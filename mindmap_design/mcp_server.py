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
import re
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cli import main as cli_main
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
            "Statically scan 'project' and write the offline 3-tab HTML studio (mindmap, "
            "architecture, flow), module-first Markdown docs, static_findings.md, "
            "static_findings.json, and code_graph.json into 'output'. Configure with 'lang' "
            "('en'/'tr'), 'hotspots' (Flow Map function cap, default 20), 'scope' (write sliced "
            "views under <output>/scopes/<slug>/ while keeping full code_graph.json), "
            "'include_tests' (show test files in maps/findings), 'reviews' (embed review "
            "verdicts), optional 'report' (write a Markdown audit report from 'reviews'), and "
            "'refresh_readmes'=true (opt-in overwrite of hand-edited module README.md files). "
            "Use when generating HTML/docs artifacts, auditing bottlenecks with embedded reviews, "
            "or persisting code_graph.json / static_findings.json for repeated queries; for "
            "quick single-symbol lookups use mindmap_query and for single-file Python CFG JSON "
            "use mindmap_flow. Reads files as text only (never executes code or follows "
            "symlinks), writes/overwrites files inside 'output' (idempotent, cached), enforces "
            "workspace-root confinement, and returns a plain-text build summary (truncated at "
            "16,000 chars) plus structuredContent."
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string"},
                "output": {"type": "string"},
                "summary": {"type": "string"},
                "files_scanned": {"type": "integer"},
                "modules": {"type": "integer"},
                "truncated": {"type": "boolean"},
            },
            "required": ["status", "output", "summary"],
        },
    },
    {
        "name": "mindmap_query",
        "description": (
            "Run a standalone read-only query over a project's static code graph without "
            "requiring a prior mindmap_build. Select the operation with 'kind' and supply "
            "'target' (required except for 'overview'): 'callers' (blast radius), 'callees' "
            "(downstream calls), 'trace' (upstream impact chain), 'deps' (file imports/importers), "
            "'file' (symbols, imports, tables), 'search' (supports sym:, doc:, route:, table:, "
            "path:, or path:line), 'overview' (compact repo summary), 'tests_for' (related test "
            "files with confidence), and 'subclasses' (direct/indirect Python subclasses). "
            "Optional 'depth' (1..5) controls traversal for 'callees' (default 1) and 'trace' "
            "(default 3); 'limit' (1..200, default 40) caps results; 'project' sets the root. "
            "Automatically reuses <project>/mindmap-out/code_graph.json when fresh (all tracked "
            "source files' mtime and size match disk) or rescans in memory, enforces "
            "workspace-root confinement, returns a non-failing empty result when nothing matches, "
            "and returns both text (truncated at 16,000 chars) and structuredContent. For "
            "single-call review bundling use mindmap_review_context; for git changes use "
            "mindmap_diff; for structural health use mindmap_audit; for Python CFGs use "
            "mindmap_flow; to generate HTML/docs use mindmap_build."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": list(QUERY_KINDS),
                    "description": (
                        "Graph query operation to run (see enum values; 'target' is required "
                        "for all kinds except 'overview')."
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string"},
                "stale": {"type": "boolean"},
                "truncated": {"type": "boolean"},
            },
            "required": ["kind"],
            "additionalProperties": True,
        },
    },
    {
        "name": "mindmap_flow",
        "description": (
            "Perform AST-based control-flow graph (CFG) and static bug-risk analysis on a "
            "single Python (.py) 'file', optionally narrowed to one 'function' (e.g. "
            "'process_order' or 'OrderService.cancel'; omit to analyze all functions). Detects "
            "unreachable code, swallowed exceptions, inconsistent returns, possible infinite "
            "loops, deep nesting (>= 4), and high cyclomatic complexity (>= 10). For cross-file "
            "callers, imports, or non-Python files use mindmap_query or mindmap_build. Read-only "
            "and side-effect free (parses AST without executing code), enforces workspace-root "
            "confinement, and returns bounded JSON without raw source_lines (summarizing "
            "lower-priority CFGs to stay within 16,000 chars) or an error on missing/invalid "
            "files."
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "lang": {"type": "string"},
                "total_functions": {"type": "integer"},
                "functions": {"type": "array"},
                "truncated": {"type": "boolean"},
            },
            "required": ["file", "lang", "total_functions", "functions"],
        },
    },
    {
        "name": "mindmap_findings",
        "description": (
            "Filter precomputed static bug-risk and maintainability candidates from "
            "static_findings.json without re-parsing Python AST. Requires a prior mindmap_build "
            "in 'output' under 'project' (returns a clear error if static_findings.json is "
            "missing). Narrow results with optional 'scope' (module slug, prefix, or file glob), "
            "'flag' (static risk code), 'min_cc' (minimum cyclomatic complexity), or "
            "'unreviewed_only'=true paired with 'reviews' to omit already-reviewed items; "
            "'limit' (1..200, default 50) caps rows and 'lang' ('en'/'tr') sets output language. "
            "Checks per-file freshness and warns when source files changed since the last build, "
            "enforces workspace-root confinement, and returns compact plain text sorted by "
            "severity and cyclomatic complexity (truncated at 16,000 chars) plus structuredContent."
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "lang": {"type": "string"},
                "total_functions": {"type": "integer"},
                "flagged_functions": {"type": "integer"},
                "total_findings": {"type": "integer"},
                "matched": {"type": "integer"},
                "shown": {"type": "integer"},
                "truncated": {"type": "boolean"},
                "stale_count": {"type": "integer"},
                "stale_files": {"type": "array"},
                "filters": {"type": "object"},
                "findings": {"type": "array"},
            },
            "required": ["file", "lang", "total_findings", "matched", "shown", "truncated", "stale_count", "findings"],
        },
    },
    {
        "name": "mindmap_review_context",
        "description": (
            "Bundle source code slice, callers, related tests (tests_for), and static CFG "
            "findings for 1 to 10 'symbols' in 'project' in a single read-only call. Prefer "
            "this over chaining mindmap_query + mindmap_flow during code review. Control the "
            "bundle with 'context_lines' (0..50 surrounding source lines, default 5), 'limit' "
            "(1..50 max callers and test files per symbol, default 15), 'output' (build dir "
            "checked for cached code_graph.json / static_findings.json), and 'lang' ('en'/'tr'). "
            "Uses static_findings.json when present (never re-parses the full repo) or "
            "single-file AST flow analysis, enforces workspace-root confinement and symlink "
            "safety, and returns both text (truncated at 16,000 chars) and structuredContent. "
            "Use mindmap_diff to find git-changed symbols, mindmap_findings to triage "
            "project-wide static flags first, or mindmap_build to write HTML/docs."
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
        "outputSchema": {
            "type": "object",
            "properties": {
                "lang": {"type": "string"},
                "stale": {"type": "boolean"},
                "items": {"type": "array"},
            },
            "required": ["lang", "stale", "items"],
        },
    },
    {
        "name": "mindmap_diff",
        "description": (
            "Map read-only 'git diff' changed line ranges in 'project' against code_graph.json "
            "symbols to report risk-ranked changed symbols, affected callers with confidence, "
            "affected modules, and related test files (tests_for). Compare against 'base' "
            "(git ref or range, default 'HEAD'), cap returned symbols and tests with 'limit' "
            "(1..200, default 40), and set output language with 'lang' ('en'/'tr'). Does not "
            "require a prior mindmap_build: automatically reuses "
            "<project>/mindmap-out/code_graph.json when fresh (all tracked source files' mtime "
            "and size match disk) or rescans in memory. Enforces workspace-root confinement, "
            "returns an error if git is unavailable or 'project' is not a git repository, and "
            "returns both text (truncated at 16,000 chars) and structuredContent. Use before "
            "committing or reviewing a PR/diff; use mindmap_query for ad-hoc symbol/file "
            "lookups, mindmap_audit for repo-wide structural diagnostics, or mindmap_build to "
            "generate HTML/docs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "base": {
                    "type": "string",
                    "default": "HEAD",
                    "description": "Git base ref or range to diff against (e.g. 'HEAD', 'HEAD~1', 'main').",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 40,
                    "description": "Maximum changed symbols and related tests to return (1..200).",
                },
                "lang": {
                    "type": "string",
                    "enum": ["en", "tr"],
                    "default": "en",
                    "description": "Output language ('en' or 'tr').",
                },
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
                "kind": {"type": "string"},
                "base": {"type": "string"},
                "changed_files": {"type": "array"},
                "total_changed_symbols": {"type": "integer"},
                "changed_symbols": {"type": "array"},
                "affected_modules": {"type": "array"},
                "related_tests": {"type": "array"},
                "truncated": {"type": "boolean"},
                "stale": {"type": "boolean"},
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
            "Run deterministic structural graph diagnostics over 'project': Tarjan SPOF "
            "articulation points and bridges, Brandes centrality bottlenecks (with automatic "
            "module-level fallback above 300 files), Kruskal MST backbone, module tree balance, "
            "untested hubs, isolated files, and AI ghost separation. Tune output with 'preset' "
            "('quick_triage' for concise top risks vs 'strict_audit' for full lists), 'scope' "
            "(module slug or file glob), 'include_mst' (toggle backbone edges), 'reviews' "
            "(surface AI hypothesis ghost nodes), and 'lang' ('en'/'tr'). Read-only, zero "
            "external dependencies, and does not require a prior mindmap_build: automatically "
            "reuses cached code_graph.json / static_findings.json in 'output' when fresh (all "
            "tracked source files' mtime and size match disk) or rescans in memory. Enforces "
            "workspace-root confinement and returns both text (truncated at 16,000 chars) and "
            "structuredContent. Use for architectural health triage and structural risk audits; "
            "use mindmap_diff for git-change impact, mindmap_findings for per-function static "
            "bug flags, mindmap_query for targeted lookups, or mindmap_build to write HTML/docs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": _PROJECT,
                "output": {
                    "type": "string",
                    "default": "mindmap-out",
                    "description": "Build output directory (for cached code_graph.json / static_findings.json).",
                },
                "scope": {
                    "type": "string",
                    "description": "Optional module slug or file glob to scope the audit.",
                },
                "preset": {
                    "type": "string",
                    "enum": ["quick_triage", "strict_audit"],
                    "default": "quick_triage",
                    "description": "Audit detail level ('quick_triage' or 'strict_audit').",
                },
                "include_mst": {
                    "type": "boolean",
                    "default": True,
                    "description": "Include Kruskal maximum-weight spanning forest backbone edges.",
                },
                "reviews": {
                    "type": "string",
                    "description": "Optional path to reviews.json or directory to surface AI hypothesis ghost nodes.",
                },
                "lang": {
                    "type": "string",
                    "enum": ["en", "tr"],
                    "default": "en",
                    "description": "Output language ('en' or 'tr').",
                },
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
                "schema_version": {"type": "integer"},
                "preset": {"type": "string"},
                "stale": {"type": "boolean"},
                "summary": {"type": "object"},
                "articulation_points": {"type": "array"},
                "bridges": {"type": "array"},
                "bottlenecks": {"type": "array"},
                "mst": {"type": "object"},
                "tree_balance": {"type": "object"},
                "blind_spots": {"type": "object"},
                "ghost_nodes": {"type": "array"},
            },
            "required": [
                "schema_version", "preset", "stale", "summary",
                "articulation_points", "bridges", "bottlenecks", "mst",
                "tree_balance", "blind_spots", "ghost_nodes",
            ],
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


def _format_flow_mcp(file_path: str, func_name: str | None = None, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    return _format_flow_mcp_structured(file_path, func_name=func_name, max_chars=max_chars)[0]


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


_VALID_FLAGS = frozenset({
    "UNREACHABLE_CODE", "INFINITE_LOOP_RISK", "SWALLOWED_EXCEPTION",
    "INCONSISTENT_RETURN", "DEEP_NESTING", "HIGH_COMPLEXITY",
})


def _resolve_relative_confined(raw_path: str, project: str, workspace_root: Path | str | None) -> str:
    candidate = raw_path if Path(raw_path).is_absolute() else str(Path(project) / raw_path)
    try:
        return _resolve_confined(candidate, workspace_root)
    except ValueError:
        raise ValueError(f"path escapes workspace root: {raw_path}") from None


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
    if isinstance(raw, bool):
        if maximum is not None:
            raise ValueError(f"'{name}' must be an integer between {minimum} and {maximum}")
        raise ValueError(f"'{name}' must be a positive integer")
    val = int(raw)
    if val < minimum or (maximum is not None and val > maximum):
        if maximum is not None:
            raise ValueError(f"'{name}' must be an integer between {minimum} and {maximum}")
        raise ValueError(f"'{name}' must be a positive integer")
    return val


def _validate_clamped_limit(raw: Any, default: int) -> int:
    if raw is None:
        return default
    if isinstance(raw, bool):
        raise ValueError("'limit' must be an integer")
    return max(1, min(200, int(raw)))


_SCAN_SUMMARY_RE = re.compile(r"Scanned (\d+) files, (\d+) symbols, (\d+) modules")


def _call_build(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    argv = ["build", project, "-o", output, "--docs", "--cache"]
    if args.get("lang") is not None:
        argv.extend(["--lang", _validate_lang(args["lang"])])
    if args.get("hotspots") is not None:
        argv.extend(["--hotspots", str(_validate_int_range(args["hotspots"], "hotspots", 1))])
    if args.get("reviews"):
        reviews_path = _resolve_relative_confined(str(args["reviews"]), project, workspace_root)
        argv.extend(["--reviews", reviews_path])
    if args.get("report"):
        if not args.get("reviews"):
            raise ValueError("'report' requires 'reviews' to be provided")
        report_path = _resolve_relative_confined(str(args["report"]), project, workspace_root)
        argv.extend(["--report", report_path])
    if args.get("scope") is not None:
        scope_val = str(args["scope"]).strip()
        if not scope_val:
            raise ValueError("'scope' must not be empty")
        argv.extend(["--scope", scope_val])
    if args.get("refresh_readmes") is not None and _validate_bool(args["refresh_readmes"], "refresh_readmes"):
        argv.append("--refresh-readmes")
    if args.get("include_tests") is not None and _validate_bool(args["include_tests"], "include_tests"):
        argv.append("--include-tests")
    text = _run_cli(argv)
    structured: dict[str, Any] = {
        "status": "ok",
        "output": output,
        "summary": text,
        "truncated": text.endswith("chars omitted]"),
    }
    m = _SCAN_SUMMARY_RE.search(text)
    if m:
        structured["files_scanned"] = int(m.group(1))
        structured["modules"] = int(m.group(3))
    return text, structured


def _call_query(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    kind = args.get("kind")
    if kind not in QUERY_KINDS:
        raise ValueError(f"'kind' must be one of {', '.join(QUERY_KINDS)}")
    raw_target = args.get("target")
    if kind != "overview" and (raw_target is None or not str(raw_target).strip()):
        raise ValueError(f"'target' is required for kind='{kind}'")
    limit = _validate_clamped_limit(args.get("limit"), 40)
    depth_val = _validate_int_range(args["depth"], "depth", 1, 5) if args.get("depth") is not None else None
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
    data = load_graph_data(project_root=Path(project))
    res = run_query(
        data,
        str(kind),
        str(raw_target) if raw_target is not None else None,
        limit=limit,
        depth=depth_val,
    )
    return _truncate_text(format_query_result(res)), res


def _call_flow(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    if not args.get("file"):
        raise ValueError("'file' is required")
    file_path = _resolve_confined(str(args["file"]), workspace_root)
    func_name = str(args["function"]) if args.get("function") else None
    return _format_flow_mcp_structured(file_path, func_name=func_name)


def _call_findings(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    reviews_file: Path | None = None
    if args.get("reviews"):
        reviews_file = Path(_resolve_relative_confined(str(args["reviews"]), project, workspace_root))
    flag_val = str(args["flag"]).upper() if args.get("flag") is not None else None
    if flag_val is not None and flag_val not in _VALID_FLAGS:
        raise ValueError(f"invalid flag '{flag_val}'")
    min_cc_val = _validate_int_range(args["min_cc"], "min_cc", 1) if args.get("min_cc") is not None else None
    unreviewed = _validate_bool(args["unreviewed_only"], "unreviewed_only") if args.get("unreviewed_only") is not None else False
    limit_val = _validate_clamped_limit(args.get("limit"), 50)
    lang_val = _validate_lang(args["lang"]) if args.get("lang") is not None else None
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
    return _truncate_text(format_findings(res)), res


def _call_review_context(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    raw_syms = args.get("symbols")
    if not isinstance(raw_syms, list) or not raw_syms or len(raw_syms) > 10:
        raise ValueError("'symbols' must be a non-empty list of 1..10 symbol names")
    symbols = [str(s).strip() for s in raw_syms if isinstance(s, str) and s.strip()]
    if len(symbols) != len(raw_syms):
        raise ValueError("'symbols' must contain non-empty strings")
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
    output = _resolve_relative_confined(str(args.get("output") or "mindmap-out"), project, workspace_root)
    ctx_lines = _validate_int_range(args["context_lines"], "context_lines", 0, 50) if args.get("context_lines") is not None else 5
    lim = _validate_int_range(args["limit"], "limit", 1, 50) if args.get("limit") is not None else 15
    lang_val = _validate_lang(args.get("lang") or "en")
    res = query_review_context(
        Path(project),
        symbols,
        output=output,
        context_lines=ctx_lines,
        limit=lim,
        lang=lang_val,
    )
    return _truncate_text(format_review_context(res)), res


def _call_diff(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
    base = str(args.get("base") or "HEAD")
    limit = _validate_clamped_limit(args.get("limit"), 40)
    lang_val = _validate_lang(args.get("lang") or "en")
    proj_path = Path(project)
    data = load_graph_data(project_root=proj_path)
    res = query_diff(data, proj_path, base=base, limit=limit)
    return _truncate_text(format_diff_result(res, lang=lang_val)), res


def _call_audit(args: dict[str, Any], workspace_root: Path | str | None) -> tuple[str, dict[str, Any]]:
    project = _resolve_confined(str(args.get("project") or "."), workspace_root)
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


def call_tool_structured(
    name: str, args: dict[str, Any], workspace_root: Path | str | None = None
) -> tuple[str, dict[str, Any]]:
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise ValueError(f"unknown tool: {name}")
    return handler(args, workspace_root)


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
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            text, structured = call_tool_structured(
                params.get("name", ""), params.get("arguments") or {}, workspace_root=workspace_root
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
