"""``callees`` and multi-hop ``trace`` queries."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from ._base import (
    _clamp_depth,
    _did_you_mean,
    _find_definitions_with_match,
    _format_did_you_mean,
    _resolve_file_matches,
    _stale_note,
    _symbol_id,
)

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

    defs, match_type = _find_definitions_with_match(files, target)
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
            return {
                "kind": "callees",
                "target": target,
                "found": False,
                "match": "none",
                "did_you_mean": _did_you_mean(files, target),
                "depth": d,
                "edges": [],
                "stale": bool(data.get("_stale")),
            }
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
        "match": match_type if defs else "file",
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


def format_callees_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
    if not res.get("found"):
        hint = _format_did_you_mean(res.get("did_you_mean") or [], res["target"], lang=lang)
        return f"No symbol or file matching '{res['target']}' found.{hint}{stale}"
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

    defs, match_type = _find_definitions_with_match(files, target)
    if not defs and target not in callers_map and target not in callers_by_id:
        return {
            "kind": "trace",
            "target": target,
            "found": False,
            "match": "none",
            "did_you_mean": _did_you_mean(files, target),
            "depth": d,
            "edges": [],
            "stale": bool(data.get("_stale")),
        }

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
        "match": match_type if defs else "name-only",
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


def format_trace_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
    if not res.get("found"):
        hint = _format_did_you_mean(res.get("did_you_mean") or [], res["target"], lang=lang)
        return f"No symbol matching '{res['target']}' found.{hint}{stale}"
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
