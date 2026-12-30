"""Shared constants, graph loading / freshness, and small lookup helpers."""

from __future__ import annotations

import difflib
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
    "dead_code",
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
_GRAPH_MEM_CACHE_MAX = 8


def _load_json_cached(path: Path) -> dict[str, Any]:
    resolved = path.resolve()
    st = resolved.stat()
    cached = _GRAPH_MEM_CACHE.get(resolved)
    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        if resolved not in _GRAPH_MEM_CACHE and len(_GRAPH_MEM_CACHE) >= _GRAPH_MEM_CACHE_MAX:
            _GRAPH_MEM_CACHE.pop(next(iter(_GRAPH_MEM_CACHE)))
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


def _graph_to_query_payload(root: Path, graph: CodeGraph) -> dict[str, Any]:
    return {
        "_project_root": str(root),
        "root": graph.root.name,
        "graph_digest": graph.graph_digest,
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


def _refresh_cached_graph_and_docs(root: Path, cfg: Config, cache_path: Path) -> dict[str, Any]:
    """Incrementally re-scan using ``scan_cache.json`` and refresh ``code_graph.json`` (+ ``docs/`` if present)."""
    graph = CodeGraph(cfg).scan(cache_path=cache_path)
    try:
        graph.save(cache_path, scan_cache=True)
        docs_dir = cache_path.parent / "docs"
        hub_readme = docs_dir / "README.md"
        if hub_readme.is_file():
            from dataclasses import replace

            from ..docs import write_docs
            from ..modules import build_modules

            docs_cfg = cfg
            if docs_cfg.lang == "en" and "Mimari Dokümantasyon Merkezi" in hub_readme.read_text(encoding="utf-8"):
                docs_cfg = replace(docs_cfg, lang="tr")
            modules = build_modules(graph, docs_cfg)
            write_docs(graph, modules, docs_cfg, docs_dir, refresh_readmes=False)
    except OSError:
        pass
    return _graph_to_query_payload(root, graph)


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
                    if graph_path.with_name("scan_cache.json").is_file():
                        return _refresh_cached_graph_and_docs(root, cfg, graph_path)
                    return {**payload, "_stale": True, "_project_root": str(root)}
            return {**payload, "_project_root": str(root)}
        return payload

    if project_root is not None and not Path(project_root).is_dir():
        raise FileNotFoundError(f"Project directory not found: {project_root}")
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
        if isinstance(payload, dict):
            if _is_cache_fresh(root, cfg, payload):
                return {**payload, "_project_root": str(root)}
            if default_cache.with_name("scan_cache.json").is_file():
                return _refresh_cached_graph_and_docs(root, cfg, default_cache)

    graph = CodeGraph(cfg).scan(cache_path=default_cache if default_cache.is_file() else None)
    return _graph_to_query_payload(root, graph)


def _find_definitions_with_match(files: dict[str, Any], symbol: str) -> tuple[list[tuple[str, dict[str, Any]]], str]:
    exact_id = [(rel, sym) for rel, info in files.items() for sym in info.get("symbols", []) if sym.get("id") == symbol]
    if exact_id:
        return exact_id, "id"
    if "." in symbol:
        exact_qual = [
            (rel, sym) for rel, info in files.items() for sym in info.get("symbols", [])
            if sym.get("parent") and f"{sym['parent']}.{sym['name']}" == symbol
        ]
        if exact_qual:
            return exact_qual, "qualified"
    exact = [(rel, sym) for rel, info in files.items() for sym in info.get("symbols", []) if sym["name"] == symbol]
    if exact:
        return exact, "exact"
    return [], "none"


def _find_definitions(files: dict[str, Any], symbol: str) -> list[tuple[str, dict[str, Any]]]:
    return _find_definitions_with_match(files, symbol)[0]


def _did_you_mean(
    files: dict[str, Any],
    query: str,
    *,
    limit: int = 5,
    cutoff: float = 0.75,
) -> list[str]:
    q = str(query or "").strip()
    if not q:
        return []
    q_low = q.lower()
    q_len = len(q_low)
    q_chars = set(q_low)
    min_overlap = max(1, q_len // 2)

    all_names: set[str] = set()
    for info in files.values():
        for sym in info.get("symbols", []):
            name = sym.get("name")
            if name:
                all_names.add(name)
                if sym.get("parent"):
                    all_names.add(f"{sym['parent']}.{name}")

    # Cheap pre-filter so difflib stays fast even on 100k+ symbols
    fuzzy_pool: list[str] = []
    substr_hits: list[str] = []
    for cand in all_names:
        c_low = cand.lower()
        if q_low in c_low:
            substr_hits.append(cand)
        if abs(len(c_low) - q_len) <= 4 and (
            c_low[0] == q_low[0] or len(q_chars & set(c_low)) >= min_overlap
        ):
            fuzzy_pool.append(cand)

    # Map lower -> original to match case-insensitively with difflib
    low_to_orig: dict[str, str] = {}
    for cand in sorted(fuzzy_pool):
        low_to_orig.setdefault(cand.lower(), cand)
    close_low = difflib.get_close_matches(q_low, list(low_to_orig.keys()), n=limit, cutoff=cutoff)
    out: list[str] = []
    seen: set[str] = set()
    for c_low in close_low:
        orig = low_to_orig[c_low]
        if orig not in seen:
            seen.add(orig)
            out.append(orig)
    substr_hits.sort(key=lambda s: (len(s), s))
    for cand in substr_hits:
        if len(out) >= limit:
            break
        if cand not in seen:
            seen.add(cand)
            out.append(cand)
    return out[:limit]


def _format_did_you_mean(candidates: list[str], target: str, *, lang: str = "en") -> str:
    if lang == "tr":
        hint = f"(Deneyin: mindmap query search sym:{target})"
        if candidates:
            return f" Bunu mu demek istediniz: {', '.join(candidates)}? {hint}"
        return f" {hint}"
    hint = f"(Try: mindmap query search sym:{target})"
    if candidates:
        return f" Did you mean: {', '.join(candidates)}? {hint}"
    return f" {hint}"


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


def _symbol_fan_in(data: dict[str, Any], sid: str, bare_name: str) -> int:
    callers_by_id = data.get("callers_by_id") or {}
    trunc = data.get("truncated") or {}
    trunc_by_id = trunc.get("callers_by_id") or {}
    if callers_by_id or "callers_by_id" in data:
        return max(len(callers_by_id.get(sid, [])), int(trunc_by_id.get(sid, 0)))
    callers_map = data.get("callers") or {}
    trunc_callers = trunc.get("callers") or {}
    return max(len(callers_map.get(bare_name, [])), int(trunc_callers.get(bare_name, 0)))


def _clamp_depth(depth: int | None, default: int) -> int:
    val = default if depth is None else int(depth)
    if val < 1 or val > 5:
        raise ValueError(f"'depth' must be between 1 and 5, got {val}")
    return val
