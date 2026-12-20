"""Instant graph queries (callers, callees, deps, file, search, overview, trace, tests_for, subclasses) and review context."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

from .config import Config, load_config
from .docs import query_findings
from .flow import analyze_python_file
from .scanner import CACHE_VERSION, CodeGraph, is_test_file, iter_source_file_stats, match_route_url

QUERY_KINDS: tuple[str, ...] = (
    "callers",
    "callees",
    "deps",
    "file",
    "search",
    "overview",
    "trace",
    "tests_for",
    "subclasses",
)

_SEARCH_PREFIXES = ("sym", "doc", "route", "table", "path")

_PY39_STDLIB = frozenset({
    "abc", "argparse", "ast", "asyncio", "base64", "bisect", "builtins", "collections",
    "concurrent", "configparser", "contextlib", "copy", "csv", "ctypes", "dataclasses",
    "datetime", "decimal", "difflib", "email", "enum", "errno", "fnmatch", "fractions",
    "functools", "gc", "getopt", "getpass", "glob", "gzip", "hashlib", "heapq", "hmac",
    "html", "http", "importlib", "inspect", "io", "ipaddress", "itertools", "json",
    "keyword", "linecache", "locale", "logging", "lzma", "math", "mimetypes", "multiprocessing",
    "numbers", "operator", "os", "pathlib", "pickle", "platform", "plistlib", "posixpath",
    "pprint", "profile", "pstats", "queue", "random", "re", "readline", "reprlib", "secrets",
    "select", "selectors", "shelve", "shlex", "shutil", "signal", "site", "smtplib", "socket",
    "socketserver", "sqlite3", "ssl", "stat", "statistics", "string", "struct", "subprocess",
    "sys", "sysconfig", "tarfile", "tempfile", "textwrap", "threading", "time", "timeit",
    "tkinter", "token", "tokenize", "traceback", "tracemalloc", "types", "typing",
    "unicodedata", "unittest", "urllib", "uuid", "venv", "warnings", "wave", "weakref",
    "webbrowser", "xml", "xmlrpc", "zipfile", "zipimport", "zlib",
})
_STDLIB_MODULES: frozenset[str] = frozenset(getattr(sys, "stdlib_module_names", _PY39_STDLIB))

_ENTRY_BASENAMES = {
    "main.py", "__main__.py", "cli.py", "app.py", "wsgi.py", "asgi.py", "manage.py",
    "server.py", "index.js", "index.ts", "server.js", "server.ts", "app.js", "app.ts",
    "main.go", "main.rs", "program.cs",
}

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


def load_graph_data(
    graph_path: Path | None = None,
    project_root: Path | None = None,
    config_path: Path | None = None,
    *,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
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
    if output_dir is not None:
        out_path = Path(output_dir)
        out_base = out_path if out_path.is_absolute() else (root / out_path)
    else:
        out_base = root / "mindmap-out"
    default_cache = out_base / "code_graph.json"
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


def _resolve_file_matches(files: dict[str, Any], target: str) -> list[str]:
    norm = target.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm in files:
        return [norm]
    q = norm.lower()
    return sorted(rel for rel in files if q in rel.lower())


def _symbol_id(rel: str, sym: dict[str, Any]) -> str:
    if sym.get("id"):
        return str(sym["id"])
    qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else sym["name"]
    return f"{rel}::{qual}"


def _clamp_depth(depth: int | None, default: int) -> int:
    val = default if depth is None else int(depth)
    if val < 1 or val > 5:
        raise ValueError(f"'depth' must be between 1 and 5, got {val}")
    return val


# --------------------------------------------------------------------------- callers / deps / file


def query_callers(data: dict[str, Any], symbol: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    callers_map = data.get("callers", {})
    callers_by_id = data.get("callers_by_id") or {}
    trunc = data.get("truncated") or {}
    trunc_callers = trunc.get("callers", {})
    trunc_by_id = trunc.get("callers_by_id") or {}
    defs = _find_definitions(files, symbol)
    lim = max(1, limit)

    if not defs and symbol not in callers_map and symbol not in callers_by_id:
        return {
            "kind": "callers",
            "target": symbol,
            "found": False,
            "definitions": [],
            "groups": [],
            "stale": bool(data.get("_stale")),
        }

    def_records = [
        {
            "id": _symbol_id(rel, sym),
            "name": sym["name"],
            "kind": sym["kind"],
            "file": rel,
            "line": sym["line"],
            "end_line": sym.get("end_line", sym["line"]),
            "parent": sym.get("parent", ""),
            "doc": sym.get("doc", ""),
            "raw_id": sym.get("id"),
        }
        for rel, sym in defs
    ]

    groups: list[dict[str, Any]] = []
    if defs and callers_by_id:
        for rel, sym in defs[:5]:
            sid = _symbol_id(rel, sym)
            exact_calls = callers_by_id.get(sid, [])
            bare_name = sym["name"]
            name_only = [c for c in callers_map.get(bare_name, []) if c.get("confidence") == "name-only"]
            combined = exact_calls + name_only
            shown = combined[:lim]
            total = max(len(combined), int(trunc_by_id.get(sid, 0)) + len(name_only))
            groups.append({
                "label": sid,
                "total": total,
                "shown": len(shown),
                "truncated": total > len(shown),
                "callers": shown,
            })
        return {
            "kind": "callers",
            "target": symbol,
            "found": True,
            "uses_id_index": True,
            "definitions": def_records,
            "groups": groups,
            "stale": bool(data.get("_stale")),
        }

    matched_names = sorted({sym["name"] for _, sym in defs}) or [symbol]
    for name in matched_names[:5]:
        calls = callers_map.get(name, [])
        shown = calls[:lim]
        total = max(len(calls), int(trunc_callers.get(name, 0)))
        groups.append({
            "label": name,
            "total": total,
            "shown": len(shown),
            "truncated": total > len(shown),
            "callers": shown,
        })
    return {
        "kind": "callers",
        "target": symbol,
        "found": True,
        "uses_id_index": False,
        "definitions": def_records,
        "groups": groups,
        "stale": bool(data.get("_stale")),
    }


def format_callers_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    if not res.get("found"):
        return f"No symbol matching '{res['target']}' found.{stale}"
    lines: list[str] = []
    defs = res.get("definitions") or []
    if defs:
        lines.append(f"Definitions ({len(defs)}):")
        for d in defs[:20]:
            doc = f" — {d['doc']}" if d.get("doc") else ""
            label = d.get("raw_id") or f"{d['name']} @ {d['file']}:{d['line']}"
            lines.append(f"  {d['name']} ({d['kind']}) @ {d['file']}:{d['line']} [{label}]{doc}")
    for grp in res.get("groups") or []:
        calls = grp.get("callers") or []
        total = grp["total"]
        lines.append(f"Callers of {grp['label']} ({total}):")
        if not calls:
            lines.append("  (none)")
        for c in calls:
            conf = c.get("confidence")
            tag = f" [{conf}]" if conf else ""
            lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){tag}")
        if total > len(calls):
            lines.append(f"  ... [truncated: showing {len(calls)} of {total} callers]")
    return "\n".join(lines) + stale


def format_callers(data: dict[str, Any], symbol: str, limit: int = 40) -> str:
    return format_callers_result(query_callers(data, symbol, limit=limit))


def query_deps(data: dict[str, Any], target: str) -> dict[str, Any]:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return {"kind": "deps", "target": target, "found": False, "stale": bool(data.get("_stale"))}
    rel = matches[0]
    edges = data.get("edges", [])
    outgoing = sorted((b, w) for a, b, w in edges if a == rel)
    incoming = sorted((a, w) for a, b, w in edges if b == rel)
    return {
        "kind": "deps",
        "target": target,
        "found": True,
        "file": rel,
        "other_matches": matches[1:5],
        "total_matches": len(matches),
        "depends_on": [{"file": dst, "weight": w} for dst, w in outgoing],
        "used_by": [{"file": src, "weight": w} for src, w in incoming],
        "stale": bool(data.get("_stale")),
    }


def format_deps_result(res: dict[str, Any]) -> str:
    if not res.get("found"):
        return f"No file matching '{res['target']}' found."
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    lines = [f"File: {res['file']}"]
    if res.get("total_matches", 1) > 1:
        others = ", ".join(res.get("other_matches") or [])
        lines.append(f"Note: matched {res['total_matches']} files; showing first. Others: {others}")
    outgoing = res.get("depends_on") or []
    incoming = res.get("used_by") or []
    lines.append(f"Depends on ({len(outgoing)}):")
    lines.extend(f"  -> {item['file']} (weight {item['weight']})" for item in outgoing) if outgoing else lines.append("  (none)")
    lines.append(f"Used by ({len(incoming)}):")
    lines.extend(f"  <- {item['file']} (weight {item['weight']})" for item in incoming) if incoming else lines.append("  (none)")
    return "\n".join(lines) + stale


def format_deps(data: dict[str, Any], target: str) -> str:
    return format_deps_result(query_deps(data, target))


def query_file(data: dict[str, Any], target: str) -> dict[str, Any]:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return {"kind": "file", "target": target, "found": False, "stale": bool(data.get("_stale"))}
    rel = matches[0]
    info = files[rel]
    deps = query_deps(data, rel)
    return {
        "kind": "file",
        "target": target,
        "found": True,
        "file": rel,
        "lang": info.get("lang", "?"),
        "role": info.get("role", "code"),
        "lines": info.get("lines", 0),
        "doc": info.get("doc", ""),
        "tables": list(info.get("tables") or []),
        "routes": list(info.get("routes") or []),
        "symbols": list(info.get("symbols") or []),
        "other_matches": matches[1:5],
        "total_matches": len(matches),
        "deps": deps,
        "stale": bool(data.get("_stale")),
    }


def format_file_result(res: dict[str, Any]) -> str:
    if not res.get("found"):
        return f"No file matching '{res['target']}' found."
    lines = [f"File: {res['file']} ({res.get('lang', '?')}, {res.get('lines', 0)} lines)"]
    if res.get("total_matches", 1) > 1:
        others = ", ".join(res.get("other_matches") or [])
        lines.append(f"Note: matched {res['total_matches']} files; showing first. Others: {others}")
    if res.get("doc"):
        lines.append(f"Doc: {res['doc']}")
    if res.get("tables"):
        lines.append(f"Tables: {', '.join(res['tables'])}")
    if res.get("routes"):
        lines.append("Routes: " + ", ".join(r["route"] for r in res["routes"]))
    syms = res.get("symbols") or []
    lines.append(f"Symbols ({len(syms)}):")
    for sym in syms[:30]:
        doc = f" — {sym['doc']}" if sym.get("doc") else ""
        lines.append(f"  L{sym['line']}: {sym['kind']} {sym['name']}{doc}")
    lines.append(format_deps_result(res["deps"]))
    return "\n".join(lines)


def format_file(data: dict[str, Any], target: str) -> str:
    return format_file_result(query_file(data, target))


# --------------------------------------------------------------------------- search


def _parse_search_target(target: str) -> tuple[str | None, str]:
    raw = target.strip()
    if ":" in raw:
        head, tail = raw.split(":", 1)
        if head.lower() in _SEARCH_PREFIXES:
            return head.lower(), tail.strip()
    return None, raw


def _split_path_line(term: str) -> tuple[str, int | None]:
    if ":" not in term:
        return term, None
    head, tail = term.rsplit(":", 1)
    if tail.isdigit() and head:
        return head, int(tail)
    return term, None


def query_search(data: dict[str, Any], target: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    scope, term = _parse_search_target(target)
    if not term:
        raise ValueError("search target must not be empty")
    q = term.lower()
    lim = max(1, limit)
    matches: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, str]] = set()

    def add(rank: int, mtype: str, file_path: str, line: int, label: str, extra: dict[str, Any] | None = None) -> None:
        key = (mtype, file_path, line, label)
        if key in seen:
            return
        seen.add(key)
        item: dict[str, Any] = {"type": mtype, "file": file_path, "line": line, "label": label, "_rank": rank}
        if extra:
            item.update(extra)
        matches.append(item)

    if scope in (None, "sym"):
        for rel, info in files.items():
            for sym in info.get("symbols") or []:
                name = sym["name"]
                qual = f"{sym['parent']}.{name}" if sym.get("parent") else name
                sid = _symbol_id(rel, sym)
                if sid == term or qual == term or name == term:
                    rank = 0
                elif name.lower().startswith(q) or qual.lower().startswith(q):
                    rank = 1
                elif q in name.lower() or q in qual.lower() or ("::" in term and q in sid.lower()):
                    rank = 2
                else:
                    continue
                add(rank, "sym", rel, int(sym["line"]), qual, {
                    "symbol_id": sid,
                    "symbol_kind": sym["kind"],
                    "end_line": sym.get("end_line", sym["line"]),
                    "doc": sym.get("doc", ""),
                })

    if scope in (None, "doc"):
        for rel, info in files.items():
            fdoc = info.get("doc") or ""
            if fdoc and q in fdoc.lower():
                add(1, "doc", rel, 1, rel, {"doc": fdoc, "scope": "file"})
            for sym in info.get("symbols") or []:
                sdoc = sym.get("doc") or ""
                if sdoc and q in sdoc.lower():
                    qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else sym["name"]
                    add(1, "doc", rel, int(sym["line"]), qual, {"doc": sdoc, "scope": "symbol"})

    if scope in (None, "route"):
        all_api_calls: list[tuple[str, dict[str, Any]]] = []
        for c_rel, c_info in files.items():
            for ac in c_info.get("api_calls") or []:
                all_api_calls.append((c_rel, ac))
        for rel, info in files.items():
            for r in info.get("routes") or []:
                route_str = str(r.get("route") or "")
                handler = str(r.get("handler") or "")
                if q in route_str.lower() or q in handler.lower():
                    rank = 0 if route_str.lower() == q else 1
                    clients: list[dict[str, Any]] = []
                    for c_rel, ac in all_api_calls:
                        conf = match_route_url(route_str, str(ac.get("url") or ""), str(ac.get("method") or ""))
                        if conf:
                            clients.append({
                                "file": c_rel,
                                "line": int(ac.get("line") or 1),
                                "caller": str(ac.get("caller") or "<module>"),
                                "url": str(ac.get("url") or ""),
                                "method": str(ac.get("method") or ""),
                                "confidence": conf,
                            })
                    clients.sort(key=lambda c: (c["confidence"] != "exact", c["file"], c["line"]))
                    add(rank, "route", rel, int(r.get("line") or 1), route_str, {
                        "handler": handler,
                        "clients": clients[:15],
                    })

    if scope in (None, "table"):
        table_files: dict[str, list[str]] = defaultdict(list)
        for rel, info in files.items():
            for tbl in info.get("tables") or []:
                table_files[str(tbl)].append(rel)
        known_tables = sorted(set(data.get("tables") or []) | set(table_files.keys()))
        schemas = data.get("table_schemas") or {}
        for tbl in known_tables:
            if q in tbl.lower():
                rank = 0 if tbl.lower() == q else 1
                refs = sorted(table_files.get(tbl, []))
                by_mod: dict[str, list[str]] = defaultdict(list)
                for ref in refs:
                    by_mod[_module_bucket(ref)].append(ref)
                # Round-robin across modules/stacks so alphabetically earlier stack never hides others
                balanced: list[str] = []
                buckets = [list(by_mod[k]) for k in sorted(by_mod)]
                idx = 0
                while len(balanced) < 10 and any(idx < len(b) for b in buckets):
                    for b in buckets:
                        if idx < len(b):
                            balanced.append(b[idx])
                            if len(balanced) >= 10:
                                break
                    idx += 1
                add(rank, "table", balanced[0] if balanced else "<schema>", 0, tbl, {
                    "files": balanced,
                    "files_by_module": {k: by_mod[k][:5] for k in sorted(by_mod)},
                    "file_count": len(refs),
                    "has_ddl": tbl.lower() in schemas,
                })

    if scope in (None, "path"):
        path_term, line_no = _split_path_line(term)
        path_q = path_term.replace("\\", "/").lstrip("./").lower()
        for rel, info in files.items():
            if path_q in rel.lower():
                rank = 0 if rel.lower() == path_q else 1
                enclosing: dict[str, Any] | None = None
                if line_no is not None:
                    candidates = [
                        sym for sym in info.get("symbols") or []
                        if int(sym["line"]) <= line_no <= int(sym.get("end_line", sym["line"]))
                    ]
                    if candidates:
                        best = min(candidates, key=lambda s: (int(s.get("end_line", s["line"])) - int(s["line"]), -int(s["line"])))
                        qual = f"{best['parent']}.{best['name']}" if best.get("parent") else best["name"]
                        enclosing = {"symbol_id": _symbol_id(rel, best), "name": qual, "line": best["line"]}
                add(rank, "path", rel, line_no or 1, rel, {
                    "lang": info.get("lang", "?"),
                    "lines": info.get("lines", 0),
                    "enclosing": enclosing,
                })

    type_order = {"sym": 0, "route": 1, "table": 2, "path": 3, "doc": 4}
    matches.sort(key=lambda m: (m["_rank"], type_order.get(m["type"], 9), m["file"], m["line"], m["label"]))
    for m in matches:
        m.pop("_rank", None)
    shown = matches[:lim]
    return {
        "kind": "search",
        "target": target,
        "filter": scope or "all",
        "term": term,
        "total": len(matches),
        "shown": len(shown),
        "truncated": len(matches) > len(shown),
        "matches": shown,
        "stale": bool(data.get("_stale")),
    }


def format_search_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    total = res["total"]
    shown = res["shown"]
    lines = [f"Search ({res['filter']}) for '{res['term']}': {total} match(es)"]
    if not res["matches"]:
        lines.append("  (none)")
        return "\n".join(lines) + stale
    for m in res["matches"]:
        mtype = m["type"]
        if mtype == "sym":
            doc = f" — {m['doc']}" if m.get("doc") else ""
            lines.append(f"  [sym] {m['label']} ({m['symbol_kind']}) @ {m['file']}:{m['line']}{doc}")
        elif mtype == "doc":
            lines.append(f"  [doc] {m['label']} @ {m['file']}:{m['line']} — {m['doc']}")
        elif mtype == "route":
            handler = f" -> {m['handler']}" if m.get("handler") else ""
            clients = m.get("clients") or []
            cli_txt = ""
            if clients:
                cli_txt = " | clients: " + ", ".join(
                    f"{c['file']}:{c['line']} [{c['confidence']}]" for c in clients[:4]
                )
            lines.append(f"  [route] {m['label']} @ {m['file']}:{m['line']}{handler}{cli_txt}")
        elif mtype == "table":
            ddl = " [DDL]" if m.get("has_ddl") else ""
            refs = ", ".join(m.get("files") or []) or "(schema only)"
            lines.append(f"  [table] {m['label']}{ddl} — {m['file_count']} file(s): {refs}")
        else:
            enc = m.get("enclosing")
            enc_txt = f" -> {enc['name']} (L{enc['line']})" if enc else ""
            lines.append(f"  [path] {m['file']}:{m['line']} ({m['lang']}, {m['lines']} lines){enc_txt}")
    if res.get("truncated"):
        lines.append(f"... [truncated: showing {shown} of {total} matches]")
    return "\n".join(lines) + stale


# --------------------------------------------------------------------------- overview


def _module_bucket(rel: str) -> str:
    parts = Path(rel).parts
    if len(parts) <= 1:
        return "(root)"
    if len(parts) >= 3 and parts[0] in ("src", "app", "packages", "libs", "services", "modules"):
        return f"{parts[0]}/{parts[1]}"
    return parts[0]


def _internal_package_roots(files: dict[str, Any]) -> set[str]:
    roots: set[str] = set()
    for rel in files:
        parts = Path(rel).parts
        if parts:
            roots.add(Path(parts[0]).stem)
        if len(parts) >= 2 and parts[0] in ("src", "lib", "app"):
            roots.add(Path(parts[1]).stem)
    return roots


def query_overview(data: dict[str, Any], target: str | None = None, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    prefix = (target or "").replace("\\", "/").strip().lstrip("./").rstrip("/")
    scoped_items = [
        (rel, info) for rel, info in files.items()
        if not prefix or rel == prefix or rel.startswith(prefix + "/")
    ]
    code_items = [(rel, info) for rel, info in scoped_items if info.get("role", "code") != "test" and not is_test_file(rel)]
    test_count = len(scoped_items) - len(code_items)

    lang_counts: Counter[str] = Counter()
    mod_counts: Counter[str] = Counter()
    total_lines = 0
    total_symbols = 0
    total_routes = 0
    tables_seen: set[str] = set()
    route_files: list[str] = []

    for rel, info in code_items:
        lang_counts[str(info.get("lang") or "unknown")] += 1
        mod_counts[_module_bucket(rel)] += 1
        total_lines += int(info.get("lines") or 0)
        total_symbols += len(info.get("symbols") or [])
        routes = info.get("routes") or []
        total_routes += len(routes)
        if routes:
            route_files.append(rel)
        tables_seen.update(info.get("tables") or [])

    scoped_set = {rel for rel, _ in scoped_items}
    edges = [e for e in (data.get("edges") or []) if e[0] in scoped_set and e[1] in scoped_set]
    incoming: Counter[str] = Counter()
    outgoing: Counter[str] = Counter()
    for a, b, _ in edges:
        outgoing[a] += 1
        incoming[b] += 1

    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    trunc = data.get("truncated") or {}
    trunc_by_id = trunc.get("callers_by_id") or {}
    trunc_callers = trunc.get("callers") or {}

    hubs: list[dict[str, Any]] = []
    for rel, info in code_items:
        for sym in info.get("symbols") or []:
            sid = _symbol_id(rel, sym)
            if callers_by_id:
                fan_in = max(len(callers_by_id.get(sid, [])), int(trunc_by_id.get(sid, 0)))
            else:
                fan_in = max(len(callers_map.get(sym["name"], [])), int(trunc_callers.get(sym["name"], 0)))
            if fan_in > 0:
                qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else sym["name"]
                hubs.append({"symbol_id": sid, "name": qual, "kind": sym["kind"], "file": rel, "line": sym["line"], "fan_in": fan_in})
    hubs.sort(key=lambda h: (-h["fan_in"], h["file"], h["line"]))

    entry_points: list[str] = []
    entry_seen: set[str] = set()
    for rel, _info in code_items:
        if Path(rel).name.lower() in _ENTRY_BASENAMES and rel not in entry_seen:
            entry_seen.add(rel)
            entry_points.append(rel)
    for rel in sorted(route_files):
        if rel not in entry_seen:
            entry_seen.add(rel)
            entry_points.append(rel)
    for rel, _info in code_items:
        if incoming[rel] == 0 and outgoing[rel] > 0 and rel not in entry_seen:
            entry_seen.add(rel)
            entry_points.append(rel)

    internal_roots = _internal_package_roots(files)
    ext_counts: Counter[str] = Counter()
    for _rel, info in code_items:
        lang = info.get("lang")
        seen_in_file: set[str] = set()
        for imp in info.get("imports") or []:
            spec = str(imp).strip()
            if not spec or spec.startswith((".", "@/", "~/")):
                continue
            pkg = spec.split("/", 1)[0] if "/" in spec else spec.split(".", 1)[0]
            if not pkg or pkg in internal_roots:
                continue
            if lang == "python" and pkg in _STDLIB_MODULES:
                continue
            seen_in_file.add(pkg)
        for pkg in seen_in_file:
            ext_counts[pkg] += 1

    raw_stats = dict(data.get("stats") or {})
    exact_c = int(raw_stats.get("exact_calls") or 0)
    name_c = int(raw_stats.get("name_only_calls") or 0)
    unres_c = int(raw_stats.get("unresolved_calls") or 0)
    resolved_total = exact_c + name_c
    exact_pct = round((exact_c * 100.0) / resolved_total, 1) if resolved_total else 0.0

    lim = max(1, min(limit, 12))
    return {
        "kind": "overview",
        "root": data.get("root", "Project"),
        "scope": prefix or None,
        "code_files": len(code_items),
        "test_files": test_count,
        "total_lines": total_lines,
        "total_symbols": total_symbols,
        "total_edges": len(edges),
        "total_routes": total_routes,
        "total_tables": len(tables_seen or data.get("tables") or []),
        "languages": [{"lang": k, "files": v} for k, v in lang_counts.most_common()],
        "modules": [{"module": k, "files": v} for k, v in mod_counts.most_common(min(8, lim))],
        "hubs": hubs[:min(8, lim)],
        "entry_points": entry_points[:min(8, lim)],
        "external_deps": [{"package": k, "files": v} for k, v in ext_counts.most_common(min(10, lim))],
        "stats": {
            "exact_calls": exact_c,
            "name_only_calls": name_c,
            "unresolved_calls": unres_c,
            "exact_pct": exact_pct,
            "unparsed_files": list(raw_stats.get("unparsed_files") or []),
            "truncated_callers": int(raw_stats.get("truncated_callers") or 0),
            "truncated_files": int(raw_stats.get("truncated_files") or 0),
        },
        "stale": bool(data.get("_stale")),
    }


def format_overview_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    scope_txt = f" [scope: {res['scope']}]" if res.get("scope") else ""
    lines = [
        f"Overview: {res['root']}{scope_txt}",
        f"Files: {res['code_files']} code, {res['test_files']} test | Lines: {res['total_lines']} | "
        f"Symbols: {res['total_symbols']} | Edges: {res['total_edges']} | Routes: {res['total_routes']} | Tables: {res['total_tables']}",
    ]
    langs = res.get("languages") or []
    if langs:
        lines.append("Languages: " + ", ".join(f"{x['lang']} ({x['files']})" for x in langs))
    mods = res.get("modules") or []
    if mods:
        lines.append("Top modules: " + ", ".join(f"{x['module']} ({x['files']})" for x in mods))
    hubs = res.get("hubs") or []
    if hubs:
        lines.append("Hub symbols (fan-in):")
        for h in hubs:
            lines.append(f"  {h['name']} ({h['kind']}) @ {h['file']}:{h['line']} — {h['fan_in']} callers")
    entries = res.get("entry_points") or []
    if entries:
        lines.append("Entry points: " + ", ".join(entries))
    exts = res.get("external_deps") or []
    if exts:
        lines.append("External deps: " + ", ".join(f"{x['package']} ({x['files']})" for x in exts))
    st = res.get("stats") or {}
    if st.get("exact_calls") or st.get("name_only_calls") or st.get("unresolved_calls"):
        lines.append(
            f"Call precision: {st['exact_calls']} exact ({st['exact_pct']}% of resolved), "
            f"{st['name_only_calls']} name-only, {st['unresolved_calls']} unresolved | "
            f"unparsed={len(st.get('unparsed_files') or [])}, truncated_callers={st.get('truncated_callers', 0)}"
        )
    if any(x["lang"] != "python" for x in langs):
        lines.append("Precision note: Python uses AST analysis; JS/TS and other languages use regex/best-effort.")
    return "\n".join(lines) + stale


# --------------------------------------------------------------------------- callees & trace


def _build_def_lookup(files: dict[str, Any]) -> tuple[dict[str, tuple[str, dict[str, Any]]], dict[str, list[tuple[str, dict[str, Any]]]]]:
    by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    by_name: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for rel, info in files.items():
        for sym in info.get("symbols") or []:
            sid = _symbol_id(rel, sym)
            by_id[sid] = (rel, sym)
            by_name[sym["name"]].append((rel, sym))
    return by_id, by_name


def _scope_for_symbol(sym: dict[str, Any]) -> str:
    return f"{sym['parent']}.{sym['name']}" if sym.get("parent") else sym["name"]


def query_callees(data: dict[str, Any], target: str, depth: int = 1, limit: int = 40) -> dict[str, Any]:
    d = _clamp_depth(depth, 1)
    lim = max(1, limit)
    files = data.get("files", {})
    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    by_id, by_name = _build_def_lookup(files)

    # Invert callers_by_id (exact) + callers (name-only or legacy v3) keyed by (caller_file, caller_scope)
    outgoing_by_scope: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for target_sid, recs in callers_by_id.items():
        for rec in recs:
            outgoing_by_scope[(rec["file"], rec.get("caller", "<module>"))].append({
                "to_id": target_sid,
                "to_name": by_id[target_sid][1]["name"] if target_sid in by_id else target_sid.split("::", 1)[-1],
                "line": rec["line"],
                "confidence": rec.get("confidence", "exact"),
            })
    for bare, recs in callers_map.items():
        for rec in recs:
            if callers_by_id and rec.get("confidence") == "exact":
                continue
            outgoing_by_scope[(rec["file"], rec.get("caller", "<module>"))].append({
                "to_id": rec.get("target_id") or bare,
                "to_name": bare,
                "line": rec["line"],
                "confidence": rec.get("confidence", "name-only"),
            })

    defs = _find_definitions(files, target)
    roots: list[tuple[str, str, str]] = []  # (node_key, file, scope_or_prefix)
    is_file_mode = False
    if defs:
        for rel, sym in defs[:5]:
            if sym["kind"] == "class":
                for s in files.get(rel, {}).get("symbols") or []:
                    if s.get("parent") == sym["name"]:
                        roots.append((_symbol_id(rel, s), rel, _scope_for_symbol(s)))
                roots.append((_symbol_id(rel, sym), rel, sym["name"]))
            else:
                roots.append((_symbol_id(rel, sym), rel, _scope_for_symbol(sym)))
    else:
        fmatches = _resolve_file_matches(files, target)
        if not fmatches:
            return {"kind": "callees", "target": target, "found": False, "depth": d, "edges": [], "stale": bool(data.get("_stale"))}
        is_file_mode = True
        rel = fmatches[0]
        for (cfile, cscope) in sorted(outgoing_by_scope):
            if cfile == rel:
                roots.append((f"{rel}::{cscope}", rel, cscope))

    edges_out: list[dict[str, Any]] = []
    seen_edges: set[tuple[int, str, str, int]] = set()
    visited: set[str] = {r[0] for r in roots}
    queue: deque[tuple[int, str, str, str]] = deque((1, nk, f, sc) for nk, f, sc in roots)
    cycles = 0

    while queue and len(edges_out) < lim:
        lvl, from_key, cfile, cscope = queue.popleft()
        calls = list(outgoing_by_scope.get((cfile, cscope), []))
        calls.sort(key=lambda c: (0 if c["confidence"] == "exact" else 1, c["line"], c["to_id"]))
        cap = 15 if lvl > 1 else len(calls)
        for call in calls[:cap]:
            if len(edges_out) >= lim:
                break
            to_id = call["to_id"]
            ekey = (lvl, from_key, to_id, int(call["line"]))
            if ekey in seen_edges:
                continue
            seen_edges.add(ekey)
            is_cycle = to_id in visited and to_id in by_id
            if is_cycle:
                cycles += 1
            edges_out.append({
                "level": lvl,
                "from": from_key,
                "to": to_id,
                "to_name": call["to_name"],
                "file": cfile,
                "line": call["line"],
                "confidence": call["confidence"],
                "cycle": is_cycle,
            })
            if lvl < d and not is_cycle:
                if to_id in by_id:
                    tfile, tsym = by_id[to_id]
                    visited.add(to_id)
                    queue.append((lvl + 1, to_id, tfile, _scope_for_symbol(tsym)))
                elif call["confidence"] == "name-only" and len(by_name.get(call["to_name"], [])) == 1:
                    tfile, tsym = by_name[call["to_name"]][0]
                    nsid = _symbol_id(tfile, tsym)
                    if nsid not in visited:
                        visited.add(nsid)
                        queue.append((lvl + 1, nsid, tfile, _scope_for_symbol(tsym)))

    exact_c = sum(1 for e in edges_out if e["confidence"] == "exact")
    name_c = sum(1 for e in edges_out if e["confidence"] != "exact")
    return {
        "kind": "callees",
        "target": target,
        "found": True,
        "is_file_mode": is_file_mode,
        "depth": d,
        "roots": [r[0] for r in roots[:10]],
        "edges": edges_out,
        "exact_count": exact_c,
        "name_only_count": name_c,
        "cycles": cycles,
        "shown": len(edges_out),
        "truncated": len(edges_out) >= lim and bool(queue),
        "stale": bool(data.get("_stale")),
    }


def format_callees_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    if not res.get("found"):
        return f"No symbol or file matching '{res['target']}' found.{stale}"
    edges = res.get("edges") or []
    lines = [
        f"Callees of '{res['target']}' (depth={res['depth']}, {len(edges)} edge(s), "
        f"exact={res['exact_count']}, name-only={res['name_only_count']}):"
    ]
    if not edges:
        lines.append("  (none)")
    for e in edges:
        indent = "  " * e["level"]
        cyc = " [cycle]" if e.get("cycle") else ""
        lines.append(f"{indent}-> {e['to']} ({e['file']}:{e['line']}) [{e['confidence']}]{cyc}")
    if res.get("truncated"):
        lines.append(f"... [truncated at limit={len(edges)}]")
    return "\n".join(lines) + stale


def query_trace(data: dict[str, Any], target: str, depth: int = 3, limit: int = 40) -> dict[str, Any]:
    d = _clamp_depth(depth, 3)
    lim = max(1, limit)
    files = data.get("files", {})
    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    trunc = data.get("truncated") or {}
    trunc_by_id = trunc.get("callers_by_id") or {}
    trunc_callers = trunc.get("callers") or {}
    by_id, _by_name = _build_def_lookup(files)

    defs = _find_definitions(files, target)
    if not defs and target not in callers_map and target not in callers_by_id:
        return {"kind": "trace", "target": target, "found": False, "depth": d, "edges": [], "stale": bool(data.get("_stale"))}

    queue: deque[tuple[int, str, str]] = deque()  # (level, sid, bare_name)
    visited: set[str] = set()
    roots: list[str] = []
    for rel, sym in defs[:5]:
        sid = _symbol_id(rel, sym)
        if sid not in visited:
            visited.add(sid)
            roots.append(sid)
            queue.append((1, sid, sym["name"]))
    if not defs:
        visited.add(target)
        roots.append(target)
        queue.append((1, target, target))

    edges_out: list[dict[str, Any]] = []
    seen_edges: set[tuple[int, str, str, int]] = set()
    truncated_nodes: list[str] = []
    cycles = 0

    while queue and len(edges_out) < lim:
        lvl, sid, bare = queue.popleft()
        if callers_by_id:
            exact_list = callers_by_id.get(sid, [])
            name_only_list = [c for c in callers_map.get(bare, []) if c.get("confidence") == "name-only"]
            if int(trunc_by_id.get(sid, 0)) > len(exact_list) and sid not in truncated_nodes:
                truncated_nodes.append(sid)
            if lvl >= 2 and exact_list and len(name_only_list) > 3:
                name_only_list = name_only_list[:3]
                if sid not in truncated_nodes:
                    truncated_nodes.append(sid)
            combined = exact_list + name_only_list
        else:
            combined = list(callers_map.get(bare, []))
            if int(trunc_callers.get(bare, 0)) > len(combined) and bare not in truncated_nodes:
                truncated_nodes.append(bare)

        branch_cap = 10 if lvl >= 2 else len(combined)
        if len(combined) > branch_cap and sid not in truncated_nodes:
            truncated_nodes.append(sid)

        for c in combined[:branch_cap]:
            if len(edges_out) >= lim:
                break
            cfile = c["file"]
            cscope = c.get("caller", "<module>")
            caller_key = f"{cfile}::{cscope}" if cscope != "<module>" else f"{cfile}::<module>"
            conf = c.get("confidence", "name-only")
            ekey = (lvl, sid, caller_key, int(c["line"]))
            if ekey in seen_edges:
                continue
            seen_edges.add(ekey)
            is_cycle = caller_key in visited and caller_key in by_id
            if is_cycle:
                cycles += 1
            edges_out.append({
                "level": lvl,
                "to": sid,
                "from": caller_key,
                "file": cfile,
                "line": c["line"],
                "caller": cscope,
                "confidence": conf,
                "cycle": is_cycle,
            })
            if lvl < d and not is_cycle and cscope != "<module>" and caller_key in by_id:
                visited.add(caller_key)
                _, csym = by_id[caller_key]
                queue.append((lvl + 1, caller_key, csym["name"]))

    exact_c = sum(1 for e in edges_out if e["confidence"] == "exact")
    name_c = sum(1 for e in edges_out if e["confidence"] != "exact")
    total_e = exact_c + name_c
    name_ratio = round((name_c * 100.0) / total_e, 1) if total_e else 0.0
    return {
        "kind": "trace",
        "target": target,
        "found": True,
        "depth": d,
        "roots": roots,
        "edges": edges_out,
        "exact_count": exact_c,
        "name_only_count": name_c,
        "name_only_ratio": name_ratio,
        "truncated_nodes": truncated_nodes[:20],
        "cycles": cycles,
        "shown": len(edges_out),
        "truncated": len(edges_out) >= lim and bool(queue),
        "stale": bool(data.get("_stale")),
    }


def format_trace_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    if not res.get("found"):
        return f"No symbol matching '{res['target']}' found.{stale}"
    edges = res.get("edges") or []
    lines = [
        f"Trace callers of '{res['target']}' (depth={res['depth']}, {len(edges)} edge(s), "
        f"exact={res['exact_count']}, name-only={res['name_only_count']} [{res['name_only_ratio']}%]):"
    ]
    if not edges:
        lines.append("  (none)")
    for e in edges:
        indent = "  " * e["level"]
        cyc = " [cycle]" if e.get("cycle") else ""
        lines.append(f"{indent}<- {e['from']} @ {e['file']}:{e['line']} -> {e['to']} [{e['confidence']}]{cyc}")
    if res.get("truncated_nodes"):
        lines.append("Note: caller list capped/truncated at: " + ", ".join(res["truncated_nodes"][:5]))
    if res.get("truncated"):
        lines.append(f"... [truncated at limit={len(edges)}]")
    return "\n".join(lines) + stale


# --------------------------------------------------------------------------- tests_for & subclasses


def _naming_matches_test(test_rel: str, target_stem: str) -> bool:
    tname = Path(test_rel).name.lower()
    stem = target_stem.lower()
    if len(stem) < 2:
        return False
    return (
        tname.startswith(f"test_{stem}")
        or tname.startswith(f"{stem}_test.")
        or tname.startswith(f"{stem}.test.")
        or tname.startswith(f"{stem}.spec.")
        or f"_{stem}_" in tname
        or f"/{stem}" in test_rel.lower()
    )


def query_tests_for(data: dict[str, Any], target: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    lim = max(1, limit)
    test_files = sorted(rel for rel, info in files.items() if info.get("role") == "test" or is_test_file(rel))
    test_set = set(test_files)

    # Resolve target as file(s) and/or symbol definition(s)
    file_matches = [m for m in _resolve_file_matches(files, target) if m not in test_set]
    defs = [(rel, sym) for rel, sym in _find_definitions(files, target) if rel not in test_set]
    if not file_matches and not defs:
        return {
            "kind": "tests_for",
            "target": target,
            "found": False,
            "total_test_files_in_graph": len(test_files),
            "tests": [],
            "stale": bool(data.get("_stale")),
        }

    target_files = set(file_matches) | {rel for rel, _ in defs}
    target_sids = {_symbol_id(rel, sym) for rel, sym in defs}
    target_names = {sym["name"] for _, sym in defs}
    if file_matches and not defs:
        for frel in file_matches:
            for sym in files.get(frel, {}).get("symbols") or []:
                target_sids.add(_symbol_id(frel, sym))
                target_names.add(sym["name"])

    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    edges = data.get("edges") or []

    hits: dict[str, dict[str, Any]] = {}

    def record(tfile: str, conf: str, rank: int, via: str) -> None:
        cur = hits.get(tfile)
        if cur is None or rank < cur["_rank"]:
            hits[tfile] = {"file": tfile, "confidence": conf, "reasons": [via], "_rank": rank}
        elif via not in cur["reasons"] and len(cur["reasons"]) < 4:
            cur["reasons"].append(via)

    for sid in target_sids:
        for c in callers_by_id.get(sid, []):
            if c["file"] in test_set:
                record(c["file"], "exact", 0, f"calls {sid} @ L{c['line']}")

    for src, dst, _w in edges:
        if src in test_set and dst in target_files:
            record(src, "import", 1, f"imports {dst}")

    for name in target_names:
        for c in callers_map.get(name, []):
            if c["file"] in test_set:
                record(c["file"], "name-only", 2, f"calls {name} @ L{c['line']}")

    if not hits:
        stems = {Path(tf).stem for tf in target_files if Path(tf).stem != "__init__"}
        for tf in test_files:
            for st in stems:
                if _naming_matches_test(tf, st):
                    record(tf, "naming", 3, f"matches filename '{st}'")

    ordered = sorted(hits.values(), key=lambda x: (x["_rank"], x["file"]))
    for item in ordered:
        item.pop("_rank", None)
    shown = ordered[:lim]
    return {
        "kind": "tests_for",
        "target": target,
        "found": True,
        "total_test_files_in_graph": len(test_files),
        "total": len(ordered),
        "shown": len(shown),
        "truncated": len(ordered) > len(shown),
        "tests": shown,
        "stale": bool(data.get("_stale")),
    }


def format_tests_for_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    if not res.get("found"):
        return f"No source file or symbol matching '{res['target']}' found.{stale}"
    tests = res.get("tests") or []
    lines = [f"Tests for '{res['target']}': {res['total']} test file(s) ({res['total_test_files_in_graph']} test files indexed)"]
    if not tests:
        if res["total_test_files_in_graph"] == 0:
            lines.append("  (none — no test files indexed; check exclude_dirs in mindmap.config.json)")
        else:
            lines.append("  (none)")
    for t in tests:
        reasons = "; ".join(t.get("reasons") or [])
        lines.append(f"  {t['file']} [{t['confidence']}] — {reasons}")
    if res.get("truncated"):
        lines.append(f"... [truncated: showing {res['shown']} of {res['total']} test files]")
    return "\n".join(lines) + stale


def query_subclasses(data: dict[str, Any], target: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    lim = max(1, limit)
    classes: list[tuple[str, dict[str, Any]]] = [
        (rel, sym)
        for rel, info in files.items()
        for sym in info.get("symbols") or []
        if sym.get("kind") == "class"
    ]
    classes_by_name: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for rel, sym in classes:
        classes_by_name[sym["name"]].append((rel, sym))

    matched_roots = [
        (rel, sym) for rel, sym in _find_definitions(files, target) if sym.get("kind") == "class"
    ]
    root_names = {sym["name"] for _, sym in matched_roots} or {target}
    root_files = {rel for rel, _ in matched_roots}
    edge_set = {(a, b) for a, b, _ in (data.get("edges") or [])}

    queue: deque[tuple[int, str, str | None]] = deque()
    visited_names: set[str] = set()
    for rname in sorted(root_names):
        visited_names.add(rname)
        queue.append((1, rname, None))

    found_subs: list[dict[str, Any]] = []
    seen_sids: set[str] = set()
    while queue and len(found_subs) < lim:
        lvl, parent_name, via = queue.popleft()
        for rel, sym in classes:
            bases = [str(b) for b in (sym.get("bases") or [])]
            if parent_name not in bases and not any(b.endswith("." + parent_name) for b in bases):
                continue
            sid = _symbol_id(rel, sym)
            if sid in seen_sids:
                continue
            seen_sids.add(sid)
            is_exact = (
                len(classes_by_name.get(parent_name, [])) == 1
                or rel in root_files
                or any((rel, rf) in edge_set for rf in root_files)
            )
            found_subs.append({
                "id": sid,
                "name": sym["name"],
                "file": rel,
                "line": sym["line"],
                "end_line": sym.get("end_line", sym["line"]),
                "depth": lvl,
                "kind": "direct" if lvl == 1 else "indirect",
                "via": via or parent_name,
                "confidence": "exact" if is_exact else "name-only",
            })
            if sym["name"] not in visited_names:
                visited_names.add(sym["name"])
                queue.append((lvl + 1, sym["name"], sym["name"]))

    if not matched_roots and not found_subs:
        return {"kind": "subclasses", "target": target, "found": False, "subclasses": [], "stale": bool(data.get("_stale"))}

    return {
        "kind": "subclasses",
        "target": target,
        "found": True,
        "total": len(found_subs),
        "shown": len(found_subs),
        "truncated": len(found_subs) >= lim and bool(queue),
        "subclasses": found_subs,
        "stale": bool(data.get("_stale")),
    }


def format_subclasses_result(res: dict[str, Any]) -> str:
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    if not res.get("found"):
        return f"No class or subclasses matching '{res['target']}' found.{stale}"
    subs = res.get("subclasses") or []
    lines = [f"Subclasses of '{res['target']}' ({len(subs)}):"]
    if not subs:
        lines.append("  (none)")
    for s in subs:
        via = f" via {s['via']}" if s["depth"] > 1 else ""
        lines.append(f"  [{s['kind']}] {s['name']} @ {s['file']}:{s['line']}{via} [{s['confidence']}]")
    if res.get("truncated"):
        lines.append(f"... [truncated at limit={len(subs)}]")
    return "\n".join(lines) + stale


# --------------------------------------------------------------------------- dispatcher


def run_query(
    data: dict[str, Any],
    kind: str,
    target: str | None = None,
    *,
    limit: int = 40,
    depth: int | None = None,
) -> dict[str, Any]:
    if kind not in QUERY_KINDS:
        raise ValueError(f"unknown query kind '{kind}'; expected one of {', '.join(QUERY_KINDS)}")
    if kind == "overview":
        return query_overview(data, target=target, limit=limit)
    if not target or not str(target).strip():
        raise ValueError(f"'target' is required for kind='{kind}'")
    t = str(target)
    if kind == "callers":
        return query_callers(data, t, limit=limit)
    if kind == "deps":
        return query_deps(data, t)
    if kind == "file":
        return query_file(data, t)
    if kind == "search":
        return query_search(data, t, limit=limit)
    if kind == "callees":
        return query_callees(data, t, depth=_clamp_depth(depth, 1), limit=limit)
    if kind == "trace":
        return query_trace(data, t, depth=_clamp_depth(depth, 3), limit=limit)
    if kind == "tests_for":
        return query_tests_for(data, t, limit=limit)
    return query_subclasses(data, t, limit=limit)


def format_query_result(result: dict[str, Any]) -> str:
    kind = result.get("kind")
    if kind == "callers":
        return format_callers_result(result)
    if kind == "deps":
        return format_deps_result(result)
    if kind == "file":
        return format_file_result(result)
    if kind == "search":
        return format_search_result(result)
    if kind == "overview":
        return format_overview_result(result)
    if kind == "callees":
        return format_callees_result(result)
    if kind == "trace":
        return format_trace_result(result)
    if kind == "tests_for":
        return format_tests_for_result(result)
    if kind == "subclasses":
        return format_subclasses_result(result)
    raise ValueError(f"unknown query result kind: {kind}")


# --------------------------------------------------------------------------- review context


def _read_source_slice(
    root: Path, rel: str, start_line: int, end_line: int, context_lines: int, max_lines: int = 200
) -> tuple[list[str], int, int, bool]:
    """Safely read a bounded line slice inside ``root`` without following symlinks."""
    resolved_root = root.resolve()
    target = (resolved_root / rel).resolve()
    if not target.is_relative_to(resolved_root):
        return [], start_line, end_line, False
    raw_path = resolved_root / rel
    if raw_path.is_symlink() or target.is_symlink() or not target.is_file():
        return [], start_line, end_line, False
    try:
        all_lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return [], start_line, end_line, False
    lo = max(1, start_line - context_lines)
    hi = min(len(all_lines), max(start_line, end_line) + context_lines)
    truncated = False
    cap = max(40, min(500, int(max_lines)))
    if hi - lo + 1 > cap:
        hi = lo + cap - 1
        truncated = True
    numbered = [f"{idx}: {all_lines[idx - 1]}" for idx in range(lo, hi + 1)]
    return numbered, lo, hi, truncated


def _extract_hub_contract(root: Path, rel: str, start_line: int, end_line: int, fallback_doc: str) -> str:
    """Extract a compact signature + docstring/invariant summary from a hub callee."""
    resolved_root = root.resolve()
    raw_path = resolved_root / rel
    try:
        if raw_path.is_symlink():
            return fallback_doc
        target = raw_path.resolve()
        if target.is_symlink() or not target.is_relative_to(resolved_root) or not target.is_file():
            return fallback_doc
        all_lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return fallback_doc
    lo = max(1, int(start_line))
    hi = min(len(all_lines), max(lo, min(int(end_line), lo + 24)))
    if lo > len(all_lines):
        return fallback_doc
    snippet_lines: list[str] = []
    for raw in all_lines[lo - 1 : hi]:
        s = raw.strip()
        if not s or s in ('"""', "'''"):
            continue
        if s.startswith(('"""', "'''")):
            s = s[3:].strip()
        if s.endswith(('"""', "'''")):
            s = s[:-3].strip()
        if s:
            snippet_lines.append(s)
        if len(snippet_lines) >= 10:
            break
    summary = " | ".join(snippet_lines) if snippet_lines else fallback_doc
    return summary[:517] + "..." if len(summary) > 520 else summary


def query_review_context(
    project_root: Path,
    symbols: list[str],
    *,
    output: Path | str = "mindmap-out",
    context_lines: int = 5,
    limit: int = 15,
    max_source_lines: int = 200,
    lang: str = "en",
) -> dict[str, Any]:
    """Bundle source slice, callers, callees/hub contracts, tests_for, and static CFG findings."""
    root = project_root.resolve()
    out_path = Path(output)
    out_dir = out_path if out_path.is_absolute() else (root / out_path)
    data = load_graph_data(project_root=root, output_dir=out_dir)
    files = data.get("files", {})
    by_id, _ = _build_def_lookup(files)
    callers_by_id = data.get("callers_by_id") or {}
    fan_in_by_id = {sid: len(recs) for sid, recs in callers_by_id.items()}
    file_in_deg: Counter[str] = Counter(dst for _src, dst, *_ in (data.get("edges") or []))
    top_hub_files = {f for f, deg in file_in_deg.most_common(5) if deg >= 3}
    max_src = max(40, min(500, int(max_source_lines)))

    has_findings_json = (out_dir / "static_findings.json").is_file()
    findings_cache: dict[str, list[dict[str, Any]]] = {}

    items: list[dict[str, Any]] = []
    for sym_query in symbols[:10]:
        defs = _find_definitions(files, sym_query)
        if not defs:
            items.append({"query": sym_query, "found": False})
            continue
        rel, sym = defs[0]
        sid = _symbol_id(rel, sym)
        qual = _scope_for_symbol(sym)
        sline = int(sym["line"])
        eline = int(sym.get("end_line", sline))
        snippet, lo, hi, src_trunc = _read_source_slice(root, rel, sline, eline, context_lines, max_lines=max_src)

        callers_res = query_callers(data, sid, limit=limit)
        tests_res = query_tests_for(data, sid, limit=limit)
        callees_raw = query_callees(data, sid, depth=2, limit=max(limit * 2, 30))
        callee_entries: list[dict[str, Any]] = []
        seen_callees: set[str] = set()
        hop2_hubs = 0
        for e in callees_raw.get("edges") or []:
            to_id = str(e.get("to") or "")
            if not to_id or to_id in seen_callees:
                continue
            def_file, def_sym = by_id.get(to_id, ("", {}))
            fan_in = fan_in_by_id.get(to_id, 0)
            is_hub = bool(def_file) and (fan_in >= 5 or def_file in top_hub_files)
            lvl = int(e.get("level") or 1)
            if lvl == 1:
                if sum(1 for c in callee_entries if c["level"] == 1) >= limit:
                    continue
            elif not is_hub or hop2_hubs >= 5:
                continue
            else:
                hop2_hubs += 1
            seen_callees.add(to_id)
            doc = str(def_sym.get("doc") or "")
            callee_entries.append({
                "symbol_id": to_id,
                "name": e.get("to_name") or to_id,
                "file": def_file,
                "line": def_sym.get("line"),
                "call_line": e.get("line"),
                "level": lvl,
                "confidence": e.get("confidence", "name-only"),
                "fan_in": fan_in,
                "is_hub": is_hub,
                "doc": doc,
                "contract": "",
            })
        top_hubs = sorted(
            (c for c in callee_entries if c["is_hub"] and c.get("file") and c.get("line")),
            key=lambda c: (-int(c["fan_in"]), int(c["level"]), int(c["call_line"] or 0)),
        )[:5]
        for hc in top_hubs:
            _, hsym = by_id.get(hc["symbol_id"], ("", {}))
            hc["contract"] = _extract_hub_contract(
                root,
                hc["file"],
                int(hc["line"]),
                int(hsym.get("end_line", hc["line"])),
                hc["doc"],
            )

        sym_findings: list[dict[str, Any]] = []
        findings_source = "none"
        if has_findings_json:
            findings_source = "static_findings.json"
            if rel not in findings_cache:
                fres = query_findings(root, out_dir, scope=rel, limit=200, lang=lang)
                findings_cache[rel] = fres.get("findings") or []
            for f in findings_cache[rel]:
                if (
                    f.get("symbol_id") == sid
                    or f.get("function") == qual
                    or (sline <= int(f.get("line") or 0) <= eline)
                ):
                    sym_findings.append(f)
        elif rel.endswith(".py"):
            src_path = (root / rel).resolve()
            if src_path.is_relative_to(root) and not (root / rel).is_symlink() and src_path.is_file():
                findings_source = "flow"
                flow_res = analyze_python_file(src_path, func_name=qual, lang=lang)
                for fn in flow_res.get("functions") or []:
                    for fl in fn.get("findings") or []:
                        sym_findings.append({
                            "code": fl.get("code"),
                            "severity": fl.get("severity"),
                            "line": fl.get("line"),
                            "function": fn.get("name"),
                            "complexity": fn.get("complexity"),
                        })

        items.append({
            "query": sym_query,
            "found": True,
            "symbol_id": sid,
            "name": qual,
            "kind": sym["kind"],
            "file": rel,
            "line": sline,
            "end_line": eline,
            "slice_start": lo,
            "slice_end": hi,
            "source_truncated": src_trunc,
            "source": snippet,
            "callers": callers_res,
            "callees": callee_entries,
            "tests_for": tests_res,
            "findings_source": findings_source,
            "findings": sym_findings,
        })

    return {
        "lang": lang if lang in ("en", "tr") else "en",
        "stale": bool(data.get("_stale")),
        "items": items,
    }


def format_review_context(result: dict[str, Any]) -> str:
    lang = result.get("lang", "en")
    is_tr = lang == "tr"
    lines: list[str] = []
    for item in result.get("items") or []:
        if not item.get("found"):
            lines.append(
                f"=== {item['query']} — "
                + ("bulunamadı ===" if is_tr else "not found ===")
            )
            continue
        lines.append(f"=== {item['symbol_id']} ({item['kind']} @ {item['file']}:{item['line']}-{item['end_line']}) ===")
        if item["source"]:
            lines.append(
                f"Kaynak (L{item['slice_start']}-L{item['slice_end']}):"
                if is_tr else f"Source (L{item['slice_start']}-L{item['slice_end']}):"
            )
            lines.extend("  " + ln for ln in item["source"])
            if item.get("source_truncated"):
                shown_n = int(item["slice_end"]) - int(item["slice_start"]) + 1
                lines.append(
                    f"  ... [source slice capped at {shown_n} lines: "
                    f"showing L{item['slice_start']}-L{item['slice_end']} of L{item['line']}-L{item['end_line']}]"
                )
        callers_groups = (item["callers"].get("groups") or [])
        caller_entries = callers_groups[0]["callers"] if callers_groups else []
        total_callers = callers_groups[0]["total"] if callers_groups else 0
        lines.append(f"Çağıranlar ({total_callers}):" if is_tr else f"Callers ({total_callers}):")
        if not caller_entries:
            lines.append("  (yok)" if is_tr else "  (none)")
        for c in caller_entries:
            conf = f" [{c['confidence']}]" if c.get("confidence") else ""
            lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){conf}")
        callees = item.get("callees") or []
        lines.append(
            f"Alt Çağrılar ve Sözleşmeler ({len(callees)}):"
            if is_tr else f"Callees & Contracts ({len(callees)}):"
        )
        if not callees:
            lines.append("  (yok)" if is_tr else "  (none)")
        for c in callees:
            hub_tag = "[HUB] " if c.get("is_hub") else ""
            loc = f"{c['file']}:{c['line']}" if c.get("file") and c.get("line") else "unresolved"
            detail = c.get("contract") or c.get("doc") or ""
            suffix = f" — {detail}" if detail else ""
            lines.append(
                f"  {hub_tag}{c['symbol_id']} @ {loc} (L{c['call_line']}, hop={c['level']}, fan_in={c['fan_in']}){suffix}"
            )
        tests = item["tests_for"].get("tests") or []
        lines.append(f"Testler ({len(tests)}):" if is_tr else f"Tests ({len(tests)}):")
        if not tests:
            lines.append("  (yok)" if is_tr else "  (none)")
        for t in tests:
            lines.append(f"  {t['file']} [{t['confidence']}]")
        findings = item.get("findings") or []
        lines.append(
            f"Statik Bulgular ({len(findings)}, kaynak={item['findings_source']}):"
            if is_tr else f"Static Findings ({len(findings)}, source={item['findings_source']}):"
        )
        if not findings:
            lines.append("  (yok)" if is_tr else "  (none)")
        for f in findings:
            lines.append(
                f"  [{f.get('severity', 'warn')}] {f.get('code')} @ L{f.get('line')} (CC={f.get('complexity', '?')})"
            )
    if result.get("stale"):
        lines.append("note: graph file is stale relative to source files on disk; re-run `mindmap build --cache`.")
    return "\n".join(lines)


# --------------------------------------------------------------------------- diff & dead-code candidates

_DIFF_FILE_RE = re.compile(r"^\+\+\+ (?:b/)?(.+)$")
_DIFF_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def _parse_unified_diff(diff_text: str) -> dict[str, list[tuple[int, int]]]:
    """Parse ``git diff --unified=0`` output into ``{rel_path: [(start_line, end_line), ...]}``."""
    changes: dict[str, list[tuple[int, int]]] = defaultdict(list)
    cur_file: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                cur_file = None
            else:
                if raw.startswith("b/"):
                    raw = raw[2:]
                cur_file = raw.replace("\\", "/")
        elif line.startswith("@@ ") and cur_file is not None:
            m = _DIFF_HUNK_RE.match(line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                if count == 0:
                    ln = max(1, start)
                    changes[cur_file].append((ln, ln))
                else:
                    lo = max(1, start)
                    changes[cur_file].append((lo, lo + count - 1))
    return dict(changes)


def query_diff(
    data: dict[str, Any],
    project_root: Path,
    base: str = "HEAD",
    *,
    limit: int = 40,
) -> dict[str, Any]:
    """Map read-only ``git diff`` changed line ranges to impacted symbols, callers, modules, and tests."""
    base_str = str(base or "").strip()
    if not base_str:
        raise ValueError("'base' must not be empty")
    if base_str.startswith("-"):
        raise ValueError(f"invalid git base ref '{base_str}': must not start with '-'")
    root = project_root.resolve()
    cmd = ["git", "diff", "--unified=0", "--no-color", base_str]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("git executable not found; install git to use mindmap diff") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"git diff timed out after 15s for base '{base_str}'") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"git diff failed (exit {proc.returncode}): {err or 'not a git repository or invalid base'}")

    hunks = _parse_unified_diff(proc.stdout or "")
    files = data.get("files") or {}
    lim = max(1, min(200, int(limit)))

    changed_files: list[str] = []
    changed_symbols: list[dict[str, Any]] = []
    affected_modules: set[str] = set()
    related_tests_map: dict[str, dict[str, Any]] = {}

    for rel in sorted(hunks):
        ranges = hunks[rel]
        if rel not in files:
            continue
        changed_files.append(rel)
        affected_modules.add(_module_bucket(rel))
        info = files[rel]
        for sym in info.get("symbols") or []:
            sline = int(sym["line"])
            eline = int(sym.get("end_line", sline))
            overlap_count = 0
            for lo, hi in ranges:
                if lo <= eline and hi >= sline:
                    overlap_count += min(hi, eline) - max(lo, sline) + 1
            if overlap_count <= 0:
                continue
            sid = _symbol_id(rel, sym)
            qual = _scope_for_symbol(sym)
            callers_res = query_callers(data, sid, limit=25)
            caller_entries = (callers_res.get("groups") or [{}])[0].get("callers") or [] if callers_res.get("groups") else []
            exact_cnt = sum(1 for c in caller_entries if c.get("confidence") == "exact")
            total_cnt = (callers_res.get("groups") or [{}])[0].get("total", len(caller_entries)) if callers_res.get("groups") else 0
            tests_res = query_tests_for(data, sid, limit=15)
            for t in tests_res.get("tests") or []:
                tfile = t["file"]
                if tfile not in related_tests_map:
                    related_tests_map[tfile] = t
            changed_symbols.append({
                "symbol_id": sid,
                "name": qual,
                "kind": sym["kind"],
                "file": rel,
                "line": sline,
                "end_line": eline,
                "changed_lines": overlap_count,
                "exact_callers": exact_cnt,
                "total_callers": total_cnt,
                "callers": caller_entries[:10],
            })

    changed_symbols.sort(
        key=lambda s: (-s["exact_callers"], -s["total_callers"], -s["changed_lines"], s["file"], s["line"])
    )
    shown_syms = changed_symbols[:lim]
    related_tests = sorted(related_tests_map.values(), key=lambda t: (t.get("confidence") != "exact", t["file"]))[:lim]

    return {
        "kind": "diff",
        "base": base_str,
        "changed_files": changed_files,
        "total_changed_symbols": len(changed_symbols),
        "changed_symbols": shown_syms,
        "affected_modules": sorted(affected_modules),
        "related_tests": related_tests,
        "truncated": len(changed_symbols) > len(shown_syms),
        "stale": bool(data.get("_stale")),
    }


def format_diff_result(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    stale = "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`." if res.get("stale") else ""
    syms = res.get("changed_symbols") or []
    files = res.get("changed_files") or []
    mods = res.get("affected_modules") or []
    tests = res.get("related_tests") or []
    lines = [
        f"Diff Impact (base={res['base']}): {len(files)} file(s), {res.get('total_changed_symbols', len(syms))} symbol(s)"
        if not is_tr else
        f"Değişiklik Etkisi (taban={res['base']}): {len(files)} dosya, {res.get('total_changed_symbols', len(syms))} sembol"
    ]
    if mods:
        lines.append(("Etkilenen modüller: " if is_tr else "Affected modules: ") + ", ".join(mods))
    if not syms:
        lines.append("Değişen sembol bulunamadı." if is_tr else "No changed symbols matched in code graph.")
    else:
        lines.append("Değişen semboller (risk sırası):" if is_tr else "Changed symbols (risk-ranked):")
        for s in syms:
            lines.append(
                f"  {s['symbol_id']} ({s['kind']} @ {s['file']}:{s['line']}-{s['end_line']}) "
                f"| +{s['changed_lines']}L | callers={s['total_callers']} (exact={s['exact_callers']})"
            )
            for c in s.get("callers") or []:
                conf = f" [{c['confidence']}]" if c.get("confidence") else ""
                lines.append(f"    <- {c['file']}:{c['line']} ({c.get('caller', '<module>')}){conf}")
    if tests:
        lines.append(f"İlgili testler ({len(tests)}):" if is_tr else f"Related tests ({len(tests)}):")
        for t in tests:
            lines.append(f"  {t['file']} [{t.get('confidence', 'name-only')}]")
    if res.get("truncated"):
        lines.append(f"... [truncated at {len(syms)} symbols]")
    return "\n".join(lines) + stale


def query_dead_code_candidates(data: dict[str, Any], *, limit: int = 100) -> dict[str, Any]:
    """Experimental opt-in list of symbols with zero observed callers (subject to dynamic dispatch caveats)."""
    files = data.get("files") or {}
    callers = data.get("callers") or {}
    callers_by_id = data.get("callers_by_id") or {}
    lim = max(1, min(200, int(limit)))

    candidates: list[dict[str, Any]] = []
    for rel, info in sorted(files.items()):
        if info.get("role") == "test":
            continue
        route_handlers = {str(r.get("handler") or "") for r in info.get("routes") or []}
        for sym in info.get("symbols") or []:
            name = sym["name"]
            if name.startswith("__") and name.endswith("__"):
                continue
            qual = _scope_for_symbol(sym)
            if qual in route_handlers or name in route_handlers:
                continue
            sid = _symbol_id(rel, sym)
            if callers_by_id.get(sid) or callers.get(name):
                continue
            candidates.append({
                "symbol_id": sid,
                "name": qual,
                "kind": sym["kind"],
                "file": rel,
                "line": int(sym["line"]),
            })

    shown = candidates[:lim]
    return {
        "kind": "dead_code_candidates",
        "experimental": True,
        "caveat": (
            "Heuristic only: symbols invoked via dynamic dispatch, pytest fixtures, decorators, "
            "CLI entry points, or external plugins may appear unreferenced."
        ),
        "total": len(candidates),
        "shown": len(shown),
        "truncated": len(candidates) > len(shown),
        "candidates": shown,
    }


def format_dead_code_candidates(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    lines = [
        f"Deneysel Kullanılmayan Sembol Adayları ({res['total']}):"
        if is_tr else f"Experimental Unreferenced Symbol Candidates ({res['total']}):",
        f"Uyarı: {res['caveat']}" if is_tr else f"Warning: {res['caveat']}",
    ]
    for c in res.get("candidates") or []:
        lines.append(f"  {c['symbol_id']} ({c['kind']} @ {c['file']}:{c['line']})")
    if res.get("truncated"):
        lines.append(f"... [truncated at {res['shown']} of {res['total']}]")
    return "\n".join(lines)
