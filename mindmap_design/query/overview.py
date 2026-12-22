"""``overview`` query: repo summary, hubs, entry points, external deps, call precision."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from ..scanner import is_test_file
from ._base import _ENTRY_BASENAMES, _STDLIB_MODULES, _symbol_id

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
    amb_c = int(raw_stats.get("ambiguous_calls") or 0)
    ext_c = int(raw_stats.get("external_calls") or 0)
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
            "ambiguous_calls": amb_c,
            "external_calls": ext_c,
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
            f"{st['name_only_calls']} name-only, {st.get('ambiguous_calls', 0)} ambiguous (hidden), "
            f"{st.get('external_calls', 0)} external/builtin, {st['unresolved_calls']} unresolved | "
            f"unparsed={len(st.get('unparsed_files') or [])}, truncated_callers={st.get('truncated_callers', 0)}"
        )
    if any(x["lang"] != "python" for x in langs):
        lines.append("Precision note: Python uses AST analysis; JS/TS and other languages use regex/best-effort.")
    return "\n".join(lines) + stale
