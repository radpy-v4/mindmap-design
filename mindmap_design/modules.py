"""Group scanned files into modules and map modules to architectural layers."""

from __future__ import annotations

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


def auto_modules(graph: CodeGraph, target: int = 8, max_modules: int = 36) -> list[dict[str, Any]]:
    """Group files by directory.

    Wrapper directories (``src/``, ``app/`` or any directory that holds a single sub-directory) are
    descended automatically; the largest group is then split until there are ``target`` modules.
    """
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

    modules = []
    for key, files in sorted(groups.items(), key=lambda kv: "/".join(kv[0])):
        modules.append({"id": slugify("/".join(key) or "root"), "title": title_for(key), "desc": "",
                        "dir": "/".join(key), "files": sorted(files)})
    return _merge_small(modules, max_modules)


def _merge_small(modules: list[dict[str, Any]], max_modules: int = 36) -> list[dict[str, Any]]:
    if len(modules) <= max_modules:
        return modules
    modules = sorted(modules, key=lambda m: -len(m["files"]))
    keep, rest = modules[: max_modules - 1], modules[max_modules - 1:]
    keep.append({"id": "misc", "title": "Miscellaneous", "desc": "Small modules merged for readability",
                 "dir": "", "files": sorted(f for m in rest for f in m["files"])})
    return sorted(keep, key=lambda m: m["id"])


def configured_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    """Modules declared in mindmap.config.json (a file may belong to several modules)."""
    modules: list[dict[str, Any]] = []
    claimed: set[str] = set()
    for spec in cfg.modules:
        excludes = spec.get("exclude", [])
        files = sorted(
            rel for rel in graph.files
            if glob_match(rel, spec["include"]) and not (excludes and glob_match(rel, excludes))
        )
        claimed.update(files)
        modules.append({**spec, "desc": spec.get("desc", ""), "files": files})
    rest = sorted(rel for rel in graph.files if rel not in claimed)
    if rest:
        modules.append({"id": "shared", "title": SHARED_TITLE, "desc": "Files not claimed by any module",
                        "files": rest})
    return [m for m in modules if m["files"]]


def unmatched_patterns(graph: CodeGraph, cfg: Config) -> list[str]:
    """Return warning messages for configured module include globs that matched zero files."""
    warnings: list[str] = []
    for spec in cfg.modules:
        for pat in spec.get("include", []):
            if not any(glob_match(rel, [pat]) for rel in graph.files):
                warnings.append(f"Module '{spec['title']}': pattern '{pat}' matched no files")
    return warnings


def build_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    modules = configured_modules(graph, cfg) if cfg.modules else auto_modules(graph)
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


def plural(n: int, one: str, many: str) -> str:
    """``plural(1, 'file', 'files')`` -> ``'1 file'``."""
    return f"{n} {one if n == 1 else many}"
