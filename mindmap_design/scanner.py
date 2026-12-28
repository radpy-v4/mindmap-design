"""Source scanner: builds a file/symbol/dependency graph for (almost) any code base.

* Python is parsed with :mod:`ast` (accurate).
* JavaScript / TypeScript use regular expressions (good).
* Go, Java, Kotlin, C#, Rust, PHP and Ruby use lightweight regexes (best effort).

Nothing is ever executed or imported - files are only read as text.
"""

from __future__ import annotations

import ast
import builtins
import concurrent.futures
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import warnings
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .config import LANGUAGES, NOISE_EXCLUDE_DIRS, Config

MAX_CALLS_PER_FILE = 4000
_NOISE_DIRS = frozenset(NOISE_EXCLUDE_DIRS)
MAX_CALLERS_PER_SYMBOL = 40
CACHE_VERSION = 12

# Names that shadow Python builtins: an unresolved bare ``len(...)`` / ``open(...)`` is the builtin.
_BUILTIN_NAMES = frozenset(n for n in dir(builtins) if not n.startswith("_"))
# Method names shared with built-in container / str / file types. When the receiver type is
# unknown, ``x.get(...)`` is far more likely ``dict.get`` than a project method named ``get``,
# so such calls are counted as *ambiguous* instead of being attributed as name-only callers.
_AMBIGUOUS_METHOD_NAMES = frozenset(
    n
    for t in (dict, list, str, set, frozenset, bytes, bytearray, tuple, int, float)
    for n in dir(t)
    if not n.startswith("_")
) | frozenset({"read", "readline", "readlines", "write", "writelines", "close", "flush", "seek", "tell"})

_TEST_DIR_NAMES = {"tests", "test", "__tests__", "spec", "specs", "e2e"}
_TEST_FILE_PATTERNS = (
    "test_*.py", "*_test.py", "tests.py", "conftest.py",
    "*.test.js", "*.test.jsx", "*.test.ts", "*.test.tsx",
    "*.spec.js", "*.spec.jsx", "*.spec.ts", "*.spec.tsx",
    "*_test.go", "*Test.java",
)

# --------------------------------------------------------------------------- helpers

_COMMENT_PREFIX = re.compile(r"^(/\*+|\*+/|\*|///?|//!|#+)\s?")


def first_doc_line(text: str | None) -> str:
    """First meaningful line of a docstring / comment, trimmed to a sane length."""
    for line in (text or "").splitlines():
        line = line.strip()
        if line and not set(line) <= set("-=*#/_~"):
            return line[:157] + "..." if len(line) > 160 else line
    return ""


def leading_comment(lines: list[str], index: int) -> str:
    """Comment block directly above ``lines[index]`` (for non-Python languages)."""
    collected: list[str] = []
    i = index - 1
    while i >= 0:
        stripped = lines[i].strip()
        if not stripped.startswith(("//", "/*", "*", "#", "///")):
            break
        collected.append(_COMMENT_PREFIX.sub("", stripped))
        i -= 1
    return first_doc_line("\n".join(reversed(collected)))


def is_test_file(rel: str, extra_patterns: list[str] | None = None) -> bool:
    """True if ``rel`` is a test file by directory convention, filename pattern, or ``extra_patterns``."""
    parts = Path(rel).parts
    if any(p.lower() in _TEST_DIR_NAMES for p in parts[:-1]):
        return True
    name = parts[-1] if parts else rel
    if any(fnmatch.fnmatchcase(name, pat) for pat in _TEST_FILE_PATTERNS):
        return True
    return bool(extra_patterns and glob_match(rel, extra_patterns))


def _load_gitignore(root: Path) -> list[tuple[bool, bool, bool, str]]:
    """Parse ``.gitignore`` rules into ``(negated, dir_only, anchored, pattern)`` tuples."""
    gi = root / ".gitignore"
    try:
        if gi.is_symlink() or not gi.is_file():
            return []
        lines = gi.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    rules: list[tuple[bool, bool, bool, str]] = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        negated = line.startswith("!")
        if negated:
            line = line[1:].strip()
        dir_only = line.endswith("/")
        if dir_only:
            line = line.rstrip("/")
        anchored = "/" in line
        line = line.lstrip("/")
        if line:
            rules.append((negated, dir_only, anchored, line))
    return rules


def _is_gitignored(rel: str, is_dir: bool, rules: list[tuple[bool, bool, bool, str]]) -> bool:
    if not rules:
        return False
    name = rel.rsplit("/", 1)[-1]
    ignored = False
    for negated, dir_only, anchored, pat in rules:
        if dir_only and not is_dir:
            continue
        matched = (
            fnmatch.fnmatchcase(rel, pat) or fnmatch.fnmatchcase(rel, pat + "/*")
            if anchored else fnmatch.fnmatchcase(name, pat)
        )
        if matched:
            ignored = not negated
    return ignored


# --------------------------------------------------------------------------- file discovery


def iter_source_file_stats(
    cfg: Config, skipped_noise: set[str] | None = None,
) -> Iterator[tuple[Path, str, os.stat_result]]:
    """Single-pass ``os.scandir`` discovery yielding ``(path, rel_posix, stat_result)``.

    When ``skipped_noise`` is given, relative paths of directories skipped because of the default
    sample/fixture excludes (``NOISE_EXCLUDE_DIRS``) are added to it.
    """
    root = cfg.root
    starts = [root / inc for inc in cfg.include] if cfg.include else [root]
    seen: set[Path] = set()
    max_bytes = cfg.max_file_kb * 1024
    gi_rules = _load_gitignore(root) if cfg.respect_gitignore else []

    for start in starts:
        try:
            if start.is_symlink() or not start.exists():
                continue
        except OSError:
            continue
        if start.is_file():
            try:
                st = start.stat()
                rel = start.relative_to(root).as_posix()
            except (OSError, ValueError):
                continue
            if (start not in seen and start.suffix.lower() in cfg.extensions
                    and not start.name.endswith((".d.ts", ".min.js"))
                    and st.st_size <= max_bytes
                    and not _is_gitignored(rel, False, gi_rules)):
                seen.add(start)
                yield start, rel, st
            continue

        stack: list[Path] = [start]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    entries = sorted(it, key=lambda e: e.name)
            except OSError:
                continue
            subdirs: list[Path] = []
            for entry in entries:
                name = entry.name
                try:
                    if entry.is_symlink():
                        continue
                    epath = Path(entry.path)
                    if entry.is_dir(follow_symlinks=False):
                        if name in cfg.exclude_dirs or name.startswith("."):
                            if skipped_noise is not None and name in _NOISE_DIRS and name in cfg.exclude_dirs:
                                with contextlib.suppress(ValueError):
                                    skipped_noise.add(epath.relative_to(root).as_posix())
                            continue
                        rel_dir = epath.relative_to(root).as_posix()
                        if gi_rules and _is_gitignored(rel_dir, True, gi_rules):
                            continue
                        subdirs.append(epath)
                    elif entry.is_file(follow_symlinks=False):
                        if epath in seen or epath.suffix.lower() not in cfg.extensions:
                            continue
                        if name.endswith((".d.ts", ".min.js")):
                            continue
                        st = entry.stat(follow_symlinks=False)
                        if st.st_size > max_bytes:
                            continue
                        rel = epath.relative_to(root).as_posix()
                        if gi_rules and _is_gitignored(rel, False, gi_rules):
                            continue
                        seen.add(epath)
                        yield epath, rel, st
                except (OSError, ValueError):
                    continue
            for sd in reversed(subdirs):
                stack.append(sd)


def iter_source_files(cfg: Config) -> Iterator[Path]:
    """Yield source files under the project root, honouring include/exclude settings."""
    for path, _, _ in iter_source_file_stats(cfg):
        yield path


# --------------------------------------------------------------------------- language rules

_JS_IMPORT = re.compile(
    r"""(?:import|export)\s+(?:[^'";]*?\s+from\s+)?['"]([^'"]+)['"]"""
    r"""|require\(\s*['"]([^'"]+)['"]\s*\)|import\(\s*['"]([^'"]+)['"]\s*\)"""
)
_JS_REEXPORT = re.compile(
    r"""^\s*export\s+(?:\*(?:\s+as\s+[A-Za-z_$][\w$]*)?|\{[^}]*\}|type\s+\{[^}]*\})\s+from\s+['"]([^'"]+)['"]""",
    re.M,
)
_JS_CLASS = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([A-Za-z_$][\w$.]*))?")
_JS_FUNC = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)")
_JS_ARROW = re.compile(
    r"^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*"
    r"(?:(?:React\.)?(?:useCallback|memo|forwardRef)\s*(?:<[^>=]*>)?\s*\(\s*)?"
    r"(?:React\.)?(?:async\s*)?(?:function\b\s*\([^)]*\)|(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::\s*[^=]+)?=>)"
)
_JS_HOOK_START = re.compile(
    r"^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*"
    r"(?:React\.)?(?:useCallback|memo|forwardRef)\s*(?:<[^>=]*>)?\s*\(\s*$"
)
_JS_ARROW_MULTI_START = re.compile(
    r"^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*"
    r"(?:(?:React\.)?(?:useCallback|memo|forwardRef)\s*(?:<[^>=]*>)?\s*\(\s*)?"
    r"(?:async\s*)?(\([^)]*)$"
)
_JS_ROUTE = re.compile(r"""\b(?:router|app|server)\.(get|post|put|delete|patch|all)\s*\(\s*["'`]([^"'`]+)["'`]""")
_JS_ROUTE_OPEN = re.compile(r"\b(?:router|app|server)\.(?:get|post|put|delete|patch|all)\s*\(\s*$")
_JS_ROUTER_USE = re.compile(r"""\b(?:app|server|router)\.use\s*\(\s*["']([^"']+)["']""")
_JS_IMPORT_BIND = re.compile(r"""^\s*import\s+([A-Za-z_$][\w$]*)(?:\s*,\s*\{[^}]*\})?\s+from\s+['"]([^'"]+)['"]""", re.M)
_JS_REQUIRE_BIND = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*require\(\s*['"]([^'"]+)['"]\s*\)""")
_JS_MOUNT_ROUTER = re.compile(r"""\b(?:app|server|router)\.use\s*\(\s*['"]([^'"]+)['"]\s*,\s*(?:[^\s,()][^,()\n]*,\s*)*([A-Za-z_$][\w$]*)\s*\)""")
_JS_FETCH = re.compile(r"""\bfetch\s*\(\s*["'](/[^"']*)["'](?:\s*,\s*\{[^}]*?\bmethod\s*:\s*["']([A-Za-z]+)["'])?""")
_JS_AXIOS = re.compile(r"""\baxios\.(get|post|put|delete|patch)\s*\(\s*["'](/[^"']*)["']""")
_JS_STRING = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`""")
_JS_METHOD = re.compile(
    r"^\s*(?:(?:public|private|protected|static|readonly|override|async|get|set)\s+)*"
    r"([A-Za-z_$][\w$]*)\s*(?:<[^>]+>)?\s*\([^)]*\)\s*(?::\s*[^{=]+)?\{"
)
_JS_METHOD_STOP = {
    "if", "for", "while", "switch", "catch", "return", "function", "typeof", "require",
    "import", "super", "new", "await", "constructor", "else", "try", "finally", "do",
    "with", "class", "interface", "type",
}
_CALL = re.compile(r"\b([A-Za-z_$][\w$]{2,})\s*\(")
_CALL_STOP = {"if", "for", "while", "switch", "catch", "return", "function", "typeof", "require", "import", "super", "new", "await",
              "async", "default"}  # `async (x) =>` / `export default (...)` are not calls

# (kind, regex) per language; group 1 is the symbol name.
GENERIC_RULES: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "go": [
        ("class", re.compile(r"^\s*type\s+([A-Za-z_]\w*)\s+(?:struct|interface)\b")),
        ("function", re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\(")),
    ],
    "java": [
        ("class", re.compile(r"^\s*(?:(?:public|protected|private|abstract|final|static|sealed)\s+)*(?:class|interface|enum|record)\s+([A-Za-z_]\w*)")),
        ("function", re.compile(r"^\s*(?:(?:public|protected|private|static|final|abstract|synchronized)\s+)+[\w<>\[\],.? ]+\s+([a-z_]\w*)\s*\(")),
    ],
    "kotlin": [
        ("class", re.compile(r"^\s*(?:(?:public|private|internal|open|abstract|data|sealed|enum)\s+)*(?:class|interface|object)\s+([A-Za-z_]\w*)")),
        ("function", re.compile(r"^\s*(?:(?:public|private|internal|override|suspend|open)\s+)*fun\s+(?:<[^>]+>\s*)?(?:[\w.]+\.)?([A-Za-z_]\w*)\s*\(")),
    ],
    "csharp": [
        ("class", re.compile(r"^\s*(?:(?:public|internal|private|protected|abstract|sealed|static|partial)\s+)*(?:class|interface|struct|enum|record)\s+([A-Za-z_]\w*)")),
        ("function", re.compile(r"^\s*(?:(?:public|private|protected|internal|static|virtual|override|async|abstract)\s+)+[\w<>\[\],.? ]+\s+([A-Z_]\w*)\s*\(")),
    ],
    "rust": [
        ("class", re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait)\s+([A-Za-z_]\w*)")),
        ("function", re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)")),
    ],
    "php": [
        ("class", re.compile(r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait)\s+([A-Za-z_]\w*)")),
        ("function", re.compile(r"^\s*(?:(?:public|private|protected|static)\s+)*function\s+&?([A-Za-z_]\w*)\s*\(")),
    ],
    "ruby": [
        ("class", re.compile(r"^\s*(?:class|module)\s+([A-Z]\w*)")),
        ("function", re.compile(r"^\s*def\s+(?:self\.)?([A-Za-z_]\w*[?!]?)")),
    ],
}
_IDENT = re.compile(r"\b[A-Z][A-Za-z0-9_]{2,}\b")
_SQL_TABLE_DEF = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`\[]?(?:\w+\.)?(\w+)", re.I)
_SQL_TABLE_USE = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+[\"`\[]?(?:\w+\.)?([A-Za-z_]\w*)", re.I)
_HTTP_METHODS = {"get", "post", "put", "delete", "patch", "route", "head", "options"}
_PARALLEL_THRESHOLD = 2000


def _parse_file_worker(
    task: tuple[Path, list[str], set[str], set[str], Path, str, int, int, str | None, bytes | None, str],
) -> tuple[str, dict[str, Any] | None, str, dict[str, Any] | None, dict[str, Any] | None, bool, bool]:
    """Process-pool worker for cold parsing of a single source file."""
    root, test_patterns, known_tables, table_lookup, path, rel, mtime_ns, size, lang, raw, blob = task
    g = CodeGraph(Config(root=root, test_patterns=test_patterns))
    g.known_tables = known_tables
    g._table_lookup = table_lookup
    st = os.stat_result((0, 0, 0, 0, 0, 0, size, 0, 0, 0))
    info = g._parse_file(path, rel, st, lang, raw, blob)
    if info is not None:
        info["mtime_ns"] = mtime_ns
        info["size"] = size
    return (
        rel,
        info,
        g._raw_blobs.get(rel, ""),
        g._raw_py_meta.get(rel),
        g._raw_js_mounts.get(rel),
        rel in g.truncated_files,
        rel in g.unparsed_files,
    )


# --------------------------------------------------------------------------- graph


class CodeGraph:
    """Bidirectional file/symbol/dependency graph of a project."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.root = cfg.root
        self.files: dict[str, dict[str, Any]] = {}
        self.definitions: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.callers: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.callers_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.edges: dict[tuple[str, str], int] = {}
        self.edge_lines: dict[tuple[str, str], int] = {}
        self.known_tables: set[str] = set()
        self.table_schemas: dict[str, str] = {}
        self.truncated_callers: dict[str, int] = {}
        self.truncated_callers_by_id: dict[str, int] = {}
        self.ambiguous_callers: dict[str, int] = {}
        self.truncated_files: set[str] = set()
        self.unparsed_files: list[str] = []
        self.graph_digest: str = ""
        self.stats: dict[str, Any] = {}
        self.cache_hits: int = 0
        self.hash_hits: int = 0
        self.skipped_noise_dirs: set[str] = set()
        self._raw_blobs: dict[str, str] = {}
        self._raw_calls: dict[str, list[list[Any]]] = {}
        self._raw_idents: dict[str, list[str]] = {}
        self._raw_py_meta: dict[str, dict[str, Any]] = {}
        self._raw_js_mounts: dict[str, dict[str, Any]] = {}
        self._exact_edge_targets: dict[str, set[str]] = defaultdict(set)
        self._exact_edge_lines: dict[tuple[str, str], int] = {}
        self._tsconfigs: list[tuple[str, str, list[tuple[str, list[str]]]]] = []

    # ---- scanning

    def scan(self, cache_path: Path | None = None) -> CodeGraph:
        self.known_tables = self._load_schema_tables()
        self._table_lookup = {t.lower() for t in self.known_tables}
        cache = self._load_cache(cache_path)
        uncached: list[tuple[Path, str, os.stat_result, str | None, bytes | None, str]] = []
        for path, rel, st in iter_source_file_stats(self.cfg, self.skipped_noise_dirs):
            lang = LANGUAGES.get(path.suffix.lower())
            info, raw, blob = self._reuse_cached(path, rel, st, lang, cache)
            if info is None:
                uncached.append((path, rel, st, lang, raw, blob))
            else:
                self.files[rel] = info

        if len(uncached) >= _PARALLEL_THRESHOLD:
            self._scan_parallel(uncached)
        else:
            for path, rel, st, lang, raw, blob in uncached:
                info = self._parse_file(path, rel, st, lang, raw, blob)
                if info is not None:
                    self.files[rel] = info

        for rel, info in self.files.items():
            for sym in info["symbols"]:
                self.definitions[sym["name"]].append({**sym, "file": rel})
        self._tsconfigs = self._load_tsconfig_paths()
        self._propagate_js_route_prefixes()
        self._collect_callers()
        self._resolve_edges()
        return self

    def _scan_parallel(
        self, uncached: list[tuple[Path, str, os.stat_result, str | None, bytes | None, str]],
    ) -> None:
        tasks = [
            (
                self.root,
                self.cfg.test_patterns,
                self.known_tables,
                self._table_lookup,
                path,
                rel,
                st.st_mtime_ns,
                st.st_size,
                lang,
                raw,
                blob,
            )
            for path, rel, st, lang, raw, blob in uncached
        ]
        try:
            workers = min(os.cpu_count() or 2, 8)
            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
                for rel, info, blob, py_meta, js_mounts, trunc, unp in pool.map(_parse_file_worker, tasks, chunksize=64):
                    if unp:
                        self.unparsed_files.append(rel)
                    if info is None:
                        continue
                    self.files[rel] = info
                    if blob:
                        self._raw_blobs[rel] = blob
                    if py_meta is not None:
                        self._raw_py_meta[rel] = py_meta
                    if js_mounts is not None:
                        self._raw_js_mounts[rel] = js_mounts
                    if trunc:
                        self.truncated_files.add(rel)
        except (PermissionError, OSError, NotImplementedError):
            for path, rel, st, lang, raw, blob in uncached:
                info = self._parse_file(path, rel, st, lang, raw, blob)
                if info is not None:
                    self.files[rel] = info

    def _load_cache(self, cache_path: Path | None) -> dict[str, Any]:
        """Load ``code_graph.json`` + ``scan_cache.json`` if both match ``CACHE_VERSION`` and the schema tables."""
        empty: dict[str, Any] = {"files": {}, "calls": {}, "idents": {}, "import_lines": {}, "called": {},
                                 "py_meta": {}, "js_mounts": {},
                                 "blobs": {}, "has_js_mounts": False, "truncated": set(), "unparsed": set()}
        if cache_path is None or not cache_path.is_file():
            return empty
        scan_cache = cache_path.with_name("scan_cache.json")
        if not scan_cache.is_file():
            return empty
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            sc_payload = json.loads(scan_cache.read_text(encoding="utf-8"))
            if not (isinstance(payload, dict) and isinstance(sc_payload, dict)
                    and payload.get("version") == CACHE_VERSION
                    and sc_payload.get("version") == CACHE_VERSION
                    and set(payload.get("tables") or []) == self.known_tables
                    and set(sc_payload.get("tables") or []) == self.known_tables):
                return empty
            blobs = sc_payload.get("file_blobs")
            return {
                "files": payload.get("files") or {},
                "calls": sc_payload.get("file_calls") or {},
                "idents": sc_payload.get("file_idents") or {},
                "import_lines": sc_payload.get("file_import_lines") or {},
                "called": sc_payload.get("file_called") or {},
                "py_meta": sc_payload.get("file_py_meta") or {},
                "js_mounts": sc_payload.get("file_js_mounts") or {},
                "blobs": blobs if isinstance(blobs, dict) else {},
                "has_js_mounts": "file_js_mounts" in sc_payload,
                "truncated": set(sc_payload.get("truncated_files") or []),
                "unparsed": set(sc_payload.get("unparsed_files") or []),
            }
        except (OSError, ValueError, TypeError):
            return empty

    def _reuse_cached(
        self, path: Path, rel: str, st: os.stat_result, lang: str | None, cache: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, bytes | None, str]:
        """Return ``(info, raw, blob)``; ``info`` is None when the file must be (re-)parsed.

        Fast path: same ``mtime_ns`` + ``size``. If only the timestamp changed (git checkout, branch
        switch, CI clone), the git-blob hash decides; ``raw`` / ``blob`` are handed on to avoid a re-read.
        """
        prev = cache["files"].get(rel)
        js_cache_ok = cache["has_js_mounts"] or lang not in ("javascript", "typescript")
        if not (isinstance(prev, dict) and prev.get("size") == st.st_size and prev.get("lang") == lang
                and rel in cache["calls"] and js_cache_ok):
            return None, None, ""
        raw: bytes | None = None
        blob = ""
        if prev.get("mtime_ns") != st.st_mtime_ns:
            if rel not in cache["blobs"]:
                return None, None, ""
            try:
                raw = path.read_bytes()
            except OSError:
                return None, None, ""
            blob = _git_blob_sha1(raw)
            if blob != cache["blobs"][rel]:
                return None, raw, blob
            self.hash_hits += 1
        info = {**prev, "mtime_ns": st.st_mtime_ns,
                "calls": list(cache["calls"][rel]), "idents": list(cache["idents"].get(rel) or []),
                "import_lines": dict(cache["import_lines"].get(rel) or {}),
                "called": list(cache["called"].get(rel) or [])}
        self._raw_blobs[rel] = blob or cache["blobs"].get(rel, "")
        if rel in cache["py_meta"]:
            self._raw_py_meta[rel] = cache["py_meta"][rel]
        if rel in cache["js_mounts"]:
            self._raw_js_mounts[rel] = cache["js_mounts"][rel]
        if rel in cache["truncated"]:
            self.truncated_files.add(rel)
        if rel in cache["unparsed"]:
            self.unparsed_files.append(rel)
        self.cache_hits += 1
        return info, None, ""

    def _parse_file(
        self, path: Path, rel: str, st: os.stat_result, lang: str | None, raw: bytes | None, blob: str,
    ) -> dict[str, Any] | None:
        try:
            if raw is None:
                raw = path.read_bytes()
        except OSError:
            self.unparsed_files.append(rel)
            return None
        self._raw_blobs[rel] = blob or _git_blob_sha1(raw)
        # same result as read_text(encoding="utf-8", errors="ignore") incl. universal newlines
        text = raw.decode("utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
        role = "test" if is_test_file(rel, self.cfg.test_patterns) else "code"
        info = {"lang": lang, "role": role, "lines": text.count("\n") + 1, "doc": "", "symbols": [],
                "imports": [], "import_lines": {}, "calls": [], "tables": self._tables_in(text),
                "routes": [], "api_calls": [], "idents": [], "mtime_ns": st.st_mtime_ns, "size": st.st_size}
        if lang == "python":
            self._parse_python(text, rel, info)
        elif lang in ("javascript", "typescript"):
            self._parse_js(text, rel, info)
        elif lang in GENERIC_RULES:
            self._parse_generic(text, lang, info, rel)
        return info

    def _load_schema_tables(self) -> set[str]:
        tables: set[str] = set()
        self.table_schemas = {}
        candidates: list[Path] = [self.root / p for p in self.cfg.schema_files]
        if not candidates:  # auto-detect: any *.sql whose name hints at a schema
            starts = [self.root / inc for inc in self.cfg.include] if self.cfg.include else [self.root]
            for start in starts:
                if start.is_symlink() or not start.exists():
                    continue
                if start.is_file():
                    if start.name.lower().endswith(".sql") and "schema" in start.name.lower():
                        candidates.append(start)
                else:
                    for dirpath, dirnames, filenames in os.walk(start, followlinks=False):
                        dirnames[:] = [
                            d for d in dirnames
                            if d not in self.cfg.exclude_dirs and not d.startswith(".") and not (Path(dirpath) / d).is_symlink()
                        ]
                        candidates += [
                            Path(dirpath) / f for f in filenames
                            if f.lower().endswith(".sql") and "schema" in f.lower() and not (Path(dirpath) / f).is_symlink()
                        ]
                        if len(candidates) > 20:
                            break
                if len(candidates) > 20:
                    break
        for path in candidates[:20]:
            if path.is_symlink():
                continue
            try:
                sql_text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            tables.update(_SQL_TABLE_DEF.findall(sql_text))
            self._extract_table_ddls(sql_text)
        return tables

    def _extract_table_ddls(self, sql_text: str) -> None:
        """Extract ``CREATE TABLE ... (...);`` DDL blocks keyed by lowercase table name."""
        for m in _SQL_TABLE_DEF.finditer(sql_text):
            tname = m.group(1).lower()
            if tname in self.table_schemas:
                continue
            start = m.start()
            open_idx = sql_text.find("(", m.end())
            if open_idx == -1:
                continue
            depth = 0
            end_idx = -1
            for i in range(open_idx, min(len(sql_text), start + 4000)):
                ch = sql_text[i]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        end_idx = i + 1
                        if end_idx < len(sql_text) and sql_text[end_idx] == ";":
                            end_idx += 1
                        break
            if end_idx != -1:
                self.table_schemas[tname] = sql_text[start:end_idx].strip()

    def _tables_in(self, text: str) -> list[str]:
        if not self.known_tables:
            return []
        return sorted({t.lower() for t in _SQL_TABLE_USE.findall(text) if t.lower() in self._table_lookup})

    # ---- Python (AST)

    def _parse_python(self, text: str, rel: str, info: dict[str, Any]) -> None:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(text, filename=rel)
        except Exception:  # noqa: BLE001 — SyntaxError, RecursionError, ValueError (null bytes) ...
            self.unparsed_files.append(rel)
            return
        info["doc"] = first_doc_line(ast.get_docstring(tree))
        symbols, calls, imports, routes = info["symbols"], info["calls"], info["imports"], info["routes"]
        api_calls = info.setdefault("api_calls", [])
        import_lines = info.setdefault("import_lines", {})
        import_modules: dict[str, str] = {}
        import_symbols: dict[str, list[str]] = {}
        class_attrs: dict[str, dict[str, str]] = {}
        route_prefixes: dict[str, str] = {}
        for top_stmt in tree.body:
            if isinstance(top_stmt, ast.Assign) and isinstance(top_stmt.value, ast.Call):
                pfx = _extract_router_prefix(top_stmt.value)
                if pfx:
                    for tgt in top_stmt.targets:
                        if isinstance(tgt, ast.Name):
                            route_prefixes[tgt.id] = pfx

        def extract_class_attrs(cls_node: ast.ClassDef) -> dict[str, str]:
            attrs: dict[str, str] = {}
            for item in cls_node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    tname = _extract_type_name(item.annotation)
                    if tname:
                        attrs[item.target.id] = tname
                elif isinstance(item, ast.FunctionDef) and item.name == "__init__":
                    param_types: dict[str, str] = {}
                    for arg in (*item.args.posonlyargs, *item.args.args, *item.args.kwonlyargs):
                        if arg.annotation is not None:
                            tname = _extract_type_name(arg.annotation)
                            if tname:
                                param_types[arg.arg] = tname
                    for stmt in item.body:
                        if (isinstance(stmt, ast.AnnAssign)
                                and isinstance(stmt.target, ast.Attribute)
                                and isinstance(stmt.target.value, ast.Name)
                                and stmt.target.value.id == "self"):
                            tname = _extract_type_name(stmt.annotation)
                            if tname:
                                attrs[stmt.target.attr] = tname
                        elif isinstance(stmt, ast.Assign):
                            inferred = _infer_value_type(stmt.value, param_types)
                            if inferred:
                                for tgt in stmt.targets:
                                    if (isinstance(tgt, ast.Attribute)
                                            and isinstance(tgt.value, ast.Name)
                                            and tgt.value.id == "self"):
                                        attrs[tgt.attr] = inferred
            return attrs

        def visit(node: ast.AST, cls: str, func: str, locals_map: dict[str, str]) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    bases = [b.id if isinstance(b, ast.Name) else b.attr for b in child.bases
                             if isinstance(b, (ast.Name, ast.Attribute))]
                    end_ln = getattr(child, "end_lineno", child.lineno) or child.lineno
                    cls_sym: dict[str, Any] = {
                        "id": f"{rel}::{child.name}", "name": child.name, "kind": "class",
                        "line": child.lineno, "end_line": end_ln, "parent": "",
                        "doc": first_doc_line(ast.get_docstring(child)), "bases": bases,
                    }
                    if child.decorator_list:
                        deco_ln = min((getattr(d, "lineno", child.lineno) or child.lineno) for d in child.decorator_list)
                        if deco_ln < child.lineno:
                            cls_sym["decorator_start_line"] = deco_ln
                    symbols.append(cls_sym)
                    attrs = extract_class_attrs(child)
                    if attrs:
                        class_attrs[child.name] = attrs
                    visit(child, child.name, "", {})
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    full = f"{cls}.{child.name}" if cls else child.name
                    end_ln = getattr(child, "end_lineno", child.lineno) or child.lineno
                    if not func:  # skip nested helper functions
                        fn_sym: dict[str, Any] = {
                            "id": f"{rel}::{full}", "name": child.name,
                            "kind": "method" if cls else "function",
                            "line": child.lineno, "end_line": end_ln, "parent": cls,
                            "doc": first_doc_line(ast.get_docstring(child)),
                        }
                        if child.decorator_list:
                            deco_ln = min((getattr(d, "lineno", child.lineno) or child.lineno) for d in child.decorator_list)
                            if deco_ln < child.lineno:
                                fn_sym["decorator_start_line"] = deco_ln
                        symbols.append(fn_sym)
                    for deco in child.decorator_list:
                        route = _python_route(deco, route_prefixes)
                        if route:
                            routes.append({"route": route, "line": child.lineno, "handler": full})
                    fn_locals: dict[str, str] = dict(locals_map)  # closures / module globals stay visible
                    for arg in (*child.args.posonlyargs, *child.args.args, *child.args.kwonlyargs):
                        if arg.annotation is not None:
                            tname = _extract_type_name(arg.annotation)
                            if tname:
                                fn_locals[arg.arg] = tname
                    visit(child, cls, func or full, fn_locals)
                elif isinstance(child, ast.Import):
                    for alias in child.names:
                        imports.append(alias.name)
                        import_lines.setdefault(alias.name, child.lineno)
                        if alias.asname:
                            import_modules[alias.asname] = alias.name
                        else:
                            top = alias.name.split(".", 1)[0]
                            import_modules.setdefault(top, top)
                            import_modules[alias.name] = alias.name
                elif isinstance(child, ast.ImportFrom):
                    prefix = "." * child.level + (child.module or "")
                    imports.append(prefix)
                    import_lines.setdefault(prefix, child.lineno)
                    for a in child.names:
                        if a.name == "*":
                            continue
                        full_imp = f"{prefix}.{a.name}" if prefix and not prefix.endswith(".") else f"{prefix}{a.name}"
                        imports.append(full_imp)
                        import_lines.setdefault(full_imp, child.lineno)
                        import_symbols[a.asname or a.name] = [prefix, a.name]
                else:
                    if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                        tname = _extract_type_name(child.annotation)
                        if tname:
                            locals_map[child.target.id] = tname
                    elif isinstance(child, ast.Assign):
                        inferred = _infer_value_type(child.value, locals_map)
                        if inferred:
                            for tgt in child.targets:
                                if isinstance(tgt, ast.Name):
                                    locals_map[tgt.id] = inferred
                    elif isinstance(child, ast.Call):
                        if len(calls) < MAX_CALLS_PER_FILE:
                            rec = _encode_python_call(child, func or cls or "<module>", cls, locals_map)
                            if rec is not None:
                                calls.append(rec)
                        else:
                            self.truncated_files.add(rel)
                        api_hit = _extract_python_api_call(child, func or cls or "<module>", self.cfg.api_prefixes)
                        if api_hit is not None:
                            api_calls.append(api_hit)
                    visit(child, cls, func, locals_map)

        with contextlib.suppress(RecursionError):  # pathological, deeply nested source
            visit(tree, "", "", {})
        self._raw_py_meta[rel] = {
            "import_modules": import_modules,
            "import_symbols": import_symbols,
            "class_attrs": class_attrs,
        }

    # ---- JavaScript / TypeScript (regex)

    def _parse_js(self, text: str, rel: str, info: dict[str, Any]) -> None:
        _JsFileParser(self, text, rel, info).run()

    # ---- Go / Java / Kotlin / C# / Rust / PHP / Ruby (best effort)

    def _parse_generic(self, text: str, lang: str, info: dict[str, Any], rel: str = "") -> None:
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if line.lstrip().startswith(("//", "*", "/*", "#")):
                continue
            for kind, rule in GENERIC_RULES[lang]:
                m = rule.match(line)
                if m:
                    name = m.group(1)
                    sid = f"{rel}::{name}" if rel else name
                    info["symbols"].append({"id": sid, "name": name, "kind": kind, "line": idx + 1,
                                            "end_line": idx + 1, "parent": "", "doc": leading_comment(lines, idx)})
                    break
        info["idents"] = list(dict.fromkeys(_IDENT.findall(text)))[:2000]

    # ---- relationships

    def _build_symbol_index(
        self,
    ) -> tuple[
        dict[str, dict[str, Any]],
        dict[str, dict[str, str]],
        dict[tuple[str, str], dict[str, str]],
        dict[tuple[str, str], list[str]],
        dict[str, list[str]],
    ]:
        sym_by_id: dict[str, dict[str, Any]] = {}
        file_defs: dict[str, dict[str, str]] = defaultdict(dict)
        class_methods: dict[tuple[str, str], dict[str, str]] = defaultdict(dict)
        class_bases: dict[tuple[str, str], list[str]] = {}
        classes_by_name: dict[str, list[str]] = defaultdict(list)

        for rel, info in self.files.items():
            for sym in info["symbols"]:
                sid = sym.get("id") or f"{rel}::{sym['name']}"
                sym_by_id[sid] = sym
                if sym["kind"] == "class":
                    file_defs[rel][sym["name"]] = sid
                    class_bases[(rel, sym["name"])] = list(sym.get("bases") or [])
                    classes_by_name[sym["name"]].append(rel)
                elif sym["kind"] == "method" and sym.get("parent"):
                    class_methods[(rel, sym["parent"])][sym["name"]] = sid
                else:
                    file_defs[rel][sym["name"]] = sid
        return sym_by_id, file_defs, class_methods, class_bases, classes_by_name

    def _resolve_typed_call_target(
        self,
        rel: str,
        kind: str,
        target: str,
        attr: str,
        cur_cls: str,
        local_type: str,
        meta: dict[str, Any],
        file_defs: dict[str, dict[str, str]],
        module_index: dict[str, str],
        resolve_class: Any,
        lookup_method: Any,
    ) -> str | None:
        imp_mods = meta.get("import_modules") or {}
        imp_syms = meta.get("import_symbols") or {}
        cls_attrs = meta.get("class_attrs") or {}

        if kind == "self" and cur_cls:
            return lookup_method(rel, cur_cls, attr)
        if kind == "self_attr" and cur_cls:
            attr_type = (cls_attrs.get(cur_cls) or {}).get(target, "")
            resolved_cls = resolve_class(rel, attr_type)
            return lookup_method(resolved_cls[0], resolved_cls[1], attr) if resolved_cls else None
        if kind == "name":
            if target in file_defs.get(rel, {}):
                return file_defs[rel][target]
            if target in imp_syms:
                mod_spec, orig = imp_syms[target]
                tfile = self._resolve_python(rel, mod_spec, module_index)
                if tfile and orig in file_defs.get(tfile, {}):
                    return file_defs[tfile][orig]
            return None
        if kind == "attr":
            if target in imp_mods:
                tfile = self._resolve_python(rel, imp_mods[target], module_index)
                if tfile and attr in file_defs.get(tfile, {}):
                    return file_defs[tfile][attr]
            elif local_type:
                resolved_cls = resolve_class(rel, local_type)
                if resolved_cls:
                    return lookup_method(resolved_cls[0], resolved_cls[1], attr)
        return None

    def _classify_unresolved_call(
        self,
        rel: str,
        kind: str,
        target: str,
        attr: str,
        local_type: str,
        meta: dict[str, Any],
        module_index: dict[str, set[str]],
        resolve_class: Any,
        classes_by_name: dict[str, list[str]],
    ) -> str:
        """Classify a Python call whose exact target could not be resolved.

        Returns ``"external"`` when the call provably targets a builtin or a non-project module/type,
        ``"ambiguous"`` when the receiver is unknown and the method name is shared with built-in types
        (``x.get``, ``x.update`` ...), otherwise ``"name-only"``.
        """
        imp_mods = meta.get("import_modules") or {}
        imp_syms = meta.get("import_symbols") or {}
        if kind == "name":
            if target in imp_syms:
                if self._resolve_python(rel, imp_syms[target][0], module_index) is None:
                    return "external"  # from os.path import join; join(...)
            elif target in _BUILTIN_NAMES:
                return "external"  # len(...), open(...), sorted(...)
            return "name-only"
        if kind == "attr":
            if target in imp_mods:
                if self._resolve_python(rel, imp_mods[target], module_index) is None:
                    return "external"  # json.dumps(...), os.path.join(...)
                return "name-only"
            if local_type and not classes_by_name.get(local_type) and resolve_class(rel, local_type) is None:
                return "external"  # p = Path(...); p.exists()
        return "ambiguous" if attr in _AMBIGUOUS_METHOD_NAMES else "name-only"

    def _record_caller(
        self,
        name: str,
        entry: dict[str, Any],
        total_counts: dict[str, int],
    ) -> None:
        total_counts[name] += 1
        bucket = self.callers[name]
        if len(bucket) < MAX_CALLERS_PER_SYMBOL:
            bucket.append(entry)
        elif entry.get("confidence") == "exact":
            # Full bucket: an exact caller evicts the most recent name-only one (exact > name-only).
            for i in range(len(bucket) - 1, -1, -1):
                if bucket[i].get("confidence") != "exact":
                    bucket[i] = entry
                    break

    def _collect_callers(self) -> None:
        module_index = self._python_module_index()
        sym_by_id, file_defs, class_methods, class_bases, classes_by_name = self._build_symbol_index()

        def resolve_class(from_file: str, type_name: str) -> tuple[str, str] | None:
            if not type_name:
                return None
            if (from_file, type_name) in class_bases:
                return (from_file, type_name)
            imp_syms = (self._raw_py_meta.get(from_file) or {}).get("import_symbols") or {}
            if type_name in imp_syms:
                mod_spec, orig = imp_syms[type_name]
                tfile = self._resolve_python(from_file, mod_spec, module_index)
                if tfile and (tfile, orig) in class_bases:
                    return (tfile, orig)
            hits = classes_by_name.get(type_name) or []
            return (hits[0], type_name) if len(hits) == 1 else None

        def lookup_method(cls_file: str, cls_name: str, meth: str, depth: int = 0) -> str | None:
            if depth > 5:
                return None
            direct = class_methods.get((cls_file, cls_name), {}).get(meth)
            if direct:
                return direct
            for base_name in class_bases.get((cls_file, cls_name), []):
                resolved_base = resolve_class(cls_file, base_name)
                if resolved_base:
                    found = lookup_method(resolved_base[0], resolved_base[1], meth, depth + 1)
                    if found:
                        return found
            return None

        total_counts: dict[str, int] = defaultdict(int)
        total_id_counts: dict[str, int] = defaultdict(int)
        ambiguous_counts: dict[str, int] = defaultdict(int)
        exact_calls = name_only_calls = unresolved_calls = ambiguous_calls = external_calls = 0

        for rel, info in self.files.items():
            meta = self._raw_py_meta.get(rel) or {}
            called_names: set[str] = set()

            for rec in info["calls"]:
                if len(rec) in (3, 4):  # regex languages: [bare, line, scope(, is_attr)]
                    bare, line, scope = rec[0], rec[1], rec[2]
                    is_attr = len(rec) == 4
                    if bare in self.definitions and is_attr and bare in _AMBIGUOUS_METHOD_NAMES:
                        ambiguous_calls += 1
                        ambiguous_counts[bare] += 1
                    elif bare in self.definitions:
                        name_only_calls += 1
                        called_names.add(bare)
                        self._record_caller(
                            bare,
                            {"file": rel, "line": line, "caller": scope, "confidence": "name-only"},
                            total_counts,
                        )
                    else:
                        unresolved_calls += 1
                    continue

                kind, target, attr, line, scope, cur_cls, local_type = rec
                bare = attr or target
                target_id = self._resolve_typed_call_target(
                    rel, kind, target, attr, cur_cls, local_type, meta,
                    file_defs, module_index, resolve_class, lookup_method,
                )

                if target_id and target_id in sym_by_id:
                    exact_calls += 1
                    tfile = target_id.split("::", 1)[0]
                    if tfile != rel:
                        self._exact_edge_targets[rel].add(tfile)
                        prev_ln = self._exact_edge_lines.get((rel, tfile))
                        if prev_ln is None or int(line) < prev_ln:
                            self._exact_edge_lines[(rel, tfile)] = int(line)
                    sym_name = sym_by_id[target_id]["name"]
                    called_names.add(sym_name)
                    total_id_counts[target_id] += 1
                    if len(self.callers_by_id[target_id]) < MAX_CALLERS_PER_SYMBOL:
                        self.callers_by_id[target_id].append({
                            "file": rel, "line": line, "caller": scope, "confidence": "exact",
                        })
                    self._record_caller(
                        sym_name,
                        {
                            "file": rel, "line": line, "caller": scope,
                            "confidence": "exact", "target_id": target_id,
                        },
                        total_counts,
                    )
                elif bare in self.definitions:
                    fallback = self._classify_unresolved_call(
                        rel, kind, target, attr, local_type, meta, module_index, resolve_class, classes_by_name,
                    )
                    if fallback == "external":
                        external_calls += 1
                    elif fallback == "ambiguous":
                        ambiguous_calls += 1
                        ambiguous_counts[bare] += 1
                    else:
                        name_only_calls += 1
                        called_names.add(bare)
                        self._record_caller(
                            bare,
                            {"file": rel, "line": line, "caller": scope, "confidence": "name-only"},
                            total_counts,
                        )
                else:
                    unresolved_calls += 1

            # Drop raw calls from files map after stashing for scan_cache.json (save() strips idents too)
            self._raw_calls[rel] = info["calls"]
            self._raw_idents[rel] = list(info.get("idents") or [])
            info["called"] = sorted(called_names)[:300]
            info["calls"] = []

        self.truncated_callers = {n: tot for n, tot in total_counts.items() if tot > MAX_CALLERS_PER_SYMBOL}
        self.truncated_callers_by_id = {sid: tot for sid, tot in total_id_counts.items() if tot > MAX_CALLERS_PER_SYMBOL}
        self.ambiguous_callers = dict(sorted(ambiguous_counts.items()))
        self.stats = {
            "exact_calls": exact_calls,
            "name_only_calls": name_only_calls,
            "ambiguous_calls": ambiguous_calls,
            "external_calls": external_calls,
            "unresolved_calls": unresolved_calls,
            "unparsed_files": sorted(set(self.unparsed_files)),
            "truncated_callers": len(self.truncated_callers),
            "truncated_files": len(self.truncated_files),
        }
        self.graph_digest = self._compute_graph_digest()

    def _resolve_edges(self) -> None:
        module_index = self._python_module_index()
        class_owner = {n: defs[0]["file"] for n, defs in self.definitions.items()
                       if len(defs) == 1 and defs[0]["kind"] == "class"}
        edges: dict[tuple[str, str], int] = defaultdict(int)
        edge_lines: dict[tuple[str, str], int] = {}

        def record_line(src_file: str, dst_file: str, line_no: int) -> None:
            if line_no <= 0:
                return
            prev = edge_lines.get((src_file, dst_file))
            if prev is None or line_no < prev:
                edge_lines[(src_file, dst_file)] = line_no

        for rel, info in self.files.items():
            targets: set[str] = set(self._exact_edge_targets.get(rel, ()))
            for dst in targets:
                if (rel, dst) in self._exact_edge_lines:
                    record_line(rel, dst, self._exact_edge_lines[(rel, dst)])
            imp_lines = info.get("import_lines") or {}
            lang = info["lang"]
            if lang == "python":
                for imp in info["imports"]:
                    t = self._resolve_python(rel, imp, module_index)
                    if t:
                        targets.add(t)
                        if imp in imp_lines:
                            record_line(rel, t, int(imp_lines[imp]))
            elif lang in ("javascript", "typescript"):
                for imp in info["imports"]:
                    t = self._resolve_js(rel, imp)
                    if t:
                        targets.add(t)
                        if imp in imp_lines:
                            record_line(rel, t, int(imp_lines[imp]))
                        # Follow barrel re-exports (cycle-guarded, max depth 3)
                        queue: list[tuple[str, int]] = [(t, 1)]
                        seen_barrels: set[str] = {rel, t}
                        while queue:
                            cur_barrel, depth = queue.pop(0)
                            if depth > 3:
                                continue
                            b_info = self.files.get(cur_barrel) or {}
                            for re_spec in b_info.get("reexports") or []:
                                rt = self._resolve_js(cur_barrel, re_spec)
                                if rt and rt not in seen_barrels:
                                    seen_barrels.add(rt)
                                    targets.add(rt)
                                    if imp in imp_lines:
                                        record_line(rel, rt, int(imp_lines[imp]))
                                    if (self.files.get(rt) or {}).get("reexports"):
                                        queue.append((rt, depth + 1))
            else:
                idents = self._raw_idents.get(rel) or info.get("idents") or []
                targets.update(class_owner[i] for i in idents if i in class_owner)
            # symbol use: calling a uniquely defined class/function in another file (ignore methods to avoid d.get() false edges)
            for name in info.get("called", []):
                defs = self.definitions.get(name, [])
                if len(defs) == 1 and defs[0]["kind"] in ("class", "function"):
                    targets.add(defs[0]["file"])
            targets.discard(rel)
            for t in targets:
                edges[(rel, t)] += 1
        self.edges = dict(edges)
        self.edge_lines = edge_lines

    def _python_module_index(self) -> dict[str, set[str]]:
        index: dict[str, set[str]] = defaultdict(set)
        for rel, info in self.files.items():
            if info["lang"] != "python":
                continue
            parts = list(Path(rel).with_suffix("").parts)
            if parts and parts[-1] == "__init__":
                parts = parts[:-1]
            for i in range(len(parts)):
                index[".".join(parts[i:])].add(rel)
        return index

    def _resolve_python(self, rel: str, imp: str, index: dict[str, set[str]]) -> str | None:
        if imp.startswith("."):
            level = len(imp) - len(imp.lstrip("."))
            base = list(Path(rel).parent.parts)
            if level > 1:
                base = base[: max(0, len(base) - (level - 1))]
            imp = ".".join(base + [p for p in imp.lstrip(".").split(".") if p])
        parts = imp.split(".")
        for end in range(len(parts), 0, -1):
            hits = index.get(".".join(parts[:end]))
            if hits and len(hits) == 1:
                return next(iter(hits))
        return None

    def _propagate_js_route_prefixes(self) -> None:
        """Apply cross-file Express ``app.use('/prefix', routerVar)`` mounts onto target route files."""
        target_prefixes: dict[str, list[str]] = defaultdict(list)
        for rel, mdata in self._raw_js_mounts.items():
            imp_binds = mdata.get("imports") or {}
            for prefix, ident in mdata.get("mounts") or []:
                spec = imp_binds.get(ident)
                if not spec:
                    continue
                target = self._resolve_js(rel, spec)
                if target and target in self.files:
                    pfx = normalize_route_path(prefix)
                    if pfx != "/" and pfx not in target_prefixes[target]:
                        target_prefixes[target].append(pfx)
        for target, prefixes in target_prefixes.items():
            routes = self.files[target].get("routes") or []
            if not routes:
                continue
            updated: list[dict[str, Any]] = []
            seen_keys: set[tuple[str, int, str]] = set()
            for r in routes:
                raw_route = str(r.get("route") or "")
                parts = raw_route.split(" ", 1)
                if len(parts) == 2:
                    method, r_path = parts[0], normalize_route_path(parts[1])
                else:
                    method, r_path = "", normalize_route_path(raw_route)
                for pfx in prefixes:
                    if r_path == pfx or r_path.startswith(pfx + "/"):
                        full_path = r_path
                    else:
                        full_path = normalize_route_path(f"{pfx}/{r_path}")
                    full_route = f"{method} {full_path}".strip()
                    key = (full_route, int(r.get("line") or 1), str(r.get("handler") or ""))
                    if key not in seen_keys:
                        seen_keys.add(key)
                        updated.append({**r, "route": full_route})
            self.files[target]["routes"] = updated

    def _load_tsconfig_paths(self) -> list[tuple[str, str, list[tuple[str, list[str]]]]]:
        """Discover ``tsconfig.json`` / ``jsconfig.json`` files without following symlinks."""
        candidate_dirs: set[Path] = {self.root}
        for rel, info in self.files.items():
            if info.get("lang") in ("javascript", "typescript"):
                cur = (self.root / rel).parent
                while cur != self.root and self.root in cur.parents:
                    candidate_dirs.add(cur)
                    cur = cur.parent
        configs: list[tuple[str, str, list[tuple[str, list[str]]]]] = []
        seen_files: set[Path] = set()
        for d in sorted(candidate_dirs, key=lambda p: (-len(p.parts), p.as_posix())):
            for fname in ("tsconfig.json", "jsconfig.json"):
                cfg_path = d / fname
                if cfg_path in seen_files or cfg_path.is_symlink() or not cfg_path.is_file():
                    continue
                seen_files.add(cfg_path)
                try:
                    raw_text = cfg_path.read_text(encoding="utf-8", errors="ignore")
                    parsed = json.loads(_strip_jsonc(raw_text))
                except (OSError, ValueError, TypeError):
                    continue
                if not isinstance(parsed, dict):
                    continue
                opts = parsed.get("compilerOptions")
                if not isinstance(opts, dict):
                    continue
                base_raw = str(opts.get("baseUrl") or ".").strip() or "."
                cfg_rel = "" if d == self.root else d.relative_to(self.root).as_posix()
                base_norm = os.path.normpath((Path(cfg_rel) / base_raw).as_posix() if cfg_rel else base_raw).replace("\\", "/")
                if base_norm == ".":
                    base_norm = ""
                raw_paths = opts.get("paths")
                path_rules: list[tuple[str, list[str]]] = []
                if isinstance(raw_paths, dict):
                    for pat, targets in raw_paths.items():
                        if isinstance(pat, str) and isinstance(targets, list):
                            t_list = [str(t).strip() for t in targets if isinstance(t, str) and t.strip()]
                            if t_list:
                                path_rules.append((pat, t_list))
                    path_rules.sort(key=lambda kv: -len(kv[0].split("*", 1)[0]))
                if path_rules or base_raw != ".":
                    configs.append((cfg_rel, base_norm, path_rules))
        return configs

    def _resolve_js(self, rel: str, spec: str) -> str | None:
        bases: list[Path] = []
        if spec.startswith("."):
            bases.append(Path(os.path.normpath((Path(rel).parent / spec).as_posix())))
        else:
            for cfg_rel, base_norm, path_rules in self._tsconfigs:
                if cfg_rel and not (rel == cfg_rel or rel.startswith(cfg_rel + "/")):
                    continue
                matched_alias = False
                for pat, targets in path_rules:
                    if "*" in pat:
                        prefix, suffix = pat.split("*", 1)
                        if spec.startswith(prefix) and spec.endswith(suffix):
                            mid = spec[len(prefix): len(spec) - len(suffix) if suffix else len(spec)]
                            for tgt in targets:
                                mapped = tgt.replace("*", mid)
                                joined = f"{base_norm}/{mapped}" if base_norm else mapped
                                bases.append(Path(os.path.normpath(joined)))
                            matched_alias = True
                            break
                    elif spec == pat:
                        for tgt in targets:
                            joined = f"{base_norm}/{tgt}" if base_norm else tgt
                            bases.append(Path(os.path.normpath(joined)))
                        matched_alias = True
                        break
                if matched_alias:
                    break
            if not bases and spec.startswith(("@/", "~/")):
                bases.extend([Path("src") / spec[2:], Path(spec[2:])])
            elif not bases and not spec.startswith("/"):
                for cfg_rel, base_norm, _ in self._tsconfigs:
                    if cfg_rel and not (rel == cfg_rel or rel.startswith(cfg_rel + "/")):
                        continue
                    if base_norm:
                        bases.append(Path(os.path.normpath(f"{base_norm}/{spec}")))
        if not bases:
            return None
        for base in bases:
            stem = base.as_posix()
            for suffix in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", "/index.ts", "/index.tsx", "/index.js", "/index.jsx", "/index.mjs"):
                if stem + suffix in self.files:
                    return stem + suffix
        return None

    def _compute_graph_digest(self) -> str:
        """Deterministic 12-hex digest of scanned relative paths and blob hashes."""
        h = hashlib.sha256()
        for rel in sorted(self.files):
            blob = self._raw_blobs.get(rel, "")
            if not blob:
                try:
                    blob = _git_blob_sha1((self.root / rel).read_bytes())
                except OSError:
                    blob = str(self.files[rel].get("size", 0))
            h.update(f"{rel}\0{blob}\n".encode())
        return h.hexdigest()[:12]

    # ---- convenience

    def dependents(self) -> dict[str, int]:
        """How many files depend on each file."""
        count: dict[str, int] = defaultdict(int)
        for (_, dst) in self.edges:
            count[dst] += 1
        return count

    # ---- cache

    def save(self, path: Path, *, scan_cache: bool = True) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        compact_files = {
            rel: {k: v for k, v in info.items() if k not in ("calls", "idents", "import_lines", "called")}
            for rel, info in self.files.items()
        }
        payload = {
            "version": CACHE_VERSION,
            "root": self.root.name,
            "graph_digest": self.graph_digest,
            "files": compact_files,
            "edges": [[a, b, n] for (a, b), n in sorted(self.edges.items())],
            "edge_lines": [[a, b, ln] for (a, b), ln in sorted(self.edge_lines.items())],
            "callers": self.callers,
            "callers_by_id": self.callers_by_id,
            "tables": sorted(self.known_tables),
            "table_schemas": self.table_schemas,
            "stats": self.stats,
            "ambiguous_callers": self.ambiguous_callers,
            "truncated": {
                "callers": self.truncated_callers,
                "callers_by_id": self.truncated_callers_by_id,
                "files": sorted(set(self.truncated_files)),
            },
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if not scan_cache:
            # never leave an older scan_cache.json next to a newer code_graph.json (stale call reuse)
            with contextlib.suppress(OSError):
                path.with_name("scan_cache.json").unlink()
            return
        scan_cache_payload = {
            "version": CACHE_VERSION,
            "tables": sorted(self.known_tables),
            "file_calls": self._raw_calls,
            "file_idents": self._raw_idents,
            "file_import_lines": {rel: info["import_lines"] for rel, info in self.files.items() if info.get("import_lines")},
            "file_called": {rel: info["called"] for rel, info in self.files.items() if info.get("called")},
            "file_py_meta": self._raw_py_meta,
            "file_js_mounts": self._raw_js_mounts,
            "file_blobs": self._raw_blobs,
            "unparsed_files": sorted(set(self.unparsed_files)),
            "truncated_files": sorted(set(self.truncated_files)),
        }
        path.with_name("scan_cache.json").write_text(
            json.dumps(scan_cache_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )


class _JsFileParser:
    """Line-oriented regex parser for one JavaScript / TypeScript file.

    A small state machine over brace / paren depth tracks the open class and function scopes so that
    symbols get ``end_line`` values and calls / routes / API calls get an enclosing ``scope``.
    ``func_stack`` entries are ``[qualname, entry_brace_depth, symbol, body_opened, is_arrow]``.
    """

    def __init__(self, graph: CodeGraph, text: str, rel: str, info: dict[str, Any]):
        self.graph = graph
        self.rel = rel
        self.info = info
        self.lines = text.splitlines()
        self.symbols: list[dict[str, Any]] = info["symbols"]
        self.calls: list[list[Any]] = info["calls"]
        self.routes: list[dict[str, Any]] = info["routes"]
        self.stripped = self._strip_comments(self.lines)
        self.joined = "\n".join(self.stripped)
        self.brace_depth = 0
        self.paren_depth = 0
        self.class_stack: list[tuple[str, int, dict[str, Any]]] = []
        self.func_stack: list[list[Any]] = []
        self.scope = "<module>"
        self.file_prefix = ""

    # ---- driver

    def run(self) -> None:
        self._extract_imports()
        self.api_calls: list[dict[str, Any]] = self.info.setdefault("api_calls", [])
        self.file_prefix = self._extract_router_mounts()
        for idx, code in enumerate(self.stripped):
            if code.strip() and not code.lstrip().startswith("import "):
                self._parse_line(idx, code)
        self._close_unclosed()

    def _parse_line(self, idx: int, code: str) -> None:
        lineno = idx + 1
        self._scan_api_calls(code, lineno)
        no_str = _JS_STRING.sub('""', code)
        m = _JS_CLASS.match(code)
        if m:
            self._open_class(m, idx, lineno)
            self._advance(no_str, lineno)
            return
        fm, is_arrow = self._match_function(idx, code)
        if fm:
            self._open_function(fm.group(1), idx, lineno, no_str, is_arrow)
            self._advance(no_str, lineno)
            return
        if self._open_class_method(idx, code, lineno, no_str):
            self._advance(no_str, lineno)
            return
        self._match_route(idx, code, lineno)
        self._scan_calls(no_str, lineno, self.scope)
        self._advance(no_str, lineno)

    # ---- file-level extraction

    @staticmethod
    def _strip_comments(lines: list[str]) -> list[str]:
        in_block = False
        out: list[str] = []
        for line in lines:
            code, in_block = _strip_js_comments(line, in_block)
            out.append(code)
        return out

    def _line_of(self, offset: int) -> int:
        return self.joined.count("\n", 0, offset) + 1

    def _extract_imports(self) -> None:
        imports: list[str] = self.info["imports"]
        import_lines = self.info.setdefault("import_lines", {})
        for m in _JS_IMPORT.finditer(self.joined):
            spec = next(g for g in m.groups() if g)
            imports.append(spec)
            import_lines.setdefault(spec, self._line_of(m.start()))
        reexports: list[str] = []
        for rm in _JS_REEXPORT.finditer(self.joined):
            spec = rm.group(1)
            reexports.append(spec)
            if spec not in imports:
                imports.append(spec)
            import_lines.setdefault(spec, self._line_of(rm.start()))
        if reexports:
            self.info["reexports"] = list(dict.fromkeys(reexports))

    def _extract_router_mounts(self) -> str:
        """Record import bindings + ``app.use('/p', router)`` mounts; return a single file-wide route prefix."""
        imp_binds: dict[str, str] = {}
        for bm in _JS_IMPORT_BIND.finditer(self.joined):
            imp_binds[bm.group(1)] = bm.group(2)
        for rm in _JS_REQUIRE_BIND.finditer(self.joined):
            imp_binds.setdefault(rm.group(1), rm.group(2))
        mounts = [[normalize_route_path(mm.group(1)), mm.group(2)] for mm in _JS_MOUNT_ROUTER.finditer(self.joined)]
        if imp_binds or mounts:
            self.graph._raw_js_mounts[self.rel] = {"imports": imp_binds, "mounts": mounts}
        use_prefixes = [m.group(1) for m in _JS_ROUTER_USE.finditer(self.joined)]
        return use_prefixes[0] if len(use_prefixes) == 1 and not mounts else ""

    # ---- per-line extraction

    def _add_api_call(self, method: str, url: str, lineno: int) -> None:
        self.api_calls.append({"method": method, "url": normalize_route_path(url), "line": lineno, "caller": self.scope})

    def _scan_api_calls(self, code: str, lineno: int) -> None:
        for fm in _JS_FETCH.finditer(code):
            if "${" not in fm.group(1):
                self._add_api_call((fm.group(2) or "").upper(), fm.group(1), lineno)
        for am in _JS_AXIOS.finditer(code):
            if "${" not in am.group(2):
                self._add_api_call(am.group(1).upper(), am.group(2), lineno)
        prefixes = self.graph.cfg.api_prefixes
        if prefixes and not _JS_FETCH.search(code) and not _JS_AXIOS.search(code):
            for sm in _JS_STRING.finditer(code):
                lit = sm.group(0)[1:-1]
                if "${" not in lit and any(lit.startswith(p) for p in prefixes):
                    self._add_api_call("", lit, lineno)

    def _scan_calls(self, snippet: str, lineno: int, current_scope: str) -> None:
        if len(self.calls) >= MAX_CALLS_PER_FILE:
            self.graph.truncated_files.add(self.rel)
            return
        for cm in _CALL.finditer(snippet):
            if cm.group(1) in _CALL_STOP:
                continue
            if len(self.calls) >= MAX_CALLS_PER_FILE:
                self.graph.truncated_files.add(self.rel)
                break
            # 4th element marks a qualified call (`obj.fn(` / `obj?.fn(`); bare `fn(` stays 3-long
            is_attr = snippet[:cm.start()].rstrip().endswith(".")
            self.calls.append([cm.group(1), lineno, current_scope, 1] if is_attr
                              else [cm.group(1), lineno, current_scope])

    def _scan_decl_body(self, no_str: str, lineno: int, qual: str) -> None:
        """Scan calls on the declaration line itself (after ``=>`` or the opening ``{``)."""
        if "=>" in no_str:
            self._scan_calls(no_str.split("=>", 1)[1], lineno, qual)
        elif "{" in no_str and self.paren_depth == 0:
            self._scan_calls(no_str.split("{", 1)[1], lineno, qual)

    def _match_route(self, idx: int, code: str, lineno: int) -> None:
        m = _JS_ROUTE.search(code)
        if not m and idx + 1 < len(self.stripped) and _JS_ROUTE_OPEN.search(code):
            m = _JS_ROUTE.search(code + " " + self.stripped[idx + 1])
        if not m:
            return
        raw_path = m.group(2)
        pfx = self.file_prefix
        norm_path = normalize_route_path(f"{pfx}/{raw_path}" if pfx and not raw_path.startswith(pfx) else raw_path)
        self.routes.append({"route": f"{m.group(1).upper()} {norm_path}", "line": lineno, "handler": self.scope})

    # ---- declarations

    def _symbol(self, qual: str, name: str, kind: str, lineno: int, parent: str, idx: int) -> dict[str, Any]:
        sym = {"id": f"{self.rel}::{qual}", "name": name, "kind": kind, "line": lineno,
               "end_line": lineno, "parent": parent, "doc": leading_comment(self.lines, idx)}
        self.symbols.append(sym)
        return sym

    def _open_class(self, m: re.Match[str], idx: int, lineno: int) -> None:
        cls = m.group(1)
        sym = self._symbol(cls, cls, "class", lineno, "", idx)
        sym["bases"] = [m.group(2)] if m.group(2) else []
        self.class_stack.append((cls, self.brace_depth, sym))
        self.func_stack.clear()

    def _match_function(self, idx: int, code: str) -> tuple[re.Match[str] | None, bool]:
        """Match a function / arrow / hook-wrapped declaration; returns ``(match, is_arrow)``."""
        m = _JS_FUNC.match(code)
        if m:
            return m, False
        m = _JS_ARROW.match(code)
        if m:
            return m, True
        if idx + 1 < len(self.stripped):
            nxt = self.stripped[idx + 1]
            hm = _JS_HOOK_START.match(code)
            if hm and ("=>" in nxt or "function" in nxt):
                return hm, "=>" in nxt
        mm = _JS_ARROW_MULTI_START.match(code)
        if mm and self._is_multiline_arrow(idx, mm):
            return mm, True
        return None, False

    def _is_multiline_arrow(self, idx: int, mm: re.Match[str]) -> bool:
        """``const f = (a,\\n b) =>``: find the closing paren of the parameter list (45-line window)."""
        pdepth = 0
        for j in range(idx, min(len(self.stripped), idx + 45)):
            seg = mm.group(2) if j == idx else self.stripped[j]
            for pos, ch in enumerate(seg):
                if ch == "(":
                    pdepth += 1
                elif ch == ")":
                    pdepth -= 1
                    if pdepth <= 0:
                        nxt = self.stripped[j + 1] if j + 1 < len(self.stripped) else ""
                        return "=>" in seg[pos + 1:] or "=>" in nxt
        return False

    def _open_function(self, fn: str, idx: int, lineno: int, no_str: str, is_arrow: bool) -> None:
        if not self.func_stack and not self.class_stack:
            qual, kind, parent = fn, "function", ""
        elif len(self.func_stack) == 1 and not self.class_stack:
            parent = self.func_stack[0][0]
            qual, kind = f"{parent}.{fn}", "method"
        else:  # deeper nesting: not a symbol, but its calls belong to the current scope
            self._scan_calls(no_str, lineno, self.scope)
            return
        sym = self._symbol(qual, fn, kind, lineno, parent, idx)
        self.func_stack.append([qual, self.brace_depth, sym, False, is_arrow])
        self._scan_decl_body(no_str, lineno, qual)

    def _open_class_method(self, idx: int, code: str, lineno: int, no_str: str) -> bool:
        if not (self.class_stack and self.brace_depth == self.class_stack[-1][1] + 1):
            return False
        m = _JS_METHOD.match(code)
        if not m or m.group(1) in _JS_METHOD_STOP:
            return False
        cls, meth = self.class_stack[-1][0], m.group(1)
        qual = f"{cls}.{meth}"
        sym = self._symbol(qual, meth, "method", lineno, cls, idx)
        self.func_stack.append([qual, self.brace_depth, sym, False, False])
        if "{" in no_str:
            self._scan_calls(no_str.split("{", 1)[1], lineno, qual)
        return True

    # ---- scope tracking

    def _advance(self, no_str: str, lineno: int) -> None:
        """Update brace/paren depth after a line and close the scopes that ended on it."""
        self.paren_depth = max(0, self.paren_depth + no_str.count("(") - no_str.count(")"))
        delta = no_str.count("{") - no_str.count("}")
        self.brace_depth = max(0, self.brace_depth + delta)
        expr_arrow_done = self._open_pending_body(no_str, lineno)
        self._close_functions(no_str, lineno, delta, expr_arrow_done)
        self._close_classes(no_str, lineno, delta)
        if self.func_stack:
            self.scope = self.func_stack[-1][0]
        else:
            self.scope = self.class_stack[-1][0] if self.class_stack else "<module>"

    def _open_pending_body(self, no_str: str, lineno: int) -> bool:
        """Mark the innermost function body as opened; True if an expression-bodied arrow ended here."""
        if not self.func_stack:
            return False
        top = self.func_stack[-1]
        _, entry_depth, top_sym, body_opened, is_arrow = top
        if body_opened:
            return False
        if is_arrow:
            if "=>" not in no_str:
                return False
            top[3] = True
            return "{" not in no_str.split("=>", 1)[1]
        if self.paren_depth == 0 and "{" in no_str and (")" not in no_str or no_str.rfind("{") > no_str.rfind(")")):
            top[3] = True
        if (not top[3] and self.paren_depth == 0 and self.brace_depth <= entry_depth
                and (no_str.rstrip().endswith(";") or lineno - int(top_sym["line"]) >= 20)):
            self.func_stack.pop()  # declaration without a body (overload / abstract / give up after 20 lines)
            top_sym["end_line"] = lineno
        return False

    def _close_functions(self, no_str: str, lineno: int, delta: int, expr_arrow_done: bool) -> None:
        while self.func_stack:
            top = self.func_stack[-1]
            if not (top[3] and self.brace_depth <= top[1] and (delta != 0 or "}" in no_str or expr_arrow_done)):
                break
            self.func_stack.pop()
            top[2]["end_line"] = lineno
            expr_arrow_done = False

    def _close_classes(self, no_str: str, lineno: int, delta: int) -> None:
        while self.class_stack and self.brace_depth <= self.class_stack[-1][1] and (delta != 0 or "}" in no_str):
            _, _, popped_cls = self.class_stack.pop()
            popped_cls["end_line"] = lineno

    def _close_unclosed(self) -> None:
        last = len(self.lines)
        for entry in self.func_stack:
            entry[2]["end_line"] = max(entry[2]["line"], last)
        for _, _, unclosed_cls in self.class_stack:
            unclosed_cls["end_line"] = max(unclosed_cls["line"], last)


def _git_blob_sha1(data: bytes) -> str:
    """Content hash identical to ``git hash-object`` (computed in pure Python, no git subprocess)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def _extract_type_name(ann: ast.AST | None) -> str:
    """Extract a class/type name from simple annotations like ``Repo``, ``Repo | None``, or ``Optional[Repo]``."""
    if ann is None:
        return ""
    if isinstance(ann, ast.Name):
        return "" if ann.id in ("None", "Any", "object", "str", "int", "float", "bool", "list", "dict", "set", "tuple") else ann.id
    if isinstance(ann, ast.Attribute):
        return ann.attr
    if isinstance(ann, ast.BinOp) and isinstance(ann.op, ast.BitOr):
        return _extract_type_name(ann.left) or _extract_type_name(ann.right)
    if isinstance(ann, ast.Subscript):
        base = ann.value.id if isinstance(ann.value, ast.Name) else (ann.value.attr if isinstance(ann.value, ast.Attribute) else "")
        if base in ("Optional", "Union"):
            if isinstance(ann.slice, ast.Tuple):
                for elt in ann.slice.elts:
                    t = _extract_type_name(elt)
                    if t:
                        return t
            else:
                return _extract_type_name(ann.slice)
    return ""


def _infer_value_type(val: ast.AST, locals_map: dict[str, str]) -> str:
    """Infer a class name from ``ClassName(...)``, ``param``, or ``param or ClassName(...)``."""
    if isinstance(val, ast.Name):
        return locals_map.get(val.id, "")
    if isinstance(val, ast.Call):
        if isinstance(val.func, ast.Name) and val.func.id[:1].isupper():
            return val.func.id
        if isinstance(val.func, ast.Attribute) and val.func.attr[:1].isupper():
            return val.func.attr
    if isinstance(val, ast.BoolOp) and isinstance(val.op, ast.Or):
        for item in val.values:
            t = _infer_value_type(item, locals_map)
            if t:
                return t
    return ""


def _encode_python_call(node: ast.Call, scope: str, cur_cls: str, locals_map: dict[str, str]) -> list[Any] | None:
    fn = node.func
    if isinstance(fn, ast.Name):
        if fn.id.startswith("__"):
            return None
        return ["name", fn.id, "", node.lineno, scope, cur_cls, ""]
    if isinstance(fn, ast.Attribute):
        if fn.attr.startswith("__"):
            return None
        if isinstance(fn.value, ast.Name):
            if fn.value.id in ("self", "cls"):
                return ["self", "", fn.attr, node.lineno, scope, cur_cls, ""]
            return ["attr", fn.value.id, fn.attr, node.lineno, scope, cur_cls, locals_map.get(fn.value.id, "")]
        if (isinstance(fn.value, ast.Attribute)
                and isinstance(fn.value.value, ast.Name)
                and fn.value.value.id == "self"):
            return ["self_attr", fn.value.attr, fn.attr, node.lineno, scope, cur_cls, ""]
        if isinstance(fn.value, ast.Call):
            ctor = _infer_value_type(fn.value, locals_map)
            if ctor:  # ClassName(...).method(...)
                return ["attr", "", fn.attr, node.lineno, scope, cur_cls, ctor]
        return ["other", "", fn.attr, node.lineno, scope, cur_cls, ""]
    return None


def _strip_js_comments(line: str, in_block: bool) -> tuple[str, bool]:
    """Strip /* ... */ and // ... comments from one JS/TS line, respecting string literals."""
    out: list[str] = []
    i = 0
    n = len(line)
    quote = ""
    while i < n:
        ch = line[i]
        if in_block:
            end = line.find("*/", i)
            if end == -1:
                return "".join(out), True
            in_block = False
            i = end + 2
            continue
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
        elif line.startswith("/*", i):
            in_block = True
            i += 2
        elif line.startswith("//", i):
            break
        else:
            out.append(ch)
            i += 1
    return "".join(out), in_block


def normalize_route_path(path: str) -> str:
    """Normalize an HTTP route path for consistent cross-stack matching."""
    cleaned = str(path or "").split("?", 1)[0].strip()
    if not cleaned:
        return "/"
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    cleaned = re.sub(r"/+", "/", cleaned)
    if len(cleaned) > 1:
        cleaned = cleaned.rstrip("/")
    return cleaned


def _canonical_route_segments(path: str) -> list[str]:
    norm = normalize_route_path(path)
    if norm == "/":
        return []
    segs: list[str] = []
    for seg in norm.lstrip("/").split("/"):
        if (seg.startswith("{") and seg.endswith("}")) or (seg.startswith("<") and seg.endswith(">")) or seg.startswith(":"):
            segs.append("{}")
        else:
            segs.append(seg.lower())
    return segs


def match_route_url(backend_route: str, client_url: str, client_method: str = "") -> str | None:
    """Return ``'exact'``, ``'prefix'``, or ``None`` when matching a backend route and literal client URL."""
    parts = backend_route.strip().split(" ", 1)
    if len(parts) == 2:
        b_method, b_path = parts[0].upper(), parts[1]
    else:
        b_method, b_path = "", parts[0]
    c_method = (client_method or "").upper()
    if b_method and b_method not in ("ROUTE", "ALL") and c_method and b_method != c_method:
        return None
    b_segs = _canonical_route_segments(b_path)
    c_segs = _canonical_route_segments(client_url)
    if not b_segs or not c_segs:
        return None
    if b_segs == c_segs:
        return "exact"
    if len(c_segs) >= len(b_segs) and c_segs[: len(b_segs)] == b_segs:
        return "prefix"
    if len(b_segs) >= len(c_segs) and b_segs[: len(c_segs)] == c_segs:
        return "prefix"
    return None


def _extract_router_prefix(call: ast.Call) -> str:
    fn = call.func
    cname = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
    if cname not in ("APIRouter", "Blueprint"):
        return ""
    for kw in call.keywords:
        if kw.arg in ("prefix", "url_prefix") and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return normalize_route_path(kw.value.value)
    return ""


def _extract_python_api_call(call: ast.Call, scope: str, api_prefixes: list[str]) -> dict[str, Any] | None:
    if not call.args or not isinstance(call.args[0], ast.Constant) or not isinstance(call.args[0].value, str):
        return None
    url = call.args[0].value
    if not url.startswith("/"):
        return None
    fn = call.func
    method = ""
    matched = False
    if (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name)
            and fn.value.id in ("requests", "httpx") and fn.attr in ("get", "post", "put", "delete", "patch")):
        method = fn.attr.upper()
        matched = True
    if not matched and api_prefixes and any(url.startswith(p) for p in api_prefixes):
        matched = True
    if not matched:
        return None
    return {"method": method, "url": normalize_route_path(url), "line": call.lineno, "caller": scope}


def _python_route(deco: ast.expr, route_prefixes: dict[str, str] | None = None) -> str:
    """``@app.get('/x')`` / ``@router.route('/x')`` -> ``GET /x`` (Flask, FastAPI, ...)."""
    if (isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute)
            and deco.func.attr in _HTTP_METHODS and deco.args
            and isinstance(deco.args[0], ast.Constant) and isinstance(deco.args[0].value, str)):
        raw_path = deco.args[0].value
        owner_name = deco.func.value.id if isinstance(deco.func.value, ast.Name) else ""
        pfx = (route_prefixes or {}).get(owner_name, "")
        if pfx and not raw_path.startswith(pfx):
            full_path = normalize_route_path(f"{pfx}/{raw_path}")
        else:
            full_path = normalize_route_path(raw_path)
        return f"{deco.func.attr.upper()} {full_path}"
    return ""


def _strip_jsonc(text: str) -> str:
    """Strip // comments, /* */ block comments, and trailing commas from JSONC text."""
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1
    cleaned = "".join(out)
    return re.sub(r",\s*([}\]])", r"\1", cleaned)


def glob_match(rel: str, patterns: list[str]) -> bool:
    """fnmatchcase where ``*`` also crosses ``/`` (patterns are project-relative, ``/``-separated)."""
    return any(fnmatch.fnmatchcase(rel, p) for p in patterns)
