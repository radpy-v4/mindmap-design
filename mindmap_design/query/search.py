"""``search`` query (``sym:`` / ``doc:`` / ``route:`` / ``table:`` / ``path:`` prefixes)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any, Optional

from ..scanner import match_route_url
from ._base import _SEARCH_PREFIXES, _did_you_mean, _stale_note, _symbol_fan_in, _symbol_id
from .overview import _module_bucket

# --------------------------------------------------------------------------- search

# Runtime type alias: evaluated at import time, so PEP 604 ``X | None`` would
# break Python 3.9 even with ``from __future__ import annotations``.
_AddMatchFn = Callable[[int, str, str, int, str, Optional[dict[str, Any]]], None]


def _parse_search_target(target: str) -> tuple[str | None, str]:
    raw = target.strip()
    if ":" in raw:
        head, tail = raw.split(":", 1)
        if head.lower() in _SEARCH_PREFIXES:
            return head.lower(), tail.strip()
    return None, raw


def _split_path_line(term: str) -> tuple[str, int | None]:
    if ":" not in term:
        return term, None
    head, tail = term.rsplit(":", 1)
    if tail.isdigit() and head:
        return head, int(tail)
    return term, None


def _symbol_match_rank(sid: str, qual: str, name: str, term: str, q: str) -> int | None:
    if sid == term or qual == term or name == term:
        return 0
    if name.lower().startswith(q) or qual.lower().startswith(q):
        return 1
    if q in name.lower() or q in qual.lower() or ("::" in term and q in sid.lower()):
        return 2
    return None


def _search_sym(data: dict[str, Any], files: dict[str, Any], term: str, q: str, add: _AddMatchFn) -> None:
    for rel, info in files.items():
        for sym in info.get("symbols") or []:
            name = sym["name"]
            qual = f"{sym['parent']}.{name}" if sym.get("parent") else name
            sid = _symbol_id(rel, sym)
            rank = _symbol_match_rank(sid, qual, name, term, q)
            if rank is None:
                continue
            add(rank, "sym", rel, int(sym["line"]), qual, {
                "symbol_id": sid,
                "symbol_kind": sym["kind"],
                "end_line": sym.get("end_line", sym["line"]),
                "doc": sym.get("doc", ""),
                "fan_in": _symbol_fan_in(data, sid, name),
            })


def _search_doc(_data: dict[str, Any], files: dict[str, Any], _term: str, q: str, add: _AddMatchFn) -> None:
    for rel, info in files.items():
        fdoc = info.get("doc") or ""
        if fdoc and q in fdoc.lower():
            add(1, "doc", rel, 1, rel, {"doc": fdoc, "scope": "file"})
        for sym in info.get("symbols") or []:
            sdoc = sym.get("doc") or ""
            if sdoc and q in sdoc.lower():
                qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else sym["name"]
                add(1, "doc", rel, int(sym["line"]), qual, {"doc": sdoc, "scope": "symbol"})


def _collect_route_clients(route_str: str, all_api_calls: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    clients: list[dict[str, Any]] = []
    for c_rel, ac in all_api_calls:
        conf = match_route_url(route_str, str(ac.get("url") or ""), str(ac.get("method") or ""))
        if conf:
            clients.append({
                "file": c_rel,
                "line": int(ac.get("line") or 1),
                "caller": str(ac.get("caller") or "<module>"),
                "url": str(ac.get("url") or ""),
                "method": str(ac.get("method") or ""),
                "confidence": conf,
            })
    clients.sort(key=lambda c: (c["confidence"] != "exact", c["file"], c["line"]))
    return clients[:15]


def _search_route(_data: dict[str, Any], files: dict[str, Any], _term: str, q: str, add: _AddMatchFn) -> None:
    all_api_calls = [
        (c_rel, ac)
        for c_rel, c_info in files.items()
        for ac in (c_info.get("api_calls") or [])
    ]
    for rel, info in files.items():
        for r in info.get("routes") or []:
            route_str = str(r.get("route") or "")
            handler = str(r.get("handler") or "")
            if q in route_str.lower() or q in handler.lower():
                rank = 0 if route_str.lower() == q else 1
                add(rank, "route", rel, int(r.get("line") or 1), route_str, {
                    "handler": handler,
                    "clients": _collect_route_clients(route_str, all_api_calls),
                })


def _round_robin_files(by_mod: dict[str, list[str]], cap: int = 10) -> list[str]:
    balanced: list[str] = []
    buckets = [list(by_mod[k]) for k in sorted(by_mod)]
    idx = 0
    while len(balanced) < cap and any(idx < len(b) for b in buckets):
        for b in buckets:
            if idx < len(b):
                balanced.append(b[idx])
                if len(balanced) >= cap:
                    break
        idx += 1
    return balanced


def _search_table(data: dict[str, Any], files: dict[str, Any], _term: str, q: str, add: _AddMatchFn) -> None:
    table_files: dict[str, list[str]] = defaultdict(list)
    for rel, info in files.items():
        for tbl in info.get("tables") or []:
            table_files[str(tbl)].append(rel)
    known_tables = sorted(set(data.get("tables") or []) | set(table_files.keys()))
    schemas = data.get("table_schemas") or {}
    for tbl in known_tables:
        if q not in tbl.lower():
            continue
        rank = 0 if tbl.lower() == q else 1
        refs = sorted(table_files.get(tbl, []))
        by_mod: dict[str, list[str]] = defaultdict(list)
        for ref in refs:
            by_mod[_module_bucket(ref)].append(ref)
        balanced = _round_robin_files(by_mod, cap=10)
        add(rank, "table", balanced[0] if balanced else "<schema>", 0, tbl, {
            "files": balanced,
            "files_by_module": {k: by_mod[k][:5] for k in sorted(by_mod)},
            "file_count": len(refs),
            "has_ddl": tbl.lower() in schemas,
        })


def _enclosing_at_line(rel: str, symbols: list[dict[str, Any]], line_no: int | None) -> dict[str, Any] | None:
    if line_no is None:
        return None
    candidates = [
        sym for sym in symbols
        if int(sym["line"]) <= line_no <= int(sym.get("end_line", sym["line"]))
    ]
    if not candidates:
        return None
    best = min(candidates, key=lambda s: (int(s.get("end_line", s["line"])) - int(s["line"]), -int(s["line"])))
    qual = f"{best['parent']}.{best['name']}" if best.get("parent") else best["name"]
    return {"symbol_id": _symbol_id(rel, best), "name": qual, "line": best["line"]}


def _search_path(_data: dict[str, Any], files: dict[str, Any], term: str, _q: str, add: _AddMatchFn) -> None:
    path_term, line_no = _split_path_line(term)
    path_q = path_term.replace("\\", "/").lstrip("./").lower()
    for rel, info in files.items():
        if path_q in rel.lower():
            rank = 0 if rel.lower() == path_q else 1
            add(rank, "path", rel, line_no or 1, rel, {
                "lang": info.get("lang", "?"),
                "lines": info.get("lines", 0),
                "enclosing": _enclosing_at_line(rel, info.get("symbols") or [], line_no),
            })


_SEARCH_HANDLERS: dict[str, Callable[[dict[str, Any], dict[str, Any], str, str, _AddMatchFn], None]] = {
    "sym": _search_sym,
    "doc": _search_doc,
    "route": _search_route,
    "table": _search_table,
    "path": _search_path,
}


def query_search(data: dict[str, Any], target: str, limit: int = 40) -> dict[str, Any]:
    files = data.get("files", {})
    scope, term = _parse_search_target(target)
    if not term:
        raise ValueError("search target must not be empty")
    q = term.lower()
    lim = max(1, limit)
    matches: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, str]] = set()

    def add(rank: int, mtype: str, file_path: str, line: int, label: str, extra: dict[str, Any] | None = None) -> None:
        key = (mtype, file_path, line, label)
        if key in seen:
            return
        seen.add(key)
        item: dict[str, Any] = {"type": mtype, "file": file_path, "line": line, "label": label, "_rank": rank}
        if extra:
            item.update(extra)
        matches.append(item)

    handlers = [_SEARCH_HANDLERS[scope]] if scope in _SEARCH_HANDLERS else list(_SEARCH_HANDLERS.values())
    for handler in handlers:
        handler(data, files, term, q, add)

    type_order = {"sym": 0, "route": 1, "table": 2, "path": 3, "doc": 4}
    matches.sort(key=lambda m: (
        m["_rank"],
        type_order.get(m["type"], 9),
        -(int(m.get("fan_in") or 0) if m["type"] == "sym" else 0),
        m["file"],
        m["line"],
        m["label"],
    ))
    for m in matches:
        m.pop("_rank", None)
    shown = matches[:lim]
    did_you_mean = _did_you_mean(files, term) if (not matches and scope in (None, "sym")) else []
    out: dict[str, Any] = {
        "kind": "search",
        "target": target,
        "filter": scope or "all",
        "term": term,
        "total": len(matches),
        "shown": len(shown),
        "truncated": len(matches) > len(shown),
        "matches": shown,
        "stale": bool(data.get("_stale")),
    }
    if did_you_mean:
        out["did_you_mean"] = did_you_mean
    return out


def format_search_result(res: dict[str, Any], lang: str = "en") -> str:
    stale = _stale_note(res, lang=lang)
    total = res["total"]
    shown = res["shown"]
    lines = [f"Search ({res['filter']}) for '{res['term']}': {total} match(es)"]
    if not res["matches"]:
        lines.append("  (none)")
        suggestions = res.get("did_you_mean") or []
        if suggestions:
            prefix = "Bunu mu demek istediniz: " if lang == "tr" else "Did you mean: "
            lines.append(f"  {prefix}{', '.join(suggestions)}")
        return "\n".join(lines) + stale
    for m in res["matches"]:
        mtype = m["type"]
        if mtype == "sym":
            doc = f" — {m['doc']}" if m.get("doc") else ""
            fi = int(m.get("fan_in") or 0)
            fi_txt = f" [fan_in={fi}]" if fi > 0 else ""
            lines.append(f"  [sym] {m['label']} ({m['symbol_kind']}) @ {m['file']}:{m['line']}{fi_txt}{doc}")
        elif mtype == "doc":
            lines.append(f"  [doc] {m['label']} @ {m['file']}:{m['line']} — {m['doc']}")
        elif mtype == "route":
            handler = f" -> {m['handler']}" if m.get("handler") else ""
            clients = m.get("clients") or []
            cli_txt = ""
            if clients:
                cli_txt = " | clients: " + ", ".join(
                    f"{c['file']}:{c['line']} [{c['confidence']}]" for c in clients[:4]
                )
            lines.append(f"  [route] {m['label']} @ {m['file']}:{m['line']}{handler}{cli_txt}")
        elif mtype == "table":
            ddl = " [DDL]" if m.get("has_ddl") else ""
            refs = ", ".join(m.get("files") or []) or "(schema only)"
            lines.append(f"  [table] {m['label']}{ddl} — {m['file_count']} file(s): {refs}")
        else:
            enc = m.get("enclosing")
            enc_txt = f" -> {enc['name']} (L{enc['line']})" if enc else ""
            lines.append(f"  [path] {m['file']}:{m['line']} ({m['lang']}, {m['lines']} lines){enc_txt}")
    if res.get("truncated"):
        lines.append(f"... [truncated: showing {shown} of {total} matches]")
    return "\n".join(lines) + stale
