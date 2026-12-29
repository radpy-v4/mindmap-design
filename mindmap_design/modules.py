"""Group scanned files into modules and map modules to architectural layers."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .config import CONFIG_NAMES, Config, load_config, slugify
from .scanner import CodeGraph, glob_match, is_test_file, match_route_url

SHARED_TITLE = "Shared & Unassigned"

MODULE_TEXT = {
    "en": {
        "root": "Project Root",
        "shared": "Shared & Unassigned",
        "shared_desc": "Files not claimed by any module",
        "misc": "Miscellaneous",
        "misc_desc": "Small modules merged for readability",
    },
    "tr": {
        "root": "Proje Kökü",
        "shared": "Paylaşılan & Atanmamış",
        "shared_desc": "Hiçbir modüle atanmamış dosyalar",
        "misc": "Çeşitli",
        "misc_desc": "Okunabilirlik için birleştirilen küçük modüller",
    },
}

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
LAYER_TEXT_TR: dict[str, tuple[str, str]] = {
    "presentation": ("Katman 1: Sunum & Giriş Noktaları", "UI, görünümler, rotalar, denetleyiciler, CLI"),
    "application": ("Katman 2: Uygulama & Servisler", "Kullanım senaryoları, servisler, çalışanlar, orkestrasyon"),
    "domain": ("Katman 3: Alan & Çekirdek Mantık", "İş kuralları, modeller, saf motorlar, ortak yardımcılar"),
    "persistence": ("Katman 4: Veri & Altyapı", "Veritabanları, depolar, depolama, entegrasyonlar"),
    "tooling": ("Katman 5: Testler & Araçlar", "Testler, betikler ve geliştirici araçları"),
    "other": ("Modüller", "Proje modülleri"),
}
OTHER_LAYER = ("other", "Modules", "Project modules", "#38BDF8")


WRAPPER_DIRS = {"src", "lib", "app", "source", "sources", "main", "pkg", "packages", "internal"}
ACRONYMS = {"api", "ui", "ux", "db", "ml", "ai", "cli", "sql", "io", "id", "http", "url", "sdk", "css", "html",
            "json", "xml", "orm", "rbac", "jwt", "rpc", "etl", "tls"}


def prettify(name: str) -> str:
    words = [w for w in re.split(r"[_\-\s]+", name) if w]
    return " ".join(w.upper() if w.lower() in ACRONYMS else (w.capitalize() if w.islower() else w)
                    for w in words) or name


def title_for(key: tuple[str, ...], lang: str = "en") -> str:
    """Module title from a directory path, skipping generic wrapper names like ``src``."""
    mt = MODULE_TEXT.get(lang, MODULE_TEXT["en"])
    if not key:
        return mt["root"]
    for part in reversed(key):
        if part.lower() not in WRAPPER_DIRS:
            return prettify(part)
    return prettify(key[-1])


def _disambiguate_module_titles(modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Prepend parent path segments when multiple auto-modules share the same title."""
    counts = Counter(m["title"] for m in modules)
    dups = {t for t, c in counts.items() if c > 1}
    if not dups:
        return modules

    # Track how many parent prefixes each duplicate module uses
    prefixes: dict[int, list[str]] = {}
    candidates: dict[int, list[str]] = {}
    for idx, m in enumerate(modules):
        if m["title"] not in dups:
            continue
        dir_parts = [p for p in Path(m.get("dir") or "").parts if p]
        if len(dir_parts) <= 1:
            prefixes[idx] = []
            candidates[idx] = []
            continue
        # Walk parents from closest to root, skipping wrapper dirs first, then including them if needed
        parents_non_wrap = [p for p in reversed(dir_parts[:-1]) if p.lower() not in WRAPPER_DIRS]
        parents_wrap = [p for p in reversed(dir_parts[:-1]) if p.lower() in WRAPPER_DIRS]
        candidates[idx] = parents_non_wrap + parents_wrap
        prefixes[idx] = []

    # First pass: add one non-wrapper parent for every duplicate that has one
    for idx in list(prefixes):
        if candidates[idx]:
            prefixes[idx].append(prettify(candidates[idx].pop(0)))

    def current_title(idx: int) -> str:
        base = modules[idx]["title"]
        pref = prefixes.get(idx)
        return " / ".join([*reversed(pref), base]) if pref else base

    # Keep prepending while any title still collides and parents remain
    while True:
        cur_titles = Counter(
            current_title(i) if i in prefixes else m["title"]
            for i, m in enumerate(modules)
        )
        still_dup = [i for i in prefixes if cur_titles[current_title(i)] > 1 and candidates[i]]
        if not still_dup:
            break
        for idx in still_dup:
            prefixes[idx].append(prettify(candidates[idx].pop(0)))

    for idx in prefixes:
        modules[idx]["title"] = current_title(idx)
    return modules


def auto_modules(graph: CodeGraph, target: int = 8, max_modules: int = 36,
                 max_files: int = 40, include_tests: bool = False, lang: str = "en") -> list[dict[str, Any]]:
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
        modules.append({"id": slugify("/".join(key) or "root"), "title": title_for(key, lang=lang), "desc": "",
                        "dir": "/".join(key), "files": sorted(files)})
    merged = _merge_small(modules, max_modules=max_modules, max_files=max_files, lang=lang)
    return _disambiguate_module_titles(merged)


def _merge_small(modules: list[dict[str, Any]], max_modules: int = 36, max_files: int = 40, lang: str = "en") -> list[dict[str, Any]]:
    if len(modules) <= max_modules:
        return modules
    mt = MODULE_TEXT.get(lang, MODULE_TEXT["en"])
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
                "title": title_for(key, lang=lang),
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
            "title": mt["misc"],
            "desc": mt["misc_desc"],
            "dir": "",
            "files": sorted(a["files"] + b["files"]),
        })
    return sorted(mods, key=lambda m: m["id"])


def configured_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    """Modules declared in mindmap.config.json (a file may belong to several modules)."""
    mt = MODULE_TEXT.get(getattr(cfg, "lang", "en"), MODULE_TEXT["en"])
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
        modules.append({"id": "shared", "title": mt["shared"], "desc": mt["shared_desc"],
                        "files": rest})
    return [m for m in modules if m["files"]]


_FLAT_ASSET_DIRS = frozenset({"migrations", "versions", "icons", "solidicons"})


def flat_mega_warnings(modules: list[dict[str, Any]], max_files: int = 40) -> list[str]:
    """Warn when unsplit flat non-asset directories exceed ``max_files`` (capped at 5)."""
    flagged: list[dict[str, Any]] = []
    for m in modules:
        if len(m["files"]) <= max_files:
            continue
        dir_parts = {p.lower() for p in Path(str(m.get("dir") or "")).parts}
        if dir_parts & _FLAT_ASSET_DIRS:
            continue
        flagged.append(m)
    flagged.sort(key=lambda m: (-len(m["files"]), str(m.get("title") or "")))
    out = [
        f"Module '{m['title']}' has {len(m['files'])} files (> {max_files}) with no subdirectories; "
        "consider splitting it in mindmap.config.json."
        for m in flagged[:5]
    ]
    if len(flagged) > 5:
        out.append(f"... (+{len(flagged) - 5} more flat modules > {max_files} files)")
    return out


def unmatched_patterns(graph: CodeGraph, cfg: Config) -> list[str]:
    """Return warning messages for configured module include globs that matched zero files."""
    warnings: list[str] = []
    for spec in cfg.modules:
        for pat in spec.get("include", []):
            if not any(glob_match(rel, [pat]) for rel in graph.files):
                warnings.append(f"Module '{spec['title']}': pattern '{pat}' matched no files")
    return warnings


def build_modules(graph: CodeGraph, cfg: Config) -> list[dict[str, Any]]:
    lang = getattr(cfg, "lang", "en")
    modules = configured_modules(graph, cfg) if cfg.modules else auto_modules(
        graph, max_files=cfg.max_auto_module_files, include_tests=cfg.include_tests, lang=lang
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
    lang = getattr(cfg, "lang", "en")
    tr_layers = LAYER_TEXT_TR if lang == "tr" else {}

    def _loc(lid: str, name: str, sub: str, color: str) -> tuple[str, str, str, str]:
        if lid in tr_layers:
            tr_name, tr_sub = tr_layers[lid]
            return (lid, tr_name, tr_sub, color)
        return (lid, name, sub, color)

    explicit = str(module.get("layer") or "").strip().lower()
    if explicit:
        for layer in cfg.layers:
            if layer["id"].lower() == explicit or slugify(str(layer.get("name", ""))) == explicit:
                return (layer["id"], layer["name"], layer.get("subtitle", ""), layer.get("color", "#38BDF8"))
        for lh in LAYER_HINTS:
            if lh[0] == explicit:
                return _loc(*lh[:4])
        if explicit == "other":
            return _loc(*OTHER_LAYER)

    files = module["files"]
    if cfg.layers:
        best, best_score = None, 0.0
        for layer in cfg.layers:
            score = sum(glob_match(f, layer["match"]) for f in files) / max(1, len(files))
            if score > best_score:
                best, best_score = layer, score
        if best:
            return (best["id"], best["name"], best.get("subtitle", ""), best.get("color", "#38BDF8"))
        return _loc(*OTHER_LAYER)
    tokens: Counter[str] = Counter()
    for rel in files:
        tokens.update(p.lower() for p in Path(rel).parts[:-1])
    tokens.update(t.lower() for t in module["title"].replace("&", " ").split())
    best, best_score = None, 0
    for layer in LAYER_HINTS:
        score = sum(tokens[h] for h in layer[4])
        if score > best_score:
            best, best_score = layer, score
    return _loc(*best[:4]) if best else _loc(*OTHER_LAYER)


def module_edges(graph: CodeGraph, modules: list[dict[str, Any]]) -> dict[tuple[str, str], int]:
    """Aggregate file-level dependencies into ``(from_module, to_module) -> weight``."""
    owner = module_of_file(modules)
    agg: dict[tuple[str, str], int] = defaultdict(int)
    for (src, dst), n in graph.edges.items():
        a, b = owner.get(src), owner.get(dst)
        if a and b and a != b:
            agg[(a, b)] += n
    return dict(agg)


def check_arch_rules(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
    cfg: Config,
    *,
    active_files: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Check ``forbid_deps`` and ``allowed_deps`` rules at module and layer levels with file:line evidence."""
    if not cfg.forbid_deps and not cfg.allowed_deps:
        return []
    owner = module_of_file(modules)
    mod_ids = {m["id"] for m in modules}
    layer_by_mod = {m["id"]: detect_layer(m, cfg)[0] for m in modules}
    violations: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str, str, int]] = set()

    def add_violation(rule: str, from_id: str, to_id: str, src: str, dst: str, line: int) -> None:
        key = (rule, from_id, to_id, src, dst, line)
        if key not in seen:
            seen.add(key)
            violations.append({
                "rule": rule,
                "from_id": from_id,
                "to_id": to_id,
                "src_file": src,
                "dst_file": dst,
                "line": line,
            })

    for (src, dst) in sorted(graph.edges):
        if active_files is not None and src not in active_files:
            continue
        src_mod = owner.get(src)
        dst_mod = owner.get(dst)
        if not src_mod or not dst_mod:
            continue
        src_layer = layer_by_mod.get(src_mod, "")
        dst_layer = layer_by_mod.get(dst_mod, "")
        line = int(graph.edge_lines.get((src, dst), 1))

        if src_mod != dst_mod:
            if dst_mod in cfg.forbid_deps.get(src_mod, ()):
                add_violation("forbid_deps", src_mod, dst_mod, src, dst, line)
            if src_mod in cfg.allowed_deps and dst_mod not in cfg.allowed_deps[src_mod]:
                add_violation("allowed_deps", src_mod, dst_mod, src, dst, line)
        if src_layer and dst_layer and src_layer != dst_layer:
            if src_layer not in mod_ids and dst_layer in cfg.forbid_deps.get(src_layer, ()):
                add_violation("forbid_deps", src_layer, dst_layer, src, dst, line)
            if src_layer not in mod_ids and src_layer in cfg.allowed_deps and dst_layer not in cfg.allowed_deps[src_layer]:
                add_violation("allowed_deps", src_layer, dst_layer, src, dst, line)

    violations.sort(key=lambda v: (v["rule"], v["from_id"], v["to_id"], v["src_file"], v["line"], v["dst_file"]))
    return violations


def build_bridge_edges(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Build cross-stack ``shared_table`` (DDL-verified) and observational ``api_call`` module bridges."""
    owner = module_of_file(modules)
    ddl_tables = {t.lower() for t in graph.table_schemas} if graph.table_schemas else {t.lower() for t in graph.known_tables}

    # 1. Shared DDL-verified SQL tables across distinct modules
    mod_tables: dict[str, set[str]] = defaultdict(set)
    for rel, info in graph.files.items():
        mod_id = owner.get(rel)
        if not mod_id:
            continue
        for tbl in info.get("tables") or []:
            tl = str(tbl).lower()
            if not ddl_tables or tl in ddl_tables:
                mod_tables[mod_id].add(str(tbl))

    shared_table_bridges: list[dict[str, Any]] = []
    mod_ids = sorted(mod_tables)
    for i, m1 in enumerate(mod_ids):
        for m2 in mod_ids[i + 1:]:
            common = sorted(mod_tables[m1] & mod_tables[m2])
            if common:
                shared_table_bridges.append({
                    "from": f"mod_{m1}",
                    "to": f"mod_{m2}",
                    "kind": "shared_table",
                    "tables": common,
                    "count": len(common),
                })

    # 2. Observational HTTP/REST API bridges (zero false 404 alarms)
    backend_routes: list[tuple[str, str, str]] = []
    client_calls: list[tuple[str, dict[str, Any]]] = []
    for rel, info in graph.files.items():
        mod_id = owner.get(rel)
        if not mod_id:
            continue
        for r in info.get("routes") or []:
            backend_routes.append((mod_id, rel, str(r.get("route") or "")))
        for ac in info.get("api_calls") or []:
            client_calls.append((mod_id, ac))

    api_pair_hits: dict[tuple[str, str], dict[str, Any]] = {}
    for c_mod, ac in client_calls:
        c_url = str(ac.get("url") or "")
        c_method = str(ac.get("method") or "")
        for b_mod, _, b_route in backend_routes:
            if c_mod == b_mod:
                continue
            conf = match_route_url(b_route, c_url, c_method)
            if conf:
                bucket = api_pair_hits.setdefault((c_mod, b_mod), {"endpoints": set(), "has_exact": False})
                bucket["endpoints"].add(b_route)
                if conf == "exact":
                    bucket["has_exact"] = True

    api_bridges: list[dict[str, Any]] = []
    for (c_mod, b_mod), hit in sorted(api_pair_hits.items()):
        eps = sorted(hit["endpoints"])
        api_bridges.append({
            "from": f"mod_{c_mod}",
            "to": f"mod_{b_mod}",
            "kind": "api_call",
            "endpoints": eps,
            "confidence": "exact" if hit["has_exact"] else "prefix",
            "count": len(eps),
        })

    return {"shared_table": shared_table_bridges, "api_call": api_bridges}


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
        if (getattr(cfg, "include_tests", False) or info.get("role") != "test")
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


# --------------------------------------------------------------------------- circular deps & arch diff


def _canonical_cycle_order(comp: list[str], adj: dict[str, list[str]]) -> list[str]:
    """Order an SCC deterministically starting from its lexicographically smallest node."""
    comp_set = set(comp)
    start = min(comp_set)
    ordered = [start]
    seen = {start}
    cur = start
    while len(ordered) < len(comp_set):
        nxt = next((nb for nb in adj.get(cur, []) if nb in comp_set and nb not in seen), None)
        if nxt is None:
            nxt = min(comp_set - seen)
        ordered.append(nxt)
        seen.add(nxt)
        cur = nxt
    return ordered


def find_scc_cycles(edges: Iterable[tuple[str, str]]) -> list[list[str]]:
    """Pure-Python iterative Tarjan SCC returning deterministic dependency cycles."""
    adj_sets: dict[str, set[str]] = defaultdict(set)
    nodes: set[str] = set()
    self_loops: set[str] = set()
    for src, dst in edges:
        if not src or not dst:
            continue
        nodes.add(src)
        nodes.add(dst)
        if src == dst:
            self_loops.add(src)
        else:
            adj_sets[src].add(dst)

    adj: dict[str, list[str]] = {n: sorted(adj_sets.get(n, ())) for n in sorted(nodes)}
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    tarjan_stack: list[str] = []
    cycles: list[list[str]] = []

    for root in sorted(nodes):
        if root in indices:
            continue
        call_stack: list[tuple[str, int]] = [(root, 0)]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        tarjan_stack.append(root)
        on_stack.add(root)

        while call_stack:
            v, nb_idx = call_stack[-1]
            neighbors = adj[v]
            if nb_idx < len(neighbors):
                call_stack[-1] = (v, nb_idx + 1)
                w = neighbors[nb_idx]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    tarjan_stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, 0))
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[v])
                if lowlink[v] == indices[v]:
                    comp: list[str] = []
                    while True:
                        w = tarjan_stack.pop()
                        on_stack.discard(w)
                        comp.append(w)
                        if w == v:
                            break
                    if len(comp) > 1 or (len(comp) == 1 and comp[0] in self_loops):
                        cycles.append(_canonical_cycle_order(comp, adj))

    cycles.sort(key=lambda c: (-len(c), c[0], c))
    return cycles


def _bucket_for_path(rel: str) -> str:
    parts = Path(rel).parts
    if len(parts) <= 1:
        return "(root)"
    if len(parts) >= 3 and parts[0] in ("src", "app", "packages", "libs", "services", "modules"):
        return f"{parts[0]}/{parts[1]}"
    return parts[0]


def detect_cycles(
    graph: CodeGraph | dict[str, Any],
    modules: list[dict[str, Any]] | None = None,
    *,
    active_files: set[str] | None = None,
    include_tests: bool = False,
) -> dict[str, list[list[str]]]:
    """Detect deterministic file-level and module-level import cycles via Tarjan SCC."""
    files_map = graph.files if isinstance(graph, CodeGraph) else (graph.get("files") or {})
    allowed = {
        rel for rel, info in files_map.items()
        if (include_tests or (info.get("role", "code") != "test" and not is_test_file(rel)))
        and (active_files is None or rel in active_files)
    }
    raw_edges = list(graph.edges.keys()) if isinstance(graph, CodeGraph) else [
        (e[0], e[1]) for e in (graph.get("edges") or []) if len(e) >= 2
    ]
    file_pairs = [(a, b) for a, b in raw_edges if a in allowed and b in allowed]
    file_cycles = find_scc_cycles(file_pairs)

    if isinstance(graph, CodeGraph) and modules is not None:
        mod_pairs = list(module_edges(graph, modules).keys())
    else:
        owner = (
            module_of_file(modules) if modules is not None
            else {rel: _bucket_for_path(rel) for rel in allowed}
        )
        mod_pairs_set = {
            (owner[a], owner[b]) for a, b in file_pairs
            if a in owner and b in owner and owner[a] != owner[b]
        }
        mod_pairs = sorted(mod_pairs_set)
    module_cycles = find_scc_cycles(mod_pairs)
    return {"file_cycles": file_cycles, "module_cycles": module_cycles}


def _resolve_snapshot_paths(path: str | Path) -> tuple[Path, Path | None]:
    p = Path(path).resolve()
    if p.is_dir():
        graph_p = p / "code_graph.json"
        findings_p = p / "static_findings.json"
    else:
        graph_p = p
        findings_p = p.with_name("static_findings.json")
    if not graph_p.is_file():
        raise FileNotFoundError(f"code_graph.json not found at {graph_p}")
    return graph_p, (findings_p if findings_p.is_file() else None)


def snapshot_arch_metrics(path: str | Path) -> dict[str, Any]:
    """Load a build snapshot (dir or ``code_graph.json``) and compute architectural health metrics."""
    graph_p, findings_p = _resolve_snapshot_paths(path)
    data = json.loads(graph_p.read_text(encoding="utf-8"))
    files = data.get("files") or {}
    code_files = {
        rel for rel, info in files.items()
        if isinstance(info, dict) and info.get("role", "code") != "test" and not is_test_file(rel)
    }
    test_count = len(files) - len(code_files)
    symbols = sum(len(info.get("symbols") or []) for info in files.values() if isinstance(info, dict))
    edges = [e for e in (data.get("edges") or []) if len(e) >= 2 and e[0] in code_files and e[1] in code_files]

    raw_root = str(data.get("root") or "")
    cfg_root: Path | None = None
    for cand in (Path(raw_root) if raw_root else None, graph_p.parent.parent, Path.cwd()):
        if (
            cand is not None
            and cand.is_dir()
            and (not raw_root or cand.name == raw_root)
            and any((cand / n).is_file() for n in CONFIG_NAMES)
        ):
            cfg_root = cand
            break
    if cfg_root is None and raw_root and Path(raw_root).is_dir():
        cfg_root = Path(raw_root)
    cfg = load_config(cfg_root) if cfg_root is not None else Config(root=Path(raw_root or "."))
    gview = CodeGraph(cfg)
    gview.files = files
    gview.edges = {
        (e[0], e[1]): (int(e[2]) if len(e) > 2 else 1)
        for e in (data.get("edges") or [])
        if len(e) >= 2
    }
    modules = build_modules(gview, cfg)

    owner = module_of_file(modules)
    mod_edges_set = {
        (owner[a], owner[b]) for a, b, *_ in edges
        if a in owner and b in owner and owner[a] != owner[b]
    }
    cycles = detect_cycles(data, modules=modules, active_files=code_files)

    sf_total: int | None = None
    bug_risk: int | None = None
    high_cc: int | None = None
    if findings_p is not None:
        sf_data = json.loads(findings_p.read_text(encoding="utf-8"))
        flist = sf_data.get("findings") or []
        sf_total = len(flist)
        bug_risk = sum(1 for f in flist if f.get("code") not in ("DEEP_NESTING", "HIGH_COMPLEXITY"))
        high_cc = sum(1 for f in flist if f.get("code") == "HIGH_COMPLEXITY")

    return {
        "path": str(graph_p),
        "root": str(data.get("root") or "Project"),
        "code_files": len(code_files),
        "test_files": test_count,
        "symbols": symbols,
        "file_edges": len(edges),
        "module_edges": len(mod_edges_set),
        "file_cycles": cycles["file_cycles"],
        "module_cycles": cycles["module_cycles"],
        "file_cycle_count": len(cycles["file_cycles"]),
        "module_cycle_count": len(cycles["module_cycles"]),
        "static_findings_total": sf_total,
        "bug_risk_findings": bug_risk,
        "high_cc_functions": high_cc,
    }


def _cycle_diff(before_cycles: list[list[str]], after_cycles: list[list[str]]) -> tuple[list[list[str]], list[list[str]]]:
    b_map = {frozenset(c): c for c in before_cycles}
    a_map = {frozenset(c): c for c in after_cycles}
    added = [a_map[k] for k in a_map if k not in b_map]
    resolved = [b_map[k] for k in b_map if k not in a_map]
    added.sort(key=lambda c: (-len(c), c[0], c))
    resolved.sort(key=lambda c: (-len(c), c[0], c))
    return added, resolved


def diff_arch_snapshots(before: str | Path, after: str | Path) -> dict[str, Any]:
    """Compare architectural health metrics and SCC cycles between two snapshots."""
    b = snapshot_arch_metrics(before)
    a = snapshot_arch_metrics(after)

    def delta(key: str) -> int | None:
        bv, av = b.get(key), a.get(key)
        return (av - bv) if (isinstance(bv, int) and isinstance(av, int)) else None

    deltas = {
        "code_files": delta("code_files"),
        "symbols": delta("symbols"),
        "file_edges": delta("file_edges"),
        "module_edges": delta("module_edges"),
        "file_cycle_count": delta("file_cycle_count"),
        "module_cycle_count": delta("module_cycle_count"),
        "static_findings_total": delta("static_findings_total"),
        "bug_risk_findings": delta("bug_risk_findings"),
        "high_cc_functions": delta("high_cc_functions"),
    }
    new_file_cycles, resolved_file_cycles = _cycle_diff(b["file_cycles"], a["file_cycles"])
    new_mod_cycles, resolved_mod_cycles = _cycle_diff(b["module_cycles"], a["module_cycles"])
    has_regression = bool(
        (deltas["file_cycle_count"] or 0) > 0
        or (deltas["module_cycle_count"] or 0) > 0
        or (deltas["bug_risk_findings"] or 0) > 0
        or (deltas["high_cc_functions"] or 0) > 0
    )
    return {
        "before": b,
        "after": a,
        "deltas": deltas,
        "new_file_cycles": new_file_cycles,
        "resolved_file_cycles": resolved_file_cycles,
        "new_module_cycles": new_mod_cycles,
        "resolved_module_cycles": resolved_mod_cycles,
        "has_regression": has_regression,
    }


def _fmt_delta(val: int | None) -> str:
    if val is None:
        return "n/a"
    return f"+{val}" if val > 0 else str(val)


def _fmt_cycle(cycle: list[str]) -> str:
    return " -> ".join([*cycle, cycle[0]])


def format_diff_arch(diff: dict[str, Any], lang: str = "en") -> str:
    """Format an architectural health diff into EN/TR plain text."""
    b, a, d = diff["before"], diff["after"], diff["deltas"]
    is_tr = lang == "tr"
    status = ("GERİLEME" if is_tr else "REGRESSION") if diff["has_regression"] else ("TEMİZ" if is_tr else "CLEAN")
    lines = [
        f"{'Mimari Sağlık Karşılaştırması' if is_tr else 'Architecture Health Diff'} [{status}]",
        f"  {'Önce' if is_tr else 'Before'}: {b['path']}",
        f"  {'Sonra' if is_tr else 'After'} : {a['path']}",
        "",
        f"  {'Kod dosyası' if is_tr else 'Code files'}          : {b['code_files']} -> {a['code_files']} ({_fmt_delta(d['code_files'])})",
        f"  {'Semboller' if is_tr else 'Symbols'}             : {b['symbols']} -> {a['symbols']} ({_fmt_delta(d['symbols'])})",
        f"  {'Dosya kenarı' if is_tr else 'File edges'}          : {b['file_edges']} -> {a['file_edges']} ({_fmt_delta(d['file_edges'])})",
        f"  {'Modül kenarı' if is_tr else 'Module edges'}        : {b['module_edges']} -> {a['module_edges']} ({_fmt_delta(d['module_edges'])})",
        f"  {'Dosya döngüsü' if is_tr else 'File cycles'}         : {b['file_cycle_count']} -> {a['file_cycle_count']} ({_fmt_delta(d['file_cycle_count'])})",
        f"  {'Modül döngüsü' if is_tr else 'Module cycles'}       : {b['module_cycle_count']} -> {a['module_cycle_count']} ({_fmt_delta(d['module_cycle_count'])})",
    ]
    if d["static_findings_total"] is not None:
        lines.extend([
            f"  {'Statik bulgu' if is_tr else 'Static findings'}     : {b['static_findings_total']} -> {a['static_findings_total']} ({_fmt_delta(d['static_findings_total'])})",
            f"  {'Hata riski adayı' if is_tr else 'Bug-risk flags'}      : {b['bug_risk_findings']} -> {a['bug_risk_findings']} ({_fmt_delta(d['bug_risk_findings'])})",
            f"  {'Yüksek KK (CC>=10)' if is_tr else 'High CC (>=10)'}      : {b['high_cc_functions']} -> {a['high_cc_functions']} ({_fmt_delta(d['high_cc_functions'])})",
        ])
    for label_en, label_tr, key in (
        ("New module cycles", "Yeni modül döngüleri", "new_module_cycles"),
        ("Resolved module cycles", "Çözülen modül döngüleri", "resolved_module_cycles"),
        ("New file cycles", "Yeni dosya döngüleri", "new_file_cycles"),
        ("Resolved file cycles", "Çözülen dosya döngüleri", "resolved_file_cycles"),
    ):
        items = diff.get(key) or []
        if items:
            lines.append(f"\n{label_tr if is_tr else label_en} ({len(items)}):")
            for cyc in items[:15]:
                lines.append(f"  - {_fmt_cycle(cyc)}")
    return "\n".join(lines)
