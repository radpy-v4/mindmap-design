"""``query_review_context``: source slice + callers + callees + [HUB] contracts + tests + CFG."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from ..docs import query_findings
from ..flow import analyze_python_file
from ._base import _find_definitions, _symbol_id, load_graph_data
from .basic import query_callers
from .relations import query_tests_for
from .traverse import _build_def_lookup, _scope_for_symbol, query_callees

# --------------------------------------------------------------------------- review context


def _read_source_slice(
    root: Path, rel: str, start_line: int, end_line: int, context_lines: int, max_lines: int = 200
) -> tuple[list[str], int, int, bool]:
    """Safely read a bounded line slice inside ``root`` without following symlinks."""
    resolved_root = root.resolve()
    target = (resolved_root / rel).resolve()
    if not target.is_relative_to(resolved_root):
        return [], start_line, end_line, False
    raw_path = resolved_root / rel
    if raw_path.is_symlink() or target.is_symlink() or not target.is_file():
        return [], start_line, end_line, False
    try:
        all_lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return [], start_line, end_line, False
    lo = max(1, start_line - context_lines)
    hi = min(len(all_lines), max(start_line, end_line) + context_lines)
    truncated = False
    cap = max(40, min(500, int(max_lines)))
    if hi - lo + 1 > cap:
        hi = lo + cap - 1
        truncated = True
    numbered = [f"{idx}: {all_lines[idx - 1]}" for idx in range(lo, hi + 1)]
    return numbered, lo, hi, truncated


def _extract_hub_contract(root: Path, rel: str, start_line: int, end_line: int, fallback_doc: str) -> str:
    """Extract a compact signature + docstring/invariant summary from a hub callee."""
    resolved_root = root.resolve()
    raw_path = resolved_root / rel
    try:
        if raw_path.is_symlink():
            return fallback_doc
        target = raw_path.resolve()
        if target.is_symlink() or not target.is_relative_to(resolved_root) or not target.is_file():
            return fallback_doc
        all_lines = target.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return fallback_doc
    lo = max(1, int(start_line))
    hi = min(len(all_lines), max(lo, min(int(end_line), lo + 24)))
    if lo > len(all_lines):
        return fallback_doc
    snippet_lines: list[str] = []
    for raw in all_lines[lo - 1 : hi]:
        s = raw.strip()
        if not s or s in ('"""', "'''"):
            continue
        if s.startswith(('"""', "'''")):
            s = s[3:].strip()
        if s.endswith(('"""', "'''")):
            s = s[:-3].strip()
        if s:
            snippet_lines.append(s)
        if len(snippet_lines) >= 10:
            break
    summary = " | ".join(snippet_lines) if snippet_lines else fallback_doc
    return summary[:517] + "..." if len(summary) > 520 else summary


def query_review_context(
    project_root: Path,
    symbols: list[str],
    *,
    output: Path | str = "mindmap-out",
    context_lines: int = 5,
    limit: int = 15,
    max_source_lines: int = 200,
    lang: str = "en",
) -> dict[str, Any]:
    """Bundle source slice, callers, callees/hub contracts, tests_for, and static CFG findings."""
    root = project_root.resolve()
    out_path = Path(output)
    out_dir = out_path if out_path.is_absolute() else (root / out_path)
    data = load_graph_data(project_root=root, output_dir=out_dir)
    files = data.get("files", {})
    by_id, _ = _build_def_lookup(files)
    callers_by_id = data.get("callers_by_id") or {}
    fan_in_by_id = {sid: len(recs) for sid, recs in callers_by_id.items()}
    file_in_deg: Counter[str] = Counter(dst for _src, dst, *_ in (data.get("edges") or []))
    top_hub_files = {f for f, deg in file_in_deg.most_common(5) if deg >= 3}
    max_src = max(40, min(500, int(max_source_lines)))

    has_findings_json = (out_dir / "static_findings.json").is_file()
    findings_cache: dict[str, list[dict[str, Any]]] = {}

    items: list[dict[str, Any]] = []
    for sym_query in symbols[:10]:
        defs = _find_definitions(files, sym_query)
        if not defs:
            items.append({"query": sym_query, "found": False})
            continue
        rel, sym = defs[0]
        sid = _symbol_id(rel, sym)
        qual = _scope_for_symbol(sym)
        sline = int(sym["line"])
        eline = int(sym.get("end_line", sline))
        snippet, lo, hi, src_trunc = _read_source_slice(root, rel, sline, eline, context_lines, max_lines=max_src)

        callers_res = query_callers(data, sid, limit=limit)
        tests_res = query_tests_for(data, sid, limit=limit)
        callees_raw = query_callees(data, sid, depth=2, limit=max(limit * 2, 30))
        callee_entries: list[dict[str, Any]] = []
        seen_callees: set[str] = set()
        hop2_hubs = 0
        for e in callees_raw.get("edges") or []:
            to_id = str(e.get("to") or "")
            if not to_id or to_id in seen_callees:
                continue
            def_file, def_sym = by_id.get(to_id, ("", {}))
            fan_in = fan_in_by_id.get(to_id, 0)
            is_hub = bool(def_file) and (fan_in >= 5 or def_file in top_hub_files)
            lvl = int(e.get("level") or 1)
            if lvl == 1:
                if sum(1 for c in callee_entries if c["level"] == 1) >= limit:
                    continue
            elif not is_hub or hop2_hubs >= 5:
                continue
            else:
                hop2_hubs += 1
            seen_callees.add(to_id)
            doc = str(def_sym.get("doc") or "")
            callee_entries.append({
                "symbol_id": to_id,
                "name": e.get("to_name") or to_id,
                "file": def_file,
                "line": def_sym.get("line"),
                "call_line": e.get("line"),
                "level": lvl,
                "confidence": e.get("confidence", "name-only"),
                "fan_in": fan_in,
                "is_hub": is_hub,
                "doc": doc,
                "contract": "",
            })
        top_hubs = sorted(
            (c for c in callee_entries if c["is_hub"] and c.get("file") and c.get("line")),
            key=lambda c: (-int(c["fan_in"]), int(c["level"]), int(c["call_line"] or 0)),
        )[:5]
        for hc in top_hubs:
            _, hsym = by_id.get(hc["symbol_id"], ("", {}))
            hc["contract"] = _extract_hub_contract(
                root,
                hc["file"],
                int(hc["line"]),
                int(hsym.get("end_line", hc["line"])),
                hc["doc"],
            )

        sym_findings: list[dict[str, Any]] = []
        findings_source = "none"
        if has_findings_json:
            findings_source = "static_findings.json"
            if rel not in findings_cache:
                fres = query_findings(root, out_dir, scope=rel, limit=200, lang=lang)
                findings_cache[rel] = fres.get("findings") or []
            for f in findings_cache[rel]:
                if (
                    f.get("symbol_id") == sid
                    or f.get("function") == qual
                    or (sline <= int(f.get("line") or 0) <= eline)
                ):
                    sym_findings.append(f)
        elif rel.endswith(".py"):
            src_path = (root / rel).resolve()
            if src_path.is_relative_to(root) and not (root / rel).is_symlink() and src_path.is_file():
                findings_source = "flow"
                flow_res = analyze_python_file(src_path, func_name=qual, lang=lang)
                for fn in flow_res.get("functions") or []:
                    for fl in fn.get("findings") or []:
                        sym_findings.append({
                            "code": fl.get("code"),
                            "severity": fl.get("severity"),
                            "line": fl.get("line"),
                            "function": fn.get("name"),
                            "complexity": fn.get("complexity"),
                        })

        items.append({
            "query": sym_query,
            "found": True,
            "symbol_id": sid,
            "name": qual,
            "kind": sym["kind"],
            "file": rel,
            "line": sline,
            "end_line": eline,
            "slice_start": lo,
            "slice_end": hi,
            "source_truncated": src_trunc,
            "source": snippet,
            "callers": callers_res,
            "callees": callee_entries,
            "tests_for": tests_res,
            "findings_source": findings_source,
            "findings": sym_findings,
        })

    return {
        "lang": lang if lang in ("en", "tr") else "en",
        "stale": bool(data.get("_stale")),
        "items": items,
    }


def format_review_context(result: dict[str, Any]) -> str:
    lang = result.get("lang", "en")
    is_tr = lang == "tr"
    lines: list[str] = []
    for item in result.get("items") or []:
        if not item.get("found"):
            lines.append(
                f"=== {item['query']} — "
                + ("bulunamadı ===" if is_tr else "not found ===")
            )
            continue
        lines.append(f"=== {item['symbol_id']} ({item['kind']} @ {item['file']}:{item['line']}-{item['end_line']}) ===")
        if item["source"]:
            lines.append(
                f"Kaynak (L{item['slice_start']}-L{item['slice_end']}):"
                if is_tr else f"Source (L{item['slice_start']}-L{item['slice_end']}):"
            )
            lines.extend("  " + ln for ln in item["source"])
            if item.get("source_truncated"):
                shown_n = int(item["slice_end"]) - int(item["slice_start"]) + 1
                lines.append(
                    f"  ... [source slice capped at {shown_n} lines: "
                    f"showing L{item['slice_start']}-L{item['slice_end']} of L{item['line']}-L{item['end_line']}]"
                )
        callers_groups = (item["callers"].get("groups") or [])
        caller_entries = callers_groups[0]["callers"] if callers_groups else []
        total_callers = callers_groups[0]["total"] if callers_groups else 0
        lines.append(f"Çağıranlar ({total_callers}):" if is_tr else f"Callers ({total_callers}):")
        if not caller_entries:
            lines.append("  (yok)" if is_tr else "  (none)")
        for c in caller_entries:
            conf = f" [{c['confidence']}]" if c.get("confidence") else ""
            lines.append(f"  {c['file']}:{c['line']} ({c.get('caller', '<module>')}){conf}")
        callees = item.get("callees") or []
        lines.append(
            f"Alt Çağrılar ve Sözleşmeler ({len(callees)}):"
            if is_tr else f"Callees & Contracts ({len(callees)}):"
        )
        if not callees:
            lines.append("  (yok)" if is_tr else "  (none)")
        for c in callees:
            hub_tag = "[HUB] " if c.get("is_hub") else ""
            loc = f"{c['file']}:{c['line']}" if c.get("file") and c.get("line") else "unresolved"
            detail = c.get("contract") or c.get("doc") or ""
            suffix = f" — {detail}" if detail else ""
            lines.append(
                f"  {hub_tag}{c['symbol_id']} @ {loc} (L{c['call_line']}, hop={c['level']}, fan_in={c['fan_in']}){suffix}"
            )
        tests = item["tests_for"].get("tests") or []
        lines.append(f"Testler ({len(tests)}):" if is_tr else f"Tests ({len(tests)}):")
        if not tests:
            lines.append("  (yok)" if is_tr else "  (none)")
        for t in tests:
            lines.append(f"  {t['file']} [{t['confidence']}]")
        findings = item.get("findings") or []
        lines.append(
            f"Statik Bulgular ({len(findings)}, kaynak={item['findings_source']}):"
            if is_tr else f"Static Findings ({len(findings)}, source={item['findings_source']}):"
        )
        if not findings:
            lines.append("  (yok)" if is_tr else "  (none)")
        for f in findings:
            lines.append(
                f"  [{f.get('severity', 'warn')}] {f.get('code')} @ L{f.get('line')} (CC={f.get('complexity', '?')})"
            )
    if result.get("stale"):
        lines.append("note: graph file is stale relative to source files on disk; re-run `mindmap build --cache`.")
    return "\n".join(lines)
