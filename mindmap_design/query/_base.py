"""Shared constants, graph loading / freshness, and small lookup helpers."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from ..config import Config, load_config
from ..scanner import CACHE_VERSION, CodeGraph, iter_source_file_stats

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
        "ambiguous_callers": graph.ambiguous_callers,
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


def _stale_note(obj: dict[str, Any], *, lang: str = "en", leading_newline: bool = True) -> str:
    if not (obj.get("stale") or obj.get("_stale")):
        return ""
    msg = (
        "not: grafik dosyası diskteki kaynak dosyalara göre eski; `mindmap build --cache` komutunu yeniden çalıştırın."
        if lang == "tr"
        else "note: graph file is stale relative to source files on disk; re-run `mindmap build --cache`."
    )
    return f"\n{msg}" if leading_newline else msg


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
