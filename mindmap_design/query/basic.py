"""``callers``, ``deps`` and ``file`` queries."""

from __future__ import annotations

from typing import Any

from ._base import (
    _did_you_mean,
    _find_definitions_with_match,
    _format_did_you_mean,
    _resolve_file_matches,
    _stale_note,
    _symbol_id,
)

# --------------------------------------------------------------------------- callers / deps / file


def query_callers(data: dict[str, Any], symbol: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    callers_map = data.get("callers", {})
    callers_by_id = data.get("callers_by_id") or {}
    trunc = data.get("truncated") or {}
    trunc_callers = trunc.get("callers", {})
    trunc_by_id = trunc.get("callers_by_id") or {}
    ambiguous_map = data.get("ambiguous_callers") or {}
    defs, match_type = _find_definitions_with_match(files, symbol)
    lim = max(1, limit)

    if not defs and symbol not in callers_map and symbol not in callers_by_id:
        return {
            "kind": "callers",
            "target": symbol,
            "found": False,
            "match": "none",
            "did_you_mean": _did_you_mean(files, symbol),
            "definitions": [],
            "groups": [],
            "stale": bool(data.get("_stale")),
        }

    def_records = [
        {
            "id": _symbol_id(rel, sym),
            "name": sym["name"],
            "kind": sym["kind"],
            "file": rel,
            "line": sym["line"],
            "end_line": sym.get("end_line", sym["line"]),
            "parent": sym.get("parent", ""),
            "doc": sym.get("doc", ""),
            "raw_id": sym.get("id"),
        }
        for rel, sym in defs
    ]

    groups: list[dict[str, Any]] = []
    if defs and (callers_by_id or "callers_by_id" in data):  # {} is a valid id index (no exact calls)
        for rel, sym in defs[:5]:
            sid = _symbol_id(rel, sym)
            exact_calls = callers_by_id.get(sid, [])
            bare_name = sym["name"]
            name_only = [c for c in callers_map.get(bare_name, []) if c.get("confidence") == "name-only"]
            combined = exact_calls + name_only
            shown = combined[:lim]
            total = max(len(combined), int(trunc_by_id.get(sid, 0)) + len(name_only))
            groups.append({
                "label": sid,
                "total": total,
                "shown": len(shown),
                "truncated": total > len(shown),
                "ambiguous_hidden": int(ambiguous_map.get(bare_name, 0)),
                "callers": shown,
            })
        return {
            "kind": "callers",
            "target": symbol,
            "found": True,
            "match": match_type,
            "uses_id_index": True,
            "definitions": def_records,
            "groups": groups,
            "stale": bool(data.get("_stale")),
        }

    matched_names = sorted({sym["name"] for _, sym in defs}) or [symbol]
    for name in matched_names[:5]:
        calls = callers_map.get(name, [])
        shown = calls[:lim]
        total = max(len(calls), int(trunc_callers.get(name, 0)))
        groups.append({
            "label": name,
            "total": total,
            "shown": len(shown),
            "truncated": total > len(shown),
            "ambiguous_hidden": int(ambiguous_map.get(name, 0)),
            "callers": shown,
        })
    return {
        "kind": "callers",
        "target": symbol,
        "found": True,
        "match": match_type if defs else "name-only",
        "uses_id_index": False,
        "definitions": def_records,
        "groups": groups,
        "stale": bool(data.get("_stale")),
    }


def format_callers_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
    if not res.get("found"):
        hint = _format_did_you_mean(res.get("did_you_mean") or [], res["target"], lang=lang)
        return f"No symbol matching '{res['target']}' found.{hint}{stale}"
    lines: list[str] = []
    defs = res.get("definitions") or []
    if defs:
        lines.append(f"Definitions ({len(defs)}):")
        for d in defs[:20]:
            doc = f" — {d['doc']}" if d.get("doc") else ""
            label = d.get("raw_id") or f"{d['name']} @ {d['file']}:{d['line']}"
            lines.append(f"  {d['name']} ({d['kind']}) @ {d['file']}:{d['line']} [{label}]{doc}")
    for grp in res.get("groups") or []:
        calls = grp.get("callers") or []
        total = grp["total"]
        lines.append(f"Callers of {grp['label']} ({total}):")
        if not calls:
            lines.append("  (none)")
        for c in calls:
            conf = c.get("confidence")
            tag = f" [{conf}]" if conf else ""
            lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){tag}")
        if total > len(calls):
            lines.append(f"  ... [truncated: showing {len(calls)} of {total} callers]")
        amb = int(grp.get("ambiguous_hidden") or 0)
        if amb:
            bare = str(grp["label"]).rsplit("::", 1)[-1].rsplit(".", 1)[-1]
            lines.append(
                f"  (+{amb} ambiguous call(s) hidden: receiver type unknown and '{bare}' "
                "is also a built-in dict/list/str method)"
            )
    if len(defs) > 5:
        extra = len(defs) - 5
        lines.append(f"  (+{extra} more definitions; narrow with Class.method or file::Symbol)")
    return "\n".join(lines) + stale


def format_callers(data: dict[str, Any], symbol: str, limit: int = 40) -> str:
    return format_callers_result(query_callers(data, symbol, limit=limit))


def query_deps(data: dict[str, Any], target: str) -> dict[str, Any]:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return {"kind": "deps", "target": target, "found": False, "stale": bool(data.get("_stale"))}
    rel = matches[0]
    edges = data.get("edges", [])
    outgoing = sorted((b, w) for a, b, w in edges if a == rel)
    incoming = sorted((a, w) for a, b, w in edges if b == rel)
    return {
        "kind": "deps",
        "target": target,
        "found": True,
        "file": rel,
        "other_matches": matches[1:5],
        "total_matches": len(matches),
        "depends_on": [{"file": dst, "weight": w} for dst, w in outgoing],
        "used_by": [{"file": src, "weight": w} for src, w in incoming],
        "stale": bool(data.get("_stale")),
    }


def format_deps_result(res: dict[str, Any], lang: str = "en") -> str:
    if not res.get("found"):
        return f"No file matching '{res['target']}' found."
    stale = _stale_note(res, lang=lang)
    lines = [f"File: {res['file']}"]
    if res.get("total_matches", 1) > 1:
        others = ", ".join(res.get("other_matches") or [])
        lines.append(f"Note: matched {res['total_matches']} files; showing first. Others: {others}")
    outgoing = res.get("depends_on") or []
    incoming = res.get("used_by") or []
    lines.append(f"Depends on ({len(outgoing)}):")
    lines.extend(f"  -> {item['file']} (weight {item['weight']})" for item in outgoing) if outgoing else lines.append("  (none)")
    lines.append(f"Used by ({len(incoming)}):")
    lines.extend(f"  <- {item['file']} (weight {item['weight']})" for item in incoming) if incoming else lines.append("  (none)")
    return "\n".join(lines) + stale


def format_deps(data: dict[str, Any], target: str) -> str:
    return format_deps_result(query_deps(data, target))


def query_file(data: dict[str, Any], target: str) -> dict[str, Any]:
    files = data.get("files", {})
    matches = _resolve_file_matches(files, target)
    if not matches:
        return {"kind": "file", "target": target, "found": False, "stale": bool(data.get("_stale"))}
    rel = matches[0]
    info = files[rel]
    deps = query_deps(data, rel)
    return {
        "kind": "file",
        "target": target,
        "found": True,
        "file": rel,
        "lang": info.get("lang", "?"),
        "role": info.get("role", "code"),
        "lines": info.get("lines", 0),
        "doc": info.get("doc", ""),
        "tables": list(info.get("tables") or []),
        "routes": list(info.get("routes") or []),
        "symbols": list(info.get("symbols") or []),
        "other_matches": matches[1:5],
        "total_matches": len(matches),
        "deps": deps,
        "stale": bool(data.get("_stale")),
    }


def format_file_result(res: dict[str, Any], lang: str = "en") -> str:
    if not res.get("found"):
        return f"No file matching '{res['target']}' found."
    lines = [f"File: {res['file']} ({res.get('lang', '?')}, {res.get('lines', 0)} lines)"]
    if res.get("total_matches", 1) > 1:
        others = ", ".join(res.get("other_matches") or [])
        lines.append(f"Note: matched {res['total_matches']} files; showing first. Others: {others}")
    if res.get("doc"):
        lines.append(f"Doc: {res['doc']}")
    if res.get("tables"):
        lines.append(f"Tables: {', '.join(res['tables'])}")
    if res.get("routes"):
        lines.append("Routes: " + ", ".join(r["route"] for r in res["routes"]))
    syms = res.get("symbols") or []
    lines.append(f"Symbols ({len(syms)}):")
    for sym in syms[:30]:
        doc = f" — {sym['doc']}" if sym.get("doc") else ""
        lines.append(f"  L{sym['line']}: {sym['kind']} {sym['name']}{doc}")
    lines.append(format_deps_result(res["deps"]))
    return "\n".join(lines)


def format_file(data: dict[str, Any], target: str) -> str:
    return format_file_result(query_file(data, target))
