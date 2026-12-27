"""``tests_for`` and ``subclasses`` queries."""

from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path, PurePosixPath
from typing import Any

from ..scanner import is_test_file
from ._base import (
    _did_you_mean,
    _find_definitions,
    _format_did_you_mean,
    _resolve_file_matches,
    _stale_note,
    _symbol_id,
)

# --------------------------------------------------------------------------- tests_for & subclasses


_BARREL_NAMES = frozenset({
    "__init__.py", "index.ts", "index.tsx", "index.js", "index.jsx", "index.mjs", "index.cjs",
})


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
            "match": "none",
            "did_you_mean": _did_you_mean(files, target),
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

    edge_pairs = {(src, dst) for src, dst, _w in edges}
    barrel_targets: dict[str, str] = {}
    for tf in target_files:
        p = PurePosixPath(tf)
        if p.name in _BARREL_NAMES:
            continue
        parent = p.parent
        for bname in _BARREL_NAMES:
            barrel = bname if parent == PurePosixPath(".") else f"{parent.as_posix()}/{bname}"
            if barrel in files and (barrel, tf) in edge_pairs:
                barrel_targets.setdefault(barrel, tf)

    for src, dst, _w in edges:
        if src in test_set:
            if dst in target_files:
                record(src, "import", 1, f"imports {dst}")
            elif dst in barrel_targets:
                record(src, "re-export", 2, f"imports {dst} -> {barrel_targets[dst]}")

    for name in target_names:
        for c in callers_map.get(name, []):
            if c["file"] in test_set:
                record(c["file"], "name-only", 3, f"calls {name} @ L{c['line']}")

    if not hits:
        stems = {Path(tf).stem for tf in target_files if Path(tf).stem != "__init__"}
        for tf in test_files:
            for st in stems:
                if _naming_matches_test(tf, st):
                    record(tf, "naming", 4, f"matches filename '{st}'")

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


def format_tests_for_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
    if not res.get("found"):
        hint = _format_did_you_mean(res.get("did_you_mean") or [], res["target"], lang=lang)
        return f"No source file or symbol matching '{res['target']}' found.{hint}{stale}"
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


def format_subclasses_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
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
