"""Fill the two HTML templates (Markdown mind map and architecture map) safely."""

from __future__ import annotations

import json
import re
from html import escape
from importlib import resources
from pathlib import Path
from typing import Any

from .parser import MarkdownMindMapParser, MindMapNode

_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")


def _asset(name: str) -> str:
    return resources.files("mindmap_design").joinpath("assets", name).read_text(encoding="utf-8")


def safe_json(data: Any, *, compact: bool = False) -> str:
    """JSON that is safe to embed inside a ``<script>`` element."""
    seps = (",", ":") if compact else None
    text = json.dumps(data, default=lambda o: o.__dict__, ensure_ascii=False, separators=seps)
    return (text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _fill(template: str, pattern: str, values: dict[str, str]) -> str:
    """Single-pass substitution so substituted text is never re-scanned for placeholders."""
    return re.sub(pattern, lambda m: values[m.group(1)], template)


def _lang(lang: str) -> str:
    return lang if _LANG_RE.match(lang or "") else "en"


def _normalize_depends_on(raw_deps: Any) -> tuple[list[str], bool]:
    if raw_deps is None:
        return [], False
    if not isinstance(raw_deps, list):
        return [], True
    cleaned: list[str] = []
    invalid = False
    for entry in raw_deps:
        if not isinstance(entry, str) or not entry.strip():
            invalid = True
            continue
        val = entry.strip()
        if val not in cleaned:
            cleaned.append(val)
    return cleaned, invalid


def _normalize_review_items(raw: Any, source: str | Path) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise ValueError(f"Reviews payload must be a JSON array of objects ({source})")
    normalized: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        raw_verdict = str(item.get("verdict", "info")).lower()
        kind_val = str(item.get("kind") or item.get("category") or "").lower()
        if not kind_val and raw_verdict in ("gap", "missing"):
            kind_val = raw_verdict
        verdict = raw_verdict if raw_verdict in ("bug", "risk", "ok", "info") else "info"
        raw_line = item.get("line")
        line_val = int(raw_line) if isinstance(raw_line, int) and not isinstance(raw_line, bool) else None
        raw_occ = item.get("occurrence")
        occ_val = int(raw_occ) if isinstance(raw_occ, int) and not isinstance(raw_occ, bool) and raw_occ >= 1 else None
        deps_list, bad_deps = _normalize_depends_on(item.get("depends_on"))
        entry_dict: dict[str, Any] = {
            "code": str(item.get("code", "")),
            "target": str(item.get("target", "")),
            "file": str(item.get("file", "")),
            "line": line_val,
            "flag": str(item.get("flag") or "").strip().upper(),
            "occurrence": occ_val,
            "verdict": verdict,
            "kind": kind_val,
            "title": str(item.get("title", "")),
            "explanation": str(item.get("explanation", "")),
            "suggestion": str(item.get("suggestion", "")),
            "before": str(item.get("before", "")),
            "after": str(item.get("after", "")),
            "resolved_target": str(item.get("resolved_target", "")),
            "depends_on": deps_list,
            "phase": str(item.get("phase") or "").strip(),
        }
        if bad_deps:
            entry_dict["_invalid_depends_on"] = True
        normalized.append(entry_dict)
    return normalized


def load_reviews(reviews: list[dict[str, Any]] | str | Path | None) -> list[dict[str, Any]]:
    """Load and normalize AI review verdict entries from a list, JSON file, or directory of JSON files."""
    if not reviews:
        return []
    if isinstance(reviews, (str, Path)):
        path = Path(reviews)
        if path.is_symlink() or not path.exists():
            raise FileNotFoundError(f"Reviews path not found: {reviews}")
        if path.is_dir():
            json_files = sorted(
                p for p in path.iterdir()
                if p.suffix.lower() == ".json" and not p.is_symlink() and p.is_file()
            )
            if not json_files:
                return []
            per_file: list[tuple[str, list[dict[str, Any]]]] = []
            code_sources: dict[str, set[str]] = {}
            for jf in json_files:
                items = _normalize_review_items(json.loads(jf.read_text(encoding="utf-8")), jf)
                per_file.append((jf.stem, items))
                for entry in items:
                    if entry["code"]:
                        code_sources.setdefault(entry["code"], set()).add(jf.stem)
            colliding = {code for code, stems in code_sources.items() if len(stems) > 1}
            merged: list[dict[str, Any]] = []
            for stem, items in per_file:
                local_codes = {e["code"] for e in items if e["code"]}
                for entry in items:
                    if entry["code"] in colliding:
                        entry["code"] = f"{stem}:{entry['code']}"
                    if entry.get("depends_on"):
                        entry["depends_on"] = [
                            f"{stem}:{dep}" if (dep in colliding and dep in local_codes) else dep
                            for dep in entry["depends_on"]
                        ]
                    merged.append(entry)
            return merged
        if not path.is_file():
            raise FileNotFoundError(f"Reviews file not found: {reviews}")
        return _normalize_review_items(json.loads(path.read_text(encoding="utf-8")), path)
    return _normalize_review_items(reviews, "<in-memory>")


def _norm_review_rel(raw: Any) -> str:
    rel = str(raw or "").replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _safe_read_source_lines(project_root: Path, rel: str) -> list[str] | None:
    resolved_root = project_root.resolve()
    raw_path = resolved_root / rel
    try:
        if raw_path.is_symlink():
            return None
        resolved = raw_path.resolve()
        if resolved.is_symlink() or not resolved.is_relative_to(resolved_root) or not resolved.is_file():
            return None
        return resolved.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None


def _find_snippet_lines(disk_lines: list[str], before_raw: str) -> list[int]:
    needle = [ln.strip() for ln in before_raw.splitlines() if ln.strip()]
    if not needle:
        return []
    if len(needle) == 1:
        n0 = needle[0]
        exact = [i + 1 for i, src in enumerate(disk_lines) if src.strip() == n0]
        if exact:
            return exact
        if len(n0) >= 4:
            return [i + 1 for i, src in enumerate(disk_lines) if n0 in src]
        return []
    non_blank: list[tuple[int, str]] = [
        (i + 1, src.strip()) for i, src in enumerate(disk_lines) if src.strip()
    ]
    n_len = len(needle)
    matches: list[int] = []
    for idx in range(len(non_blank) - n_len + 1):
        ok = True
        for k in range(n_len):
            s_line = non_blank[idx + k][1]
            n_line = needle[k]
            if k in (0, n_len - 1):
                if n_line != s_line and not (len(n_line) >= 4 and n_line in s_line):
                    ok = False
                    break
            elif n_line != s_line:
                ok = False
                break
        if ok:
            matches.append(non_blank[idx][0])
    return matches


def _qual_sym_name(sym: dict[str, Any]) -> str:
    return f"{sym['parent']}.{sym['name']}" if sym.get("parent") else str(sym["name"])


def _int_line(val: Any) -> int | None:
    return val if isinstance(val, int) and not isinstance(val, bool) else None


def _resolve_review_file(
    rel: str,
    graph_files: dict[str, Any] | None,
    graph_keys: list[str],
    root_path: Path | None,
    file_cache: dict[str, list[str] | None],
) -> tuple[str | None, str, list[str] | None, bool]:
    matched_rel: str | None = None
    if graph_files is not None:
        if rel in graph_files:
            matched_rel = rel
        else:
            suffix_hits = [k for k in graph_keys if k.endswith("/" + rel) or rel.endswith("/" + k)]
            if len(suffix_hits) == 1:
                matched_rel = suffix_hits[0]

    eff_rel = matched_rel or rel
    disk_lines: list[str] | None = None
    if root_path is not None:
        if eff_rel not in file_cache:
            file_cache[eff_rel] = _safe_read_source_lines(root_path, eff_rel)
        disk_lines = file_cache[eff_rel]

    missing = (graph_files is not None or root_path is not None) and matched_rel is None and disk_lines is None
    return matched_rel, eff_rel, disk_lines, missing


def _validate_before_snippet(
    review: dict[str, Any],
    label: str,
    eff_rel: str,
    disk_lines: list[str] | None,
    *,
    strict: bool,
    require_before: bool,
    snap_lines: bool,
    snap_window: int,
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    adjustments: list[dict[str, Any]],
) -> None:
    before_raw = (review.get("before") or "").strip()
    if before_raw and disk_lines is not None:
        snips = _find_snippet_lines(disk_lines, before_raw)
        if not snips:
            errors.append({
                "code": "BEFORE_NOT_FOUND",
                "review": label,
                "file": eff_rel,
                "message": f"{label}: 'before' snippet not found in {eff_rel}",
            })
            return
        cited = _int_line(review.get("line"))
        best_line = min(snips, key=lambda ln: abs(ln - cited)) if cited is not None else snips[0]
        if cited is None:
            review["line"] = best_line
            adjustments.append({
                "code": "LINE_FILLED",
                "review": label,
                "file": eff_rel,
                "line": best_line,
                "message": f"{label}: filled {eff_rel} line L{best_line} from 'before' snippet",
            })
        elif cited != best_line:
            if snap_lines and abs(best_line - cited) <= snap_window:
                review["line"] = best_line
                warnings.append({
                    "code": "LINE_SNAPPED",
                    "review": label,
                    "file": eff_rel,
                    "line": best_line,
                    "message": f"{label}: snapped {eff_rel} line L{cited} -> L{best_line} via 'before' snippet",
                })
            else:
                errors.append({
                    "code": "BEFORE_LINE_MISMATCH",
                    "review": label,
                    "file": eff_rel,
                    "line": best_line,
                    "message": f"{label}: 'before' snippet found at {eff_rel}:{best_line}, too far from cited L{cited}",
                })
        return

    if not before_raw and (require_before or strict) and review.get("verdict") in ("bug", "risk") and review.get("line") is not None:
        errors.append({
            "code": "MISSING_BEFORE_SNIPPET",
            "review": label,
            "file": eff_rel,
            "line": review.get("line"),
            "message": f"{label}: bug/risk review at {eff_rel}:{review['line']} requires a verbatim 'before' source snippet under --strict-reviews",
        })


def _enclosing_symbols(syms: list[dict[str, Any]], rline: int | None) -> list[dict[str, Any]]:
    if rline is None:
        return []
    return sorted(
        (s for s in syms if int(s["line"]) <= rline <= int(s.get("end_line") or s["line"])),
        key=lambda s: (int(s.get("end_line") or s["line"]) - int(s["line"]), -int(s["line"])),
    )


def _match_target_symbols(syms: list[dict[str, Any]], target: str, stem: str) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    for s in syms:
        qual = _qual_sym_name(s)
        cands = {qual, str(s["name"]), str(s.get("id") or ""), f"{stem}.{qual}"}
        if "." not in qual:
            cands.add(f"{stem}.{s['name']}")
        if target in cands:
            matches.append(s)
    return matches


def _select_best_symbol(sym_matches: list[dict[str, Any]], rline: int | None) -> dict[str, Any]:
    msym = sym_matches[0]
    if rline is not None and len(sym_matches) > 1:
        for cand_s in sym_matches:
            cs = int(cand_s["line"])
            ce = int(cand_s.get("end_line") or cs)
            if cs - 2 <= rline <= ce:
                return cand_s
    return msym


def _try_enclosing_fallback(
    finfo: dict[str, Any],
    enclosing: list[dict[str, Any]],
    target: str,
    disk_lines: list[str] | None,
) -> str:
    if finfo.get("lang") == "python" or not enclosing:
        return ""
    enc0 = enclosing[0]
    enc_qual = _qual_sym_name(enc0)
    leaf = target.rsplit(".", 1)[-1]
    if not (target.startswith(enc_qual + ".") or "." not in target):
        return ""
    if disk_lines is not None:
        lo = max(0, int(enc0["line"]) - 1)
        hi = min(len(disk_lines), int(enc0.get("end_line") or enc0["line"]))
        if not any(leaf in ln for ln in disk_lines[lo:hi]):
            return ""
    return enc_qual


def _validate_review_target(
    review: dict[str, Any],
    label: str,
    target: str,
    matched_rel: str,
    eff_rel: str,
    rline: int | None,
    finfo: dict[str, Any],
    disk_lines: list[str] | None,
    *,
    strict: bool,
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    adjustments: list[dict[str, Any]],
) -> None:
    syms = finfo.get("symbols") or []
    routes = finfo.get("routes") or []
    enclosing = _enclosing_symbols(syms, rline)
    sym_matches = _match_target_symbols(syms, target, Path(matched_rel).stem)

    if sym_matches:
        msym = _select_best_symbol(sym_matches, rline)
        s_start = int(msym["line"])
        s_end = int(msym.get("end_line") or s_start)
        if rline is not None and s_end > s_start and not (s_start - 2 <= rline <= s_end):
            hint = ""
            if enclosing:
                enc0 = enclosing[0]
                hint = f"; L{rline} is inside '{_qual_sym_name(enc0)}' (L{enc0['line']}-{enc0.get('end_line', enc0['line'])})"
            issue = {
                "code": "LINE_OUTSIDE_TARGET",
                "review": label,
                "file": eff_rel,
                "line": rline,
                "message": f"{label}: line L{rline} is outside target '{_qual_sym_name(msym)}' (L{s_start}-{s_end}) in {eff_rel}{hint}",
            }
            (errors if strict else warnings).append(issue)
        return

    if any(target.lower() == str(rt.get("route") or "").lower() for rt in routes):
        return

    resolved_fb = _try_enclosing_fallback(finfo, enclosing, target, disk_lines)
    if resolved_fb:
        review["resolved_target"] = resolved_fb
        adjustments.append({
            "code": "TARGET_FALLBACK_ENCLOSING",
            "review": label,
            "file": eff_rel,
            "line": rline,
            "message": f"{label}: mapped '{target}' -> enclosing '{resolved_fb}' in {eff_rel}",
        })
        return

    if enclosing:
        enc0 = enclosing[0]
        hint = f" (L{rline} is inside '{_qual_sym_name(enc0)}' L{enc0['line']}-{enc0.get('end_line', enc0['line'])})"
    else:
        avail = [_qual_sym_name(s) for s in syms[:5]]
        hint = f" (available: {', '.join(avail)})" if avail else ""
    errors.append({
        "code": "TARGET_NOT_FOUND",
        "review": label,
        "file": eff_rel,
        "line": rline,
        "message": f"{label}: target '{target}' not found in {eff_rel}{hint}",
    })


def _find_dependency_cycle(dep_graph: dict[str, list[str]]) -> list[str]:
    state: dict[str, int] = {}
    stack: list[str] = []

    def dfs(node: str) -> list[str]:
        state[node] = 1
        stack.append(node)
        for nxt in dep_graph.get(node, ()):
            st = state.get(nxt, 0)
            if st == 1:
                idx = stack.index(nxt)
                return [*stack[idx:], nxt]
            if st == 0:
                cyc = dfs(nxt)
                if cyc:
                    return cyc
        stack.pop()
        state[node] = 2
        return []

    for code in sorted(dep_graph):
        if state.get(code, 0) == 0:
            found = dfs(code)
            if found:
                return found
    return []


def _validate_review_dependencies(reviews: list[dict[str, Any]], errors: list[dict[str, Any]]) -> None:
    known_codes = {str(r.get("code") or "").strip() for r in reviews if str(r.get("code") or "").strip()}
    dep_graph: dict[str, list[str]] = {}

    for idx, r in enumerate(reviews, 1):
        code = str(r.get("code") or "").strip()
        label = code or str(r.get("target") or f"#{idx}")
        rel = _norm_review_rel(r.get("file"))
        if r.get("_invalid_depends_on"):
            errors.append({
                "code": "INVALID_DEPENDS_ON",
                "review": label,
                "file": rel,
                "message": f"{label}: 'depends_on' must be a list of non-empty finding code strings",
            })
        raw_deps = r.get("depends_on")
        if not isinstance(raw_deps, list) or not raw_deps:
            continue
        valid_edges: list[str] = []
        for dep in raw_deps:
            dep_code = str(dep).strip()
            if not dep_code:
                continue
            if code and dep_code == code:
                errors.append({
                    "code": "SELF_DEPENDENCY",
                    "review": label,
                    "file": rel,
                    "message": f"{label}: finding cannot list itself in 'depends_on'",
                })
            elif dep_code not in known_codes:
                errors.append({
                    "code": "UNKNOWN_DEPENDS_ON",
                    "review": label,
                    "file": rel,
                    "message": f"{label}: 'depends_on' references unknown finding code '{dep_code}'",
                })
            else:
                valid_edges.append(dep_code)
        if code and valid_edges:
            dep_graph.setdefault(code, []).extend(valid_edges)

    cycle = _find_dependency_cycle(dep_graph)
    if cycle:
        errors.append({
            "code": "DEPENDENCY_CYCLE",
            "review": cycle[0],
            "file": "",
            "message": f"depends_on cycle detected: {' -> '.join(cycle)}",
        })


def validate_reviews(
    reviews: list[dict[str, Any]],
    graph_files: dict[str, Any] | None = None,
    project_root: Path | str | None = None,
    *,
    strict: bool = False,
    require_before: bool = False,
    snap_lines: bool = True,
    snap_window: int = 20,
) -> dict[str, Any]:
    """Validate review entries against ``code_graph`` symbols/routes and source files on disk."""
    root_path = Path(project_root) if project_root is not None else None
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    adjustments: list[dict[str, Any]] = []
    file_cache: dict[str, list[str] | None] = {}
    graph_keys = list(graph_files.keys()) if graph_files is not None else []

    for idx, r in enumerate(reviews, 1):
        if str(r.get("kind") or "").lower() in ("gap", "missing", "ghost"):
            continue
        label = str(r.get("code") or r.get("target") or f"#{idx}")
        rel = _norm_review_rel(r.get("file"))
        if not rel:
            continue

        matched_rel, eff_rel, disk_lines, missing = _resolve_review_file(
            rel, graph_files, graph_keys, root_path, file_cache
        )
        if missing:
            errors.append({
                "code": "FILE_NOT_FOUND",
                "review": label,
                "file": rel,
                "message": f"{label}: file '{rel}' not found",
            })
            continue

        _validate_before_snippet(
            r, label, eff_rel, disk_lines,
            strict=strict, require_before=require_before,
            snap_lines=snap_lines, snap_window=snap_window,
            errors=errors, warnings=warnings, adjustments=adjustments,
        )

        rline = _int_line(r.get("line"))
        max_lines = len(disk_lines) if disk_lines is not None else int((graph_files or {}).get(eff_rel, {}).get("lines") or 0)
        if rline is not None and max_lines > 0 and not (1 <= rline <= max_lines):
            errors.append({
                "code": "LINE_OUT_OF_RANGE",
                "review": label,
                "file": eff_rel,
                "line": rline,
                "message": f"{label}: line L{rline} out of range for {eff_rel} (1..{max_lines})",
            })
            continue

        target = str(r.get("target") or "").strip()
        if graph_files is not None and matched_rel is not None and target:
            _validate_review_target(
                r, label, target, matched_rel, eff_rel, rline, graph_files[matched_rel], disk_lines,
                strict=strict, errors=errors, warnings=warnings, adjustments=adjustments,
            )

    _validate_review_dependencies(reviews, errors)

    return {
        "errors": errors,
        "warnings": warnings,
        "adjustments": adjustments,
        "ok": not errors,
    }


def format_review_validation(res: dict[str, Any], *, strict: bool = False) -> list[str]:
    """Format validation errors and warnings for CLI stderr output."""
    lines: list[str] = []
    for err in res.get("errors") or []:
        lines.append(f"error: review {err['message']}")
    for warn in res.get("warnings") or []:
        prefix = "error" if strict and warn.get("code") == "LINE_OUTSIDE_TARGET" else "warning"
        lines.append(f"{prefix}: review {warn['message']}")
    return lines


def _resolve_mindmap_tree(input_path: str | Path | MindMapNode, title: str | None = None) -> tuple[MindMapNode, str]:
    if isinstance(input_path, MindMapNode):
        tree = input_path
        return tree, str(title or tree.label or "MindMap")
    in_file = Path(input_path)
    if not in_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    tree = MarkdownMindMapParser().parse_markdown(in_file.read_text(encoding="utf-8"))
    return tree, str(title or tree.label or in_file.stem.replace("_", " ").title())


def render_mindmap_html(input_path: str | Path | MindMapNode, title: str | None = None, lang: str = "en",
                        reviews: list[dict[str, Any]] | None = None, *, embed_data: bool = True) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for a Markdown outline or direct ``MindMapNode`` IR."""
    tree, map_title = _resolve_mindmap_tree(input_path, title)
    html = _fill(_asset("mindmap_template.html"), r"\{\{(TITLE|LANG|DATA_JSON|REVIEWS_JSON)\}\}", {
        "TITLE": escape(map_title, quote=True),
        "LANG": _lang(lang),
        "DATA_JSON": safe_json(tree) if embed_data else "null",
        "REVIEWS_JSON": safe_json(reviews or []) if embed_data else "[]",
    })
    return html, map_title


def build_mindmap(input_path: str | Path | MindMapNode, output_path: str | Path | None = None,
                  title: str | None = None, lang: str = "en",
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Markdown outline or ``MindMapNode`` IR -> standalone interactive mind map HTML."""
    html, _ = render_mindmap_html(input_path, title=title, lang=lang, reviews=reviews)
    if output_path is not None:
        out = Path(output_path)
    elif isinstance(input_path, MindMapNode):
        raise ValueError("output_path is required when rendering a MindMapNode directly")
    else:
        out = Path(input_path).with_suffix(".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def validate_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Check an architecture spec and repair what can be repaired (never trusts the input)."""
    if not isinstance(spec, dict):
        raise ValueError("Architecture spec must be a JSON object")
    zones = [z for z in spec.get("zones", []) if isinstance(z, dict) and z.get("id")]
    nodes = [n for n in spec.get("nodes", []) if isinstance(n, dict) and n.get("id")]
    if not nodes:
        raise ValueError("Architecture spec needs at least one node (\"nodes\": [{\"id\": ..., \"title\": ...}])")
    zone_ids = {z["id"] for z in zones}
    if any(n.get("zone_id") not in zone_ids for n in nodes):
        if "unassigned" not in zone_ids:
            zones.append({"id": "unassigned", "name": "Unassigned", "subtitle": "", "color": "#94A3B8"})
        for n in nodes:
            if n.get("zone_id") not in zone_ids:
                n["zone_id"] = "unassigned"
    node_ids = {n["id"] for n in nodes}
    edges = [e for e in spec.get("edges", []) if isinstance(e, dict)
             and e.get("from") in node_ids and e.get("to") in node_ids]
    scenarios = []
    for sc in spec.get("scenarios", []) or []:
        if isinstance(sc, dict) and sc.get("id") and sc.get("steps"):
            for step in sc["steps"]:
                step["active_nodes"] = [n for n in step.get("active_nodes", []) if n in node_ids]
                step["active_edges"] = [k for k in step.get("active_edges", [])
                                        if all(part in node_ids for part in k.split("->"))]
            scenarios.append(sc)
    return {**spec, "zones": zones, "nodes": nodes, "edges": edges, "scenarios": scenarios}


def render_archmap_html(spec: dict[str, Any], title: str | None = None,
                        reviews: list[dict[str, Any]] | None = None, *, embed_data: bool = True) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for an architecture spec."""
    spec = validate_spec(spec)
    name = str(spec.get("system_name") or title or "Architecture Map")
    version = str(spec.get("version") or "")
    resolved_title = str(title or name)
    html = _fill(_asset("archmap_template.html"), r"__(TITLE|LANG|SYSTEM_NAME|VERSION|ARCH_DATA_JSON|REVIEWS_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": _lang(str(spec.get("lang", "en"))),
        "SYSTEM_NAME": escape(name),
        "VERSION": escape(f"v{version}" if version and not version.startswith("v") else version),
        "ARCH_DATA_JSON": safe_json(spec) if embed_data else "null",
        "REVIEWS_JSON": safe_json(reviews or []) if embed_data else "[]",
    })
    return html, resolved_title


def build_archmap(spec: dict[str, Any], output_path: str | Path, title: str | None = None,
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Architecture spec (zones / nodes / edges / scenarios) -> standalone interactive HTML."""
    html, _ = render_archmap_html(spec, title=title, reviews=reviews)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def render_flow_html(flow_data: dict[str, Any], title: str | None = None,
                     reviews: list[dict[str, Any]] | None = None, *, embed_data: bool = True) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for a Visustin-style control-flow chart."""
    resolved_title = str(title or Path(str(flow_data.get("file", "FlowMap"))).name)
    html = _fill(_asset("flow_template.html"), r"__(TITLE|LANG|FLOW_DATA_JSON|REVIEWS_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": _lang(str(flow_data.get("lang", "en"))),
        "FLOW_DATA_JSON": safe_json(flow_data) if embed_data else "null",
        "REVIEWS_JSON": safe_json(reviews or []) if embed_data else "[]",
    })
    return html, resolved_title


def render_report_html(
    report_data: dict[str, Any],
    title: str | None = None,
    lang: str = "en",
    reviews: list[dict[str, Any]] | None = None,
    *,
    embed_data: bool = True,
) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for the interactive Audit & Transparency Report view."""
    resolved_title = str(title or report_data.get("title") or "Code Audit")
    eff_lang = _lang(lang or str(report_data.get("lang", "en")))
    html = _fill(_asset("report_template.html"), r"__(TITLE|LANG|REPORT_DATA_JSON|REVIEWS_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": eff_lang,
        "REPORT_DATA_JSON": safe_json(report_data, compact=True) if embed_data else "null",
        "REVIEWS_JSON": safe_json(reviews or [], compact=True) if embed_data else "[]",
    })
    return html, resolved_title


def build_report_html(
    report_data: dict[str, Any],
    output_path: str | Path,
    title: str | None = None,
    lang: str = "en",
    reviews: list[dict[str, Any]] | None = None,
) -> Path:
    """Write standalone interactive HTML Audit & Transparency Report."""
    html, _ = render_report_html(report_data, title=title, lang=lang, reviews=reviews, embed_data=True)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def build_unified(input_path: str | Path | MindMapNode | None, spec: dict[str, Any], output_path: str | Path,
                  title: str | None = None, lang: str = "en",
                  flow_data: dict[str, Any] | None = None,
                  reviews: list[dict[str, Any]] | None = None,
                  *,
                  report_data: dict[str, Any] | None = None) -> Path:
    """Combine architecture map + optional flow map + audit report (or mind map in merge mode) into one HTML studio."""
    validated_spec = validate_spec(spec)
    eff_lang = _lang(lang or str(validated_spec.get("lang", "en")))
    tree: MindMapNode | None = None
    mm_title = ""
    mindmap_html = ""
    if input_path is not None:
        tree, mm_title = _resolve_mindmap_tree(input_path, title)
        mindmap_html, _ = render_mindmap_html(tree, title=mm_title, lang=eff_lang, embed_data=False)
    has_flow = bool(flow_data and flow_data.get("functions"))
    archmap_html, _ = render_archmap_html(validated_spec, title=title, embed_data=False)
    flow_html = render_flow_html(flow_data, title=title, embed_data=False)[0] if (has_flow and flow_data) else ""
    resolved_title = str(title or validated_spec.get("system_name") or mm_title or "MindMap Design")
    report_html = (
        render_report_html(report_data, title=resolved_title, lang=eff_lang, embed_data=False)[0]
        if report_data is not None
        else ""
    )
    studio_data = {
        "reviews": reviews or [],
        "mindmap": tree,
        "archmap": validated_spec,
        "flow": flow_data if has_flow else None,
        "report": report_data,
    }
    html = _fill(
        _asset("unified_template.html"),
        r"__(TITLE|LANG|HAS_REVIEWS|STUDIO_DATA_JSON|MINDMAP_HTML_JSON|ARCHMAP_HTML_JSON|FLOW_HTML_JSON|REPORT_HTML_JSON)__",
        {
            "TITLE": escape(resolved_title, quote=True),
            "LANG": eff_lang,
            "HAS_REVIEWS": "true" if reviews else "false",
            "STUDIO_DATA_JSON": safe_json(studio_data, compact=True),
            "MINDMAP_HTML_JSON": safe_json(mindmap_html),
            "ARCHMAP_HTML_JSON": safe_json(archmap_html),
            "FLOW_HTML_JSON": safe_json(flow_html),
            "REPORT_HTML_JSON": safe_json(report_html),
        },
    )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
