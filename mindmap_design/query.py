"""Instant graph queries (callers, deps, file) over code_graph.json or a live scan."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import Config, load_config
from .scanner import CACHE_VERSION, CodeGraph, iter_source_file_stats

_GRAPH_MEM_CACHE: dict[Path, tuple[int, int, dict[str, Any]]] = {}


def _load_json_cached(path: Path) -> dict[str, Any]:
    resolved = path.resolve()
    st = resolved.stat()
    cached = _GRAPH_MEM_CACHE.get(resolved)
    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        _GRAPH_MEM_CACHE[resolved] = (st.st_mtime_ns, st.st_size, payload)
    return payload


def _is_cache_fresh(root: Path, cfg: Config, payload: dict[str, Any]) -> bool:
    """Return True if the file set and every cached file's mtime_ns and size match disk (single scandir pass)."""
    if payload.get("version") != CACHE_VERSION:
        return False
    files = payload.get("files")
    if not isinstance(files, dict):
        return False
    disk_stats = {rel: (st.st_mtime_ns, st.st_size) for _, rel, st in iter_source_file_stats(cfg)}
    if set(files.keys()) != set(disk_stats.keys()):
        return False
    for rel, info in files.items():
        if not isinstance(info, dict):
            return False
        if (info.get("mtime_ns"), info.get("size")) != disk_stats[rel]:
            return False
    return True


def load_graph_data(graph_path: Path | None = None, project_root: Path | None = None,
                    config_path: Path | None = None) -> dict[str, Any]:
    """Load graph JSON if present and fresh, otherwise scan ``project_root`` in memory."""
    if graph_path is not None:
        if not graph_path.is_file():
            raise FileNotFoundError(f"Graph file not found: {graph_path}")
        payload = _load_json_cached(graph_path)
        if project_root is not None and project_root.is_dir():
            root = project_root.resolve()
            if payload.get("root") == root.name:
                cfg = load_config(root, config_path.resolve() if config_path else None)
                if not _is_cache_fresh(root, cfg, payload):
                    return {**payload, "_stale": True}
        return payload

    root = (project_root or Path(".")).resolve()
    cfg = load_config(root, config_path.resolve() if config_path else None)
    default_cache = root / "mindmap-out" / "code_graph.json"
    if default_cache.is_file():
        try:
            payload = _load_json_cached(default_cache)
        except (OSError, ValueError):
            payload = None
        if isinstance(payload, dict) and _is_cache_fresh(root, cfg, payload):
            return payload

    graph = CodeGraph(cfg).scan(cache_path=default_cache if default_cache.is_file() else None)
    return {
        "root": graph.root.name,
        "files": graph.files,
        "edges": [[a, b, n] for (a, b), n in sorted(graph.edges.items())],
        "callers": dict(graph.callers),
        "callers_by_id": dict(graph.callers_by_id),
        "tables": sorted(graph.known_tables),
        "table_schemas": graph.table_schemas,
        "stats": graph.stats,
        "truncated": {
            "callers": graph.truncated_callers,
            "callers_by_id": graph.truncated_callers_by_id,
            "files": sorted(set(graph.truncated_files)),
        },
    }


def _find_definitions(files: dict[str, Any], symbol: str) -> list[tuple[str, dict[str, Any]]]:
    exact_id = [(rel, sym) for rel, info in files.items() for sym in info.get("symbols", []) if sym.get("id") == symbol]
    if exact_id:
        return exact_id
    if "." in symbol:
        exact_qual = [
            (rel, sym) for rel, info in files.items() for sym in info.get("symbols", [])
            if sym.get("parent") and f"{sym['parent']}.{sym['name']}" == symbol
        ]
        if exact_qual:
            return exact_qual
    exact = [(rel, sym) for rel, info in files.items() for sym in info.get("symbols", []) if sym["name"] == symbol]
    if exact:
        return exact
    q = symbol.lower()
    return [
        (rel, sym) for rel, info in files.items() for sym in info.get("symbols", [])
        if q in sym["name"].lower() or q in str(sym.get("id", "")).lower()
    ]


def _stale_note(data: dict[str, Any]) -> str:
    return "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if data.get("_stale") else ""


def format_callers(data: dict[str, Any], symbol: str, limit: int = 40) -> str:
    files = data.get("files", {})
    callers_map = data.get("callers", {})
    callers_by_id = data.get("callers_by_id") or {}
    trunc = data.get("truncated") or {}
    trunc_callers = trunc.get("callers", {})
    trunc_by_id = trunc.get("callers_by_id") or {}
    defs = _find_definitions(files, symbol)
    if not defs and symbol not in callers_map and symbol not in callers_by_id:
        return f"No symbol matching '{symbol}' found." + _stale_note(data)

    lines: list[str] = []
    if defs:
        lines.append(f"Definitions ({len(defs)}):")
        for rel, sym in defs[:20]:
            doc = f" — {sym['doc']}" if sym.get("doc") else ""
            sid = sym.get("id")
            label = f"{sid}" if sid else f"{sym['name']} @ {rel}:{sym['line']}"
            lines.append(f"  {sym['name']} ({sym['kind']}) @ {rel}:{sym['line']} [{label}]{doc}")

    if defs and callers_by_id:
        for rel, sym in defs[:5]:
            sid = sym.get("id") or f"{rel}::{sym['name']}"
            exact_calls = callers_by_id.get(sid, [])
            bare_name = sym["name"]
            name_only = [c for c in callers_map.get(bare_name, []) if c.get("confidence") == "name-only"]
            combined = exact_calls + name_only
            shown_calls = combined[:max(1, limit)]
            total = max(len(combined), int(trunc_by_id.get(sid, 0)) + len(name_only))
            lines.append(f"Callers of {sid} ({total}):")
            if not combined:
                lines.append("  (none)")
            for c in shown_calls:
                conf = c.get("confidence")
                tag = f" [{conf}]" if conf else ""
                lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){tag}")
            if total > len(shown_calls):
                lines.append(f"  ... [truncated: showing {len(shown_calls)} of {total} callers]")
        return "\n".join(lines) + _stale_note(data)

    matched_names = sorted({sym["name"] for _, sym in defs}) or [symbol]
    for name in matched_names[:5]:
        calls = callers_map.get(name, [])
        shown_calls = calls[:max(1, limit)]
        total = max(len(calls), int(trunc_callers.get(name, 0)))
        lines.append(f"Callers of {name} ({total}):")
        if not calls:
            lines.append("  (none)")
        for c in shown_calls:
            conf = c.get("confidence")
            tag = f" [{conf}]" if conf else ""
            lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){tag}")
        if total > len(shown_calls):
            lines.append(f"  ... [truncated: showing {len(shown_calls)} of {total} callers]")
    return "\n".join(lines) + _stale_note(data)


def _resolve_file_matches(files: dict[str, Any], target: str) -> list[str]:
    norm = target.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm in files:
        return [norm]
    q = norm.lower()
    return sorted(rel for rel in files if q in rel.lower())


def format_deps(data: dict[str, Any], target: str) -> str:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return f"No file matching '{target}' found."
    rel = matches[0]
    edges = data.get("edges", [])
    outgoing = sorted((b, w) for a, b, w in edges if a == rel)
    incoming = sorted((a, w) for a, b, w in edges if b == rel)
    lines = [f"File: {rel}"]
    if len(matches) > 1:
        others = ", ".join(matches[1:5])
        lines.append(f"Note: matched {len(matches)} files; showing first. Others: {others}")
    lines.append(f"Depends on ({len(outgoing)}):")
    lines.extend(f"  -> {dst} (weight {w})" for dst, w in outgoing) if outgoing else lines.append("  (none)")
    lines.append(f"Used by ({len(incoming)}):")
    lines.extend(f"  <- {src} (weight {w})" for src, w in incoming) if incoming else lines.append("  (none)")
    return "\n".join(lines) + _stale_note(data)


def format_file(data: dict[str, Any], target: str) -> str:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return f"No file matching '{target}' found."
    rel = matches[0]
    info = files[rel]
    lines = [f"File: {rel} ({info.get('lang', '?')}, {info.get('lines', 0)} lines)"]
    if len(matches) > 1:
        others = ", ".join(matches[1:5])
        lines.append(f"Note: matched {len(matches)} files; showing first. Others: {others}")
    if info.get("doc"):
        lines.append(f"Doc: {info['doc']}")
    if info.get("tables"):
        lines.append(f"Tables: {', '.join(info['tables'])}")
    if info.get("routes"):
        lines.append("Routes: " + ", ".join(r["route"] for r in info["routes"]))
    syms = info.get("symbols", [])
    lines.append(f"Symbols ({len(syms)}):")
    for sym in syms[:30]:
        doc = f" — {sym['doc']}" if sym.get("doc") else ""
        lines.append(f"  L{sym['line']}: {sym['kind']} {sym['name']}{doc}")
    lines.append(format_deps(data, rel))
    return "\n".join(lines)
