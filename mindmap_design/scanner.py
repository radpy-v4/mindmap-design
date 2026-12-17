"""Source scanner: builds a file/symbol/dependency graph for (almost) any code base.

* Python is parsed with :mod:`ast` (accurate).
* JavaScript / TypeScript use regular expressions (good).
* Go, Java, Kotlin, C#, Rust, PHP and Ruby use lightweight regexes (best effort).

Nothing is ever executed or imported - files are only read as text.
"""

from __future__ import annotations

import ast
import contextlib
import fnmatch
import json
import os
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .config import LANGUAGES, Config

MAX_CALLS_PER_FILE = 4000
MAX_CALLERS_PER_SYMBOL = 40
CACHE_VERSION = 3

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


# --------------------------------------------------------------------------- file discovery


def iter_source_files(cfg: Config) -> Iterator[Path]:
    """Yield source files under the project root, honouring include/exclude settings."""
    root = cfg.root
    starts = [root / inc for inc in cfg.include] if cfg.include else [root]
    seen: set[Path] = set()
    max_bytes = cfg.max_file_kb * 1024
    for start in starts:
        if not start.exists():
            continue
        if start.is_file():
            candidates = [start]
            walker: list[tuple[str, list[str], list[str]]] = []
        else:
            candidates = []
            walker = os.walk(start, followlinks=False)  # type: ignore[assignment]
        for dirpath, dirnames, filenames in walker:
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in cfg.exclude_dirs and not d.startswith(".") and not (Path(dirpath) / d).is_symlink()
            )
            candidates.extend(Path(dirpath) / f for f in sorted(filenames))
        for path in candidates:
            if path in seen or path.suffix.lower() not in cfg.extensions:
                continue
            if path.name.endswith((".d.ts", ".min.js")) or path.is_symlink():
                continue
            try:
                if path.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            seen.add(path)
            yield path


# --------------------------------------------------------------------------- language rules

_JS_IMPORT = re.compile(
    r"""(?:import|export)\s+(?:[^'";]*?\s+from\s+)?['"]([^'"]+)['"]"""
    r"""|require\(\s*['"]([^'"]+)['"]\s*\)|import\(\s*['"]([^'"]+)['"]\s*\)"""
)
_JS_CLASS = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([A-Za-z_$][\w$.]*))?")
_JS_FUNC = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)")
_JS_ARROW = re.compile(r"^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:React\.)?(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*(?::\s*[^=]+)?=>")
_JS_ROUTE = re.compile(r"""\b(?:router|app|server)\.(get|post|put|delete|patch|all)\s*\(\s*["'`]([^"'`]+)["'`]""")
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
_CALL_STOP = {"if", "for", "while", "switch", "catch", "return", "function", "typeof", "require", "import", "super", "new", "await"}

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


# --------------------------------------------------------------------------- graph


class CodeGraph:
    """Bidirectional file/symbol/dependency graph of a project."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.root = cfg.root
        self.files: dict[str, dict[str, Any]] = {}
        self.definitions: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.callers: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.edges: dict[tuple[str, str], int] = {}
        self.known_tables: set[str] = set()
        self.table_schemas: dict[str, str] = {}
        self.truncated_callers: dict[str, int] = {}
        self.truncated_files: set[str] = set()
        self.cache_hits: int = 0
        self._raw_calls: dict[str, list[list[Any]]] = {}

    # ---- scanning

    def scan(self, cache_path: Path | None = None) -> CodeGraph:
        self.known_tables = self._load_schema_tables()
        self._table_lookup = {t.lower() for t in self.known_tables}
        cached_files: dict[str, Any] = {}
        cached_calls: dict[str, Any] = {}
        cached_truncated: set[str] = set()
        if cache_path is not None and cache_path.is_file():
            try:
                payload = json.loads(cache_path.read_text(encoding="utf-8"))
                if (isinstance(payload, dict)
                        and payload.get("version") == CACHE_VERSION
                        and set(payload.get("tables") or []) == self.known_tables):
                    cached_files = payload.get("files") or {}
                    cached_calls = payload.get("file_calls") or {}
                    cached_truncated = set((payload.get("truncated") or {}).get("files") or [])
            except (OSError, ValueError, TypeError):
                cached_files, cached_calls, cached_truncated = {}, {}, set()

        for path in iter_source_files(self.cfg):
            rel = path.relative_to(self.root).as_posix()
            lang = LANGUAGES.get(path.suffix.lower())
            try:
                st = path.stat()
            except OSError:
                continue
            prev = cached_files.get(rel)
            if (isinstance(prev, dict)
                    and prev.get("mtime_ns") == st.st_mtime_ns
                    and prev.get("size") == st.st_size
                    and prev.get("lang") == lang
                    and rel in cached_calls):
                info = {**prev, "calls": list(cached_calls[rel])}
                if rel in cached_truncated:
                    self.truncated_files.add(rel)
                self.cache_hits += 1
            else:
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                info = {"lang": lang, "lines": text.count("\n") + 1, "doc": "", "symbols": [], "imports": [],
                        "calls": [], "tables": self._tables_in(text), "routes": [], "idents": [],
                        "mtime_ns": st.st_mtime_ns, "size": st.st_size}
                if lang == "python":
                    self._parse_python(text, rel, info)
                elif lang in ("javascript", "typescript"):
                    self._parse_js(text, rel, info)
                elif lang in GENERIC_RULES:
                    self._parse_generic(text, lang, info)
            self.files[rel] = info
            for sym in info["symbols"]:
                self.definitions[sym["name"]].append({**sym, "file": rel})
        self._collect_callers()
        self._resolve_edges()
        return self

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
            tree = ast.parse(text)
        except Exception:  # noqa: BLE001 — SyntaxError, RecursionError, ValueError (null bytes) ...
            return
        info["doc"] = first_doc_line(ast.get_docstring(tree))
        symbols, calls, imports, routes = info["symbols"], info["calls"], info["imports"], info["routes"]

        def visit(node: ast.AST, cls: str, func: str) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    bases = [b.id if isinstance(b, ast.Name) else b.attr for b in child.bases
                             if isinstance(b, (ast.Name, ast.Attribute))]
                    symbols.append({"name": child.name, "kind": "class", "line": child.lineno, "parent": "",
                                    "doc": first_doc_line(ast.get_docstring(child)), "bases": bases})
                    visit(child, child.name, "")
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    full = f"{cls}.{child.name}" if cls else child.name
                    if not func:  # skip nested helper functions
                        symbols.append({"name": child.name, "kind": "method" if cls else "function",
                                        "line": child.lineno, "parent": cls,
                                        "doc": first_doc_line(ast.get_docstring(child))})
                    for deco in child.decorator_list:
                        route = _python_route(deco)
                        if route:
                            routes.append({"route": route, "line": child.lineno, "handler": full})
                    visit(child, cls, func or full)
                elif isinstance(child, ast.Import):
                    imports.extend(alias.name for alias in child.names)
                elif isinstance(child, ast.ImportFrom):
                    prefix = "." * child.level + (child.module or "")
                    imports.append(prefix)
                    imports.extend(f"{prefix}.{a.name}" if prefix and not prefix.endswith(".") else f"{prefix}{a.name}"
                                   for a in child.names if a.name != "*")
                else:
                    if isinstance(child, ast.Call):
                        if len(calls) < MAX_CALLS_PER_FILE:
                            name = (child.func.id if isinstance(child.func, ast.Name)
                                    else child.func.attr if isinstance(child.func, ast.Attribute) else "")
                            if name and not name.startswith("__"):
                                calls.append([name, child.lineno, func or cls or "<module>"])
                        else:
                            self.truncated_files.add(rel)
                    visit(child, cls, func)

        with contextlib.suppress(RecursionError):  # pathological, deeply nested source
            visit(tree, "", "")

    # ---- JavaScript / TypeScript (regex)

    def _parse_js(self, text: str, rel: str, info: dict[str, Any]) -> None:
        lines = text.splitlines()
        symbols, calls, routes = info["symbols"], info["calls"], info["routes"]
        in_block = False
        stripped_lines: list[str] = []
        for line in lines:
            code, in_block = _strip_js_comments(line, in_block)
            stripped_lines.append(code)
        for m in _JS_IMPORT.finditer("\n".join(stripped_lines)):
            info["imports"].append(next(g for g in m.groups() if g))

        brace_depth = 0
        class_stack: list[tuple[str, int]] = []
        func_scope: tuple[str, int] | None = None
        scope = "<module>"

        def advance_braces(no_str: str) -> None:
            nonlocal brace_depth, func_scope, scope
            delta = no_str.count("{") - no_str.count("}")
            brace_depth = max(0, brace_depth + delta)
            if (func_scope is not None and brace_depth <= func_scope[1]
                    and (delta != 0 or "}" in no_str or ("{" not in no_str and "=>" in no_str))):
                func_scope = None
            while class_stack and brace_depth <= class_stack[-1][1] and (delta != 0 or "}" in no_str):
                class_stack.pop()
            scope = func_scope[0] if func_scope else (class_stack[-1][0] if class_stack else "<module>")

        def scan_calls(snippet: str, lineno: int, current_scope: str) -> None:
            if len(calls) >= MAX_CALLS_PER_FILE:
                self.truncated_files.add(rel)
                return
            for cm in _CALL.finditer(snippet):
                if cm.group(1) not in _CALL_STOP:
                    if len(calls) < MAX_CALLS_PER_FILE:
                        calls.append([cm.group(1), lineno, current_scope])
                    else:
                        self.truncated_files.add(rel)
                        break

        for idx, code in enumerate(stripped_lines):
            lineno = idx + 1
            if not code.strip() or code.lstrip().startswith("import "):
                continue
            no_str = _JS_STRING.sub('""', code)
            m = _JS_CLASS.match(code)
            if m:
                cls = m.group(1)
                symbols.append({"name": cls, "kind": "class", "line": lineno, "parent": "",
                                "doc": leading_comment(lines, idx), "bases": [m.group(2)] if m.group(2) else []})
                class_stack.append((cls, brace_depth))
                func_scope = None
                advance_braces(no_str)
                continue
            m = _JS_FUNC.match(code) or _JS_ARROW.match(code)
            if m:
                fn = m.group(1)
                symbols.append({"name": fn, "kind": "function", "line": lineno, "parent": "",
                                "doc": leading_comment(lines, idx)})
                func_scope = (fn, brace_depth)
                if "{" in no_str:
                    scan_calls(no_str.split("{", 1)[1], lineno, fn)
                elif "=>" in no_str:
                    scan_calls(no_str.split("=>", 1)[1], lineno, fn)
                advance_braces(no_str)
                continue
            if class_stack and brace_depth == class_stack[-1][1] + 1:
                m = _JS_METHOD.match(code)
                if m and m.group(1) not in _JS_METHOD_STOP:
                    cls = class_stack[-1][0]
                    meth = m.group(1)
                    symbols.append({"name": meth, "kind": "method", "line": lineno, "parent": cls,
                                    "doc": leading_comment(lines, idx)})
                    func_scope = (f"{cls}.{meth}", brace_depth)
                    if "{" in no_str:
                        scan_calls(no_str.split("{", 1)[1], lineno, f"{cls}.{meth}")
                    advance_braces(no_str)
                    continue
            m = _JS_ROUTE.search(code)
            if m:
                routes.append({"route": f"{m.group(1).upper()} {m.group(2)}", "line": lineno, "handler": scope})
            scan_calls(no_str, lineno, scope)
            advance_braces(no_str)

    # ---- Go / Java / Kotlin / C# / Rust / PHP / Ruby (best effort)

    def _parse_generic(self, text: str, lang: str, info: dict[str, Any]) -> None:
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if line.lstrip().startswith(("//", "*", "/*", "#")):
                continue
            for kind, rule in GENERIC_RULES[lang]:
                m = rule.match(line)
                if m:
                    info["symbols"].append({"name": m.group(1), "kind": kind, "line": idx + 1, "parent": "",
                                            "doc": leading_comment(lines, idx)})
                    break
        info["idents"] = list(dict.fromkeys(_IDENT.findall(text)))[:2000]

    # ---- relationships

    def _collect_callers(self) -> None:
        total_counts: dict[str, int] = defaultdict(int)
        for rel, info in self.files.items():
            for name, line, scope in info["calls"]:
                if name in self.definitions:
                    total_counts[name] += 1
                    if len(self.callers[name]) < MAX_CALLERS_PER_SYMBOL:
                        self.callers[name].append({"file": rel, "line": line, "caller": scope})
            # drop raw calls from memory after stashing for cache: callers/edges are all we keep
            self._raw_calls[rel] = info["calls"]
            info["called"] = sorted({c[0] for c in info["calls"] if c[0] in self.definitions})[:300]
            info["calls"] = []
        self.truncated_callers = {n: tot for n, tot in total_counts.items() if tot > MAX_CALLERS_PER_SYMBOL}

    def _resolve_edges(self) -> None:
        module_index = self._python_module_index()
        class_owner = {n: defs[0]["file"] for n, defs in self.definitions.items()
                       if len(defs) == 1 and defs[0]["kind"] == "class"}
        edges: dict[tuple[str, str], int] = defaultdict(int)
        for rel, info in self.files.items():
            targets: set[str] = set()
            lang = info["lang"]
            if lang == "python":
                for imp in info["imports"]:
                    t = self._resolve_python(rel, imp, module_index)
                    if t:
                        targets.add(t)
            elif lang in ("javascript", "typescript"):
                for imp in info["imports"]:
                    t = self._resolve_js(rel, imp)
                    if t:
                        targets.add(t)
            else:
                targets.update(class_owner[i] for i in info["idents"] if i in class_owner)
            # symbol use: calling a uniquely defined class/function in another file (ignore methods to avoid d.get() false edges)
            for name in info.get("called", []):
                defs = self.definitions.get(name, [])
                if len(defs) == 1 and defs[0]["kind"] in ("class", "function"):
                    targets.add(defs[0]["file"])
            targets.discard(rel)
            for t in targets:
                edges[(rel, t)] += 1
        self.edges = dict(edges)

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

    def _resolve_js(self, rel: str, spec: str) -> str | None:
        if spec.startswith("."):
            base = Path(os.path.normpath((Path(rel).parent / spec).as_posix()))
            bases = [base]
        elif spec.startswith(("@/", "~/")):
            bases = [Path("src") / spec[2:], Path(spec[2:])]
        else:
            return None
        for base in bases:
            stem = base.as_posix()
            for suffix in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", "/index.ts", "/index.tsx", "/index.js", "/index.jsx", "/index.mjs"):
                if stem + suffix in self.files:
                    return stem + suffix
        return None

    # ---- convenience

    def dependents(self) -> dict[str, int]:
        """How many files depend on each file."""
        count: dict[str, int] = defaultdict(int)
        for (_, dst) in self.edges:
            count[dst] += 1
        return count

    # ---- cache

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": CACHE_VERSION,
            "root": self.root.name,
            "files": self.files,
            "edges": [[a, b, n] for (a, b), n in sorted(self.edges.items())],
            "callers": self.callers,
            "tables": sorted(self.known_tables),
            "table_schemas": self.table_schemas,
            "file_calls": self._raw_calls,
            "truncated": {
                "callers": self.truncated_callers,
                "files": sorted(set(self.truncated_files)),
            },
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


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


def _python_route(deco: ast.expr) -> str:
    """``@app.get('/x')`` / ``@router.route('/x')`` -> ``GET /x`` (Flask, FastAPI, ...)."""
    if (isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute)
            and deco.func.attr in _HTTP_METHODS and deco.args
            and isinstance(deco.args[0], ast.Constant) and isinstance(deco.args[0].value, str)):
        return f"{deco.func.attr.upper()} {deco.args[0].value}"
    return ""


def glob_match(rel: str, patterns: list[str]) -> bool:
    """fnmatchcase where ``*`` also crosses ``/`` (patterns are project-relative, ``/``-separated)."""
    return any(fnmatch.fnmatchcase(rel, p) for p in patterns)
