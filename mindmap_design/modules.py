"""Group scanned files into modules and map modules to architectural layers."""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .config import Config, slugify
from .scanner import CodeGraph, glob_match

SHARED_TITLE = "Shared & Unassigned"

# (id, name, subtitle, color, directory-name hints)
LAYER_HINTS: list[tuple[str, str, str, str, set[str]]] = [
    ("presentation", "Layer 1: Presentation & Entry Points", "UI, views, routes, controllers, CLI", "#3B82F6",
     {"ui", "views", "view", "pages", "page", "components", "component", "controllers", "controller", "routes",
      "route", "web", "frontend", "client", "cli", "templates", "screens", "widgets", "handlers", "api",
      "endpoints", "gui", "static", "cmd"}),
    ("application", "Layer 2: Application & Services", "Use cases, services, workers, orchestration", "#8B5CF6",
     {"services", "service", "application", "usecases", "use_cases", "workers", "worker", "tasks", "jobs",
      "commands", "managers", "workflows", "pipeline", "pipelines"}),
    ("domain", "Layer 3: Domain & Core Logic", "Business rules, models, pure engines, shared utilities", "#10B981",
     {"domain", "models", "model", "entities", "engine", "engines", "logic", "rules", "solver", "algorithms",
      "core", "lib", "utils", "helpers", "common", "shared", "types"}),
    ("persistence", "Layer 4: Data & Infrastructure", "Databases, repositories, storage, integrations", "#F59E0B",
     {"db", "database", "repositories", "repository", "repo", "infrastructure", "infra", "storage",
      "persistence", "migrations", "schema", "dao", "orm", "adapters", "integrations", "clients"}),
    ("tooling", "Layer 5: Tests & Tooling", "Tests, scripts and developer tooling", "#64748B",
     {"tests", "test", "spec", "specs", "__tests__", "e2e", "scripts", "tools", "docs", "examples"}),
]
OTHER_LAYER = ("other", "Modules", "Project modules", "#38BDF8")


WRAPPER_DIRS = {"src", "lib", "app", "source", "sources", "main", "pkg", "packages", "internal"}
ACRONYMS = {"api", "ui", "ux", "db", "ml", "ai", "cli", "sql", "io", "id", "http", "url", "sdk", "css", "html",
            "json", "xml", "orm", "rbac", "jwt", "rpc", "etl", "tls"}


def prettify(name: str) -> str:
    words = [w for w in re.split(r"[_\-\s]+", name) if w]
    return " ".join(w.upper() if w.lower() in ACRONYMS else (w.capitalize() if w.islower() else w)
                    for w in words) or name


def title_for(key: tuple[str, ...]) -> str:
    """Module title from a directory path, skipping generic wrapper names like ``src``."""
    if not key:
        return "Project Root"
    for part in reversed(key):
        if part.lower() not in WRAPPER_DIRS:
            return prettify(part)
    return prettify(key[-1])


def auto_modules(graph: CodeGraph, target: int = 8, max_modules: int = 36,
                 max_files: int = 40, include_tests: bool = False) -> list[dict[str, Any]]:
    """Group files by directory.

    Wrapper directories (``src/``, ``app/`` or any directory that holds a single sub-directory) are
    descended automatically; the largest group is split until there are ``target`` modules, and any
    directory exceeding ``max_files`` with subdirectories is recursively split.
    """
    rels = sorted(rel for rel, info in graph.files.items() if include_tests or info.get("role") != "test")
    if not rels:
        rels = sorted(graph.files)
    if not rels:
        return []
    dirs = {rel: Path(rel).parts[:-1] for rel in rels}

    def split(key: tuple[str, ...], files: list[str]) -> dict[tuple[str, ...], list[str]]:
        out: dict[tuple[str, ...], list[str]] = defaultdict(list)
        n = len(key)
        for f in files:
            d = dirs[f]
            out[d[: n + 1] if len(d) > n else key].append(f)
        return out

    groups: dict[tuple[str, ...], list[str]] = dict(split((), rels))

    def descend_wrappers() -> None:
        changed = True
        while changed:
            changed = False
            for key, files in list(groups.items()):
                parts = split(key, files)
                if len(parts) == 1 and next(iter(parts)) != key:
                    del groups[key]
                    groups.update(parts)
                    changed = True

    descend_wrappers()
    while len(groups) < target:
        candidates = [(len(f), k) for k, f in groups.items() if len(f) >= 4 and len(split(k, f)) > 1]
        if not candidates:
            break
        _, key = max(candidates)
        files = groups.pop(key)
        groups.update(split(key, files))
        descend_wrappers()

    # Threshold-based recursive split for large subdirectories (> max_files)
    while True:
        oversized = [(len(f), k) for k, f in groups.items() if len(f) > max_files and len(split(k, f)) > 1]
        if not oversized:
            break
        _, key = max(oversized)
        files = groups.pop(key)
        groups.update(split(key, files))
        descend_wrappers()

    modules = []
    for key, files in sorted(groups.items(), key=lambda kv: "/".join(kv[0])):
        modules.append({"id": slugify("/".join(key) or "root"), "title": title_for(key), "desc": "",
                        "dir": "/".join(key), "files": sorted(files)})
    return _merge_small(modules, max_modules=max_modules, max_files=max_files)


def _merge_small(modules: list[dict[str, Any]], max_modules: int = 36, max_files: int = 40) -> list[dict[str, Any]]:
    if len(modules) <= max_modules:
        return modules
    mods = list(modules)
    while len(mods) > max_modules:
        # 1. Prefer merging two sibling modules under the deepest common non-empty parent directory
        by_parent: dict[str, list[int]] = defaultdict(list)
        for idx, m in enumerate(mods):
            d = m.get("dir", "")
            if "/" in d:
                by_parent[d.rsplit("/", 1)[0]].append(idx)
        best_pair: tuple[int, int, str] | None = None
        best_rank: tuple[int, int] | None = None
        for parent, idxs in by_parent.items():
            if len(idxs) < 2:
                continue
            idxs_sorted = sorted(idxs, key=lambda i: len(mods[i]["files"]))
            i, j = idxs_sorted[0], idxs_sorted[1]
            combined = len(mods[i]["files"]) + len(mods[j]["files"])
            if combined <= max_files:
                rank = (-parent.count("/"), combined)
                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_pair = (i, j, parent)
        if best_pair is not None:
            i, j, parent = best_pair
            hi, lo = max(i, j), min(i, j)
            m_hi = mods.pop(hi)
            m_lo = mods.pop(lo)
            key = tuple(parent.split("/"))
            mods.append({
                "id": slugify(parent),
                "title": title_for(key),
                "desc": "",
                "dir": parent,
                "files": sorted(m_lo["files"] + m_hi["files"]),
            })
            continue

        # 2. Fallback: merge smallest two into a bounded Miscellaneous bucket (never exceeding max_files)
        mods.sort(key=lambda m: (len(m["files"]), m["id"]))
        if len(mods[0]["files"]) + len(mods[1]["files"]) > max_files:
            break
        a = mods.pop(0)
        b = mods.pop(0)
        mods.append({
            "id": "misc",
            "title": "Miscellaneous",
            "desc": "Small modules merged for readability",
            "dir": "",
            "files": sorted(a["files"] + b["files"]),
        })
    return sorted(mods, key=lambda m: m["id"])


def configured_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    """Modules declared in mindmap.config.json (a file may belong to several modules)."""
    eligible = sorted(rel for rel, info in graph.files.items() if cfg.include_tests or info.get("role") != "test")
    if not eligible:
        eligible = sorted(graph.files)
    modules: list[dict[str, Any]] = []
    claimed: set[str] = set()
    for spec in cfg.modules:
        excludes = spec.get("exclude", [])
        files = [
            rel for rel in eligible
            if glob_match(rel, spec["include"]) and not (excludes and glob_match(rel, excludes))
        ]
        claimed.update(files)
        modules.append({**spec, "desc": spec.get("desc", ""), "files": files})
    rest = [rel for rel in eligible if rel not in claimed]
    if rest:
        modules.append({"id": "shared", "title": SHARED_TITLE, "desc": "Files not claimed by any module",
                        "files": rest})
    return [m for m in modules if m["files"]]


def flat_mega_warnings(modules: list[dict[str, Any]], max_files: int = 40) -> list[str]:
    """Warn when an unsplit flat directory exceeds ``max_files``."""
    return [
        f"Module '{m['title']}' has {len(m['files'])} files (> {max_files}) with no subdirectories; "
        "consider splitting it in mindmap.config.json."
        for m in modules
        if len(m["files"]) > max_files
    ]


def unmatched_patterns(graph: CodeGraph, cfg: Config) -> list[str]:
    """Return warning messages for configured module include globs that matched zero files."""
    warnings: list[str] = []
    for spec in cfg.modules:
        for pat in spec.get("include", []):
            if not any(glob_match(rel, [pat]) for rel in graph.files):
                warnings.append(f"Module '{spec['title']}': pattern '{pat}' matched no files")
    return warnings


def build_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    modules = configured_modules(graph, cfg) if cfg.modules else auto_modules(
        graph, max_files=cfg.max_auto_module_files, include_tests=cfg.include_tests
    )
    used: Counter[str] = Counter()
    for i, mod in enumerate(modules, 1):  # unique ids + stable numbering
        used[mod["id"]] += 1
        if used[mod["id"]] > 1:
            mod["id"] = f'{mod["id"]}_{used[mod["id"]]}'
        mod["no"] = f"{i:02d}"
    return modules


def module_of_file(modules: list[dict[str, Any]]) -> dict[str, str]:
    """file -> id of the first module that contains it."""
    owner: dict[str, str] = {}
    for mod in modules:
        for rel in mod["files"]:
            owner.setdefault(rel, mod["id"])
    return owner


def detect_layer(module: dict[str, Any], cfg: Config) -> tuple[str, str, str, str]:
    """Return ``(id, name, subtitle, color)`` for the layer a module belongs to."""
    files = module["files"]
    if cfg.layers:
        best, best_score = None, 0.0
        for layer in cfg.layers:
            score = sum(glob_match(f, layer["match"]) for f in files) / max(1, len(files))
            if score > best_score:
                best, best_score = layer, score
        if best:
            return (best["id"], best["name"], best.get("subtitle", ""), best.get("color", "#38BDF8"))
        return OTHER_LAYER
    tokens: Counter[str] = Counter()
    for rel in files:
        tokens.update(p.lower() for p in Path(rel).parts[:-1])
    tokens.update(t.lower() for t in module["title"].replace("&", " ").split())
    best, best_score = None, 0
    for layer in LAYER_HINTS:
        score = sum(tokens[h] for h in layer[4])
        if score > best_score:
            best, best_score = layer, score
    return best[:4] if best else OTHER_LAYER


def module_edges(graph: CodeGraph, modules: list[dict[str, Any]]) -> dict[tuple[str, str], int]:
    """Aggregate file-level dependencies into ``(from_module, to_module) -> weight``."""
    owner = module_of_file(modules)
    agg: dict[tuple[str, str], int] = defaultdict(int)
    for (src, dst), n in graph.edges.items():
        a, b = owner.get(src), owner.get(dst)
        if a and b and a != b:
            agg[(a, b)] += n
    return dict(agg)


def resolve_scope(
    scope: str,
    graph: CodeGraph,
    all_modules: list[dict[str, Any]],
    cfg: Config,
) -> tuple[str, list[dict[str, Any]], set[str], str]:
    """Resolve a module slug or directory/glob into ``(scope_dir_name, scoped_modules, scoped_files, label)``."""
    raw = str(scope or "").strip()
    if not raw:
        raise ValueError("scope must not be empty")
    raw_lower = raw.lower()
    if not any(ch in raw for ch in "*?["):
        raw_slug = slugify(raw) if "/" not in raw else raw_lower
        for mod in all_modules:
            if mod["id"].lower() in (raw_lower, raw_slug):
                return mod["id"], [mod], set(mod["files"]), mod["title"]

    norm = raw.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    prefix = norm.rstrip("/")
    scoped_files = {
        rel for rel, info in graph.files.items()
        if (cfg.include_tests or info.get("role") != "test")
        and (rel == norm or rel.startswith(prefix + "/") or glob_match(rel, [norm]))
    }
    if not scoped_files:
        avail = ", ".join(m["id"] for m in all_modules[:12])
        raise ValueError(f"Scope '{scope}' matched no modules or files (available modules: {avail})")

    scoped_modules: list[dict[str, Any]] = []
    for mod in all_modules:
        kept = [f for f in mod["files"] if f in scoped_files]
        if kept:
            scoped_modules.append({**mod, "files": kept})
    if not scoped_modules:
        scoped_modules = [{
            "id": slugify(norm)[:32] or "slice",
            "no": "01",
            "title": norm,
            "desc": "",
            "dir": prefix,
            "files": sorted(scoped_files),
            "rules": [],
        }]
    digest = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:8]
    slug_part = slugify(norm)[:32] or "slice"
    return f"glob_{slug_part}_{digest}", scoped_modules, scoped_files, norm


def plural(n: int, one: str, many: str) -> str:
    """``plural(1, 'file', 'files')`` -> ``'1 file'``."""
    return f"{n} {one if n == 1 else many}"
