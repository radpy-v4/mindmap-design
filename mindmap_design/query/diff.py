"""git-diff impact analysis and dead-code candidates."""

from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

from ..docs import FINDINGS_SCHEMA_VERSION, is_fresh_finding_stamp
from ..flow import analyze_python_source
from ..remediation import (
    build_finding_occ_map,
    index_reviews_by_finding_file,
    lookup_caller_shadow_findings,
    match_caller_shadow_finding,
)
from ..render import load_reviews
from ._base import _find_definitions, _resolve_file_matches, _stale_note, _symbol_fan_in, _symbol_id
from .basic import query_callers
from .dead_code import (  # noqa: F401
    find_orphaned_symbols_in_files,
    format_dead_code_candidates,
    query_dead_code_candidates,
)
from .overview import _module_bucket
from .relations import query_tests_for
from .traverse import _scope_for_symbol

_SHADOW_FLAGS = frozenset({"SWALLOWED_EXCEPTION", "FINALLY_OVERRIDES_EXIT", "INCONSISTENT_RETURN"})
MAX_SHADOW_SCAN_FILES = 25

# --------------------------------------------------------------------------- diff & dead-code candidates

_DIFF_FILE_RE = re.compile(r"^\+\+\+ (?:b/)?(.+)$")
_DIFF_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def _parse_unified_diff(diff_text: str) -> dict[str, list[tuple[int, int]]]:
    """Parse ``git diff --unified=0`` output into ``{rel_path: [(start_line, end_line), ...]}``."""
    changes: dict[str, list[tuple[int, int]]] = defaultdict(list)
    cur_file: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            raw = line[4:].strip()
            if raw == "/dev/null":
                cur_file = None
            else:
                if raw.startswith("b/"):
                    raw = raw[2:]
                cur_file = raw.replace("\\", "/")
        elif line.startswith("@@ ") and cur_file is not None:
            m = _DIFF_HUNK_RE.match(line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                if count == 0:
                    ln = max(1, start)
                    changes[cur_file].append((ln, ln))
                else:
                    lo = max(1, start)
                    changes[cur_file].append((lo, lo + count - 1))
    return dict(changes)


def _collect_git_paths(root: Path, base_str: str) -> dict[str, str]:
    """Collect ``{rel_path: status}`` via ``git diff --name-status`` and untracked files."""
    paths: dict[str, str] = {}
    ns = subprocess.run(
        ["git", "diff", "--name-status", "--no-color", base_str],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if ns.returncode == 0:
        for line in (ns.stdout or "").splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            code = parts[0].strip()
            if code.startswith(("R", "C")) and len(parts) >= 3:
                old_p = parts[1].replace("\\", "/")
                new_p = parts[2].replace("\\", "/")
                if code.startswith("R"):
                    paths[old_p] = "deleted"
                paths[new_p] = "renamed" if code.startswith("R") else "added"
            else:
                rel = parts[1].replace("\\", "/")
                status_map = {"D": "deleted", "A": "added", "M": "modified", "T": "modified"}
                paths[rel] = status_map.get(code[:1], "modified")
    if ".." not in base_str:
        ls = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        if ls.returncode == 0:
            for line in (ls.stdout or "").splitlines():
                rel = line.strip().replace("\\", "/")
                if rel and rel not in paths:
                    paths[rel] = "untracked"
    return paths


def _collect_fresh_cached_shadows(
    resolved_root: Path,
    caller_files: set[str],
    by_fn: dict[tuple[str, str], list[dict[str, Any]]],
) -> set[str]:
    sf_path = resolved_root / "mindmap-out" / "static_findings.json"
    if not sf_path.is_file() or sf_path.is_symlink():
        return set()
    try:
        payload = json.loads(sf_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return set()
    if not isinstance(payload, dict) or payload.get("version") != FINDINGS_SCHEMA_VERSION:
        return set()
    stamps = payload.get("file_stamps") or {}
    if not isinstance(stamps, dict):
        return set()
    fresh = {rel for rel in caller_files if is_fresh_finding_stamp(resolved_root, rel, stamps.get(rel))}
    if fresh:
        for f in payload.get("findings") or []:
            rel = str(f.get("file") or "")
            if rel in fresh and f.get("code") in _SHADOW_FLAGS:
                by_fn[(rel, str(f.get("function") or ""))].append(f)
    return fresh


def _load_caller_shadow_findings(
    root: Path,
    caller_files: set[str],
) -> tuple[dict[tuple[str, str], list[dict[str, Any]]], list[dict[str, Any]]]:
    """Load fresh ``_SHADOW_FLAGS`` for ``caller_files`` from ``static_findings.json`` or lightweight AST parse."""
    by_fn: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    if not caller_files:
        return by_fn, []

    resolved_root = root.resolve()
    reviews: list[dict[str, Any]] = []
    for rev_cand in (resolved_root / "reviews.json", resolved_root / "mindmap-out" / "reviews.json", resolved_root / "reviews"):
        if rev_cand.exists() and not rev_cand.is_symlink():
            try:
                reviews = load_reviews(rev_cand)
                if reviews:
                    break
            except (OSError, ValueError, json.JSONDecodeError):
                continue

    fresh_files = _collect_fresh_cached_shadows(resolved_root, caller_files, by_fn)
    to_parse = sorted(r for r in caller_files - fresh_files if r.lower().endswith((".py", ".pyw")))[:MAX_SHADOW_SCAN_FILES]
    for rel in to_parse:
        raw_p = resolved_root / rel
        try:
            if raw_p.is_symlink():
                continue
            p = raw_p.resolve()
            if p.is_symlink() or not p.is_relative_to(resolved_root) or not p.is_file():
                continue
            parsed = analyze_python_source(p.read_text(encoding="utf-8", errors="ignore"), filename=rel)
        except (OSError, SyntaxError, RecursionError, ValueError):
            continue
        for fn in parsed.get("functions") or []:
            for f in fn.get("findings") or []:
                if f.get("code") in _SHADOW_FLAGS:
                    by_fn[(rel, str(fn["name"]))].append({
                        "code": f["code"],
                        "file": rel,
                        "function": fn["name"],
                        "line": f["line"],
                        "fn_line": fn["line"],
                        "fn_end": fn["end_line"],
                        "risk_tier": f.get("risk_tier", "medium"),
                        "wrapped_calls": f.get("wrapped_calls") or [],
                        "try_line": int(f.get("try_line") or 0),
                        "try_end_line": int(f.get("try_end_line") or 0),
                    })
    return by_fn, reviews


def _detect_diff_side_effect_shadows(
    data: dict[str, Any],
    root: Path,
    changed_symbols: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect 1-2 hop upstream callers that wrap modified symbols inside swallowed-exception/exit-override blocks."""
    if not changed_symbols:
        return []
    files = data.get("files") or {}
    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    has_id_index = bool(callers_by_id or "callers_by_id" in data)
    hop2_cache: dict[str, list[dict[str, Any]]] = {}
    hop_links: list[tuple[dict[str, Any], str, str, int, int, str]] = []
    caller_py_files: set[str] = set()

    init_classes = {
        (cs["file"], cs["name"].rsplit(".", 1)[0])
        for cs in changed_symbols
        if "." in cs["name"] and cs["name"].rsplit(".", 1)[1] in ("__init__", "__new__", "__post_init__")
    }
    method_changed_by_class: dict[tuple[str, str], int] = defaultdict(int)
    for cs in changed_symbols:
        if cs.get("kind") == "method" and "." in cs["name"]:
            method_changed_by_class[(cs["file"], cs["name"].rsplit(".", 1)[0])] += int(cs.get("changed_lines") or 0)

    for cs in changed_symbols[:30]:
        if cs.get("kind") == "class":
            ckey = (cs["file"], cs["name"])
            if ckey not in init_classes and int(cs.get("changed_lines") or 0) <= method_changed_by_class.get(ckey, 0):
                continue
        bare_callee = cs["name"].rsplit(".", 1)[-1]
        is_method = cs.get("kind") == "method" or "." in cs["name"]
        c1_list = (callers_by_id.get(cs["symbol_id"]) or []) if (has_id_index and is_method) else (cs.get("callers") or [])
        for c1 in c1_list:
            c1_file = str(c1.get("file") or "")
            c1_fn = str(c1.get("caller") or "<module>")
            c1_line = int(c1.get("line") or 0)
            if not c1_file or (files.get(c1_file) or {}).get("role") == "test":
                continue
            if c1_file.lower().endswith((".py", ".pyw")):
                caller_py_files.add(c1_file)
                hop_links.append((cs, c1_file, c1_fn, c1_line, 1, bare_callee))
            if c1_fn == "<module>":
                continue
            c1_sid = f"{c1_file}::{c1_fn}"
            c2_entries = hop2_cache.get(c1_sid)
            if c2_entries is None:
                raw_c2 = callers_by_id.get(c1_sid)
                if raw_c2 is None and not has_id_index:
                    raw_c2 = callers_map.get(c1_fn) or callers_map.get(c1_fn.rsplit(".", 1)[-1])
                c2_entries = list(raw_c2 or [])[:8]
                hop2_cache[c1_sid] = c2_entries
            c1_bare = c1_fn.rsplit(".", 1)[-1]
            for c2 in c2_entries:
                c2_file = str(c2.get("file") or "")
                c2_fn = str(c2.get("caller") or "<module>")
                c2_line = int(c2.get("line") or 0)
                if c2_file and (files.get(c2_file) or {}).get("role") != "test" and c2_file.lower().endswith((".py", ".pyw")):
                    caller_py_files.add(c2_file)
                    hop_links.append((cs, c2_file, c2_fn, c2_line, 2, c1_bare))

    by_fn, reviews = _load_caller_shadow_findings(root, caller_py_files)
    if not by_fn:
        return []

    all_loaded = [f for vals in by_fn.values() for f in vals]
    ok_reviews = [r for r in reviews if str(r.get("verdict") or "").lower() == "ok" and r.get("file")]
    occ_map = build_finding_occ_map(all_loaded) if ok_reviews else None
    ok_by_file = index_reviews_by_finding_file(ok_reviews, set(caller_py_files)) if ok_reviews else {}

    warnings_out: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, int, str]] = set()
    for cs, c_file, c_fn, call_line, hop, called_bare in hop_links:
        for f in lookup_caller_shadow_findings(by_fn, c_file, c_fn):
            matched = match_caller_shadow_finding(f, call_line, called_bare, ok_by_file, occ_map, hop=hop)
            if matched is None:
                continue
            in_try, ok_code = matched
            f_code = str(f.get("code") or "")
            f_line = int(f.get("line") or 0)
            dedup_key = (cs["symbol_id"], c_file, c_fn, f_line, f_code)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            warnings_out.append({
                "changed_symbol": cs["symbol_id"],
                "changed_name": cs["name"],
                "caller_file": c_file,
                "caller_function": c_fn,
                "call_line": call_line,
                "finding_line": f_line,
                "flag": f_code,
                "risk_tier": str(f.get("risk_tier") or "medium"),
                "hop": hop,
                "direct_try_wrap": bool(in_try),
                "stale_ok": bool(ok_code),
                "review_code": ok_code,
            })

    risk_order = {"high": 0, "medium": 1, "low": 2}
    warnings_out.sort(key=lambda w: (
        not w["direct_try_wrap"],
        not w["stale_ok"],
        w["hop"],
        risk_order.get(w["risk_tier"], 1),
        w["caller_file"],
        w["finding_line"],
    ))
    return warnings_out


def _evaluate_declared_scope(
    data: dict[str, Any],
    declared: str,
    changed_files: list[str],
    changed_symbols: list[dict[str, Any]],
    *,
    deleted_files: list[str] | None = None,
    non_graph_files: list[dict[str, str]] | None = None,
    hub_threshold: int = 5,
) -> dict[str, Any]:
    """Compare diff's changed symbols/files against a comma-separated ``declared`` target list."""
    files = data.get("files") or {}
    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    tokens = [t.strip() for t in declared.split(",") if t.strip()]
    non_graph_paths = {item["file"] for item in (non_graph_files or [])}

    declared_files: set[str] = set()
    declared_non_graph: set[str] = set()
    declared_sym_ids: set[str] = set()
    normal_caller_scopes: set[tuple[str, str]] = set()
    hub_caller_scopes: set[tuple[str, str]] = set()
    unknown_declared: list[str] = []

    for tok in tokens:
        norm = tok.replace("\\", "/").lstrip("./")
        matched_any = False
        if norm in files:
            declared_files.add(norm)
            matched_any = True
        elif norm in non_graph_paths:
            declared_non_graph.add(norm)
            matched_any = True
        elif "/" in norm or "." in norm:
            fmatches = _resolve_file_matches(files, norm)
            if fmatches:
                declared_files.update(fmatches)
                matched_any = True
            ng_matches = [p for p in non_graph_paths if norm.lower() in p.lower()]
            if ng_matches:
                declared_non_graph.update(ng_matches)
                matched_any = True

        defs = _find_definitions(files, tok)
        if defs:
            matched_any = True
            for rel, sym in defs:
                sid = _symbol_id(rel, sym)
                declared_sym_ids.add(sid)
                fan_in = _symbol_fan_in(data, sid, sym["name"])
                c_list = callers_by_id.get(sid) if (callers_by_id or "callers_by_id" in data) else callers_map.get(sym["name"], [])
                dest = hub_caller_scopes if fan_in >= hub_threshold else normal_caller_scopes
                for c in c_list or []:
                    dest.add((c["file"], c.get("caller", "<module>")))

        if not matched_any:
            unknown_declared.append(tok)

    in_scope: list[str] = []
    out_of_scope: list[str] = []
    out_of_scope_hub_callers: list[str] = []
    in_scope_files: set[str] = set(declared_files)

    for cs in changed_symbols:
        sid = cs["symbol_id"]
        scope_key = (cs["file"], cs["name"])
        if sid in declared_sym_ids or cs["file"] in declared_files or scope_key in normal_caller_scopes:
            in_scope.append(sid)
            in_scope_files.add(cs["file"])
        elif scope_key in hub_caller_scopes:
            out_of_scope_hub_callers.append(sid)
        else:
            out_of_scope.append(sid)

    undeclared_files = [f for f in changed_files if f not in in_scope_files]
    for df in deleted_files or []:
        if df not in in_scope_files and df not in undeclared_files:
            undeclared_files.append(df)
    undeclared_non_graph_files = [
        item for item in (non_graph_files or []) if item["file"] not in declared_non_graph
    ]
    return {
        "declared": tokens,
        "in_scope": in_scope,
        "out_of_scope": out_of_scope,
        "out_of_scope_hub_callers": out_of_scope_hub_callers,
        "undeclared_files": undeclared_files,
        "undeclared_non_graph_files": undeclared_non_graph_files,
        "unknown_declared": unknown_declared,
    }


def query_diff(
    data: dict[str, Any],
    project_root: Path,
    base: str = "HEAD",
    *,
    limit: int = 40,
    declared: str | None = None,
) -> dict[str, Any]:
    """Map read-only ``git diff`` changed line ranges to impacted symbols, callers, modules, and tests."""
    base_str = str(base or "").strip()
    if not base_str:
        raise ValueError("'base' must not be empty")
    if base_str.startswith("-"):
        raise ValueError(f"invalid git base ref '{base_str}': must not start with '-'")
    root = project_root.resolve()
    cmd = ["git", "diff", "--unified=0", "--no-color", base_str]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("git executable not found; install git to use mindmap diff") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"git diff timed out after 15s for base '{base_str}'") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"git diff failed (exit {proc.returncode}): {err or 'not a git repository or invalid base'}")

    hunks = _parse_unified_diff(proc.stdout or "")
    git_paths = _collect_git_paths(root, base_str)
    files = data.get("files") or {}
    lim = max(1, min(200, int(limit)))

    deleted_files = sorted(p for p, st in git_paths.items() if st == "deleted" and p in files)
    non_graph_files = [
        {"file": p, "status": git_paths[p]}
        for p in sorted(git_paths)
        if p not in files
    ][:lim]

    changed_files: list[str] = []
    changed_symbols: list[dict[str, Any]] = []
    affected_modules: set[str] = set()
    related_tests_map: dict[str, dict[str, Any]] = {}

    for rel in sorted(hunks):
        ranges = hunks[rel]
        if rel not in files:
            continue
        changed_files.append(rel)
        affected_modules.add(_module_bucket(rel))
        info = files[rel]
        for sym in info.get("symbols") or []:
            sline = int(sym["line"])
            eline = int(sym.get("end_line", sline))
            overlap_count = 0
            for lo, hi in ranges:
                if lo <= eline and hi >= sline:
                    overlap_count += min(hi, eline) - max(lo, sline) + 1
            if overlap_count <= 0:
                continue
            sid = _symbol_id(rel, sym)
            qual = _scope_for_symbol(sym)
            callers_res = query_callers(data, sid, limit=25)
            caller_entries = (callers_res.get("groups") or [{}])[0].get("callers") or [] if callers_res.get("groups") else []
            exact_cnt = sum(1 for c in caller_entries if c.get("confidence") == "exact")
            total_cnt = (callers_res.get("groups") or [{}])[0].get("total", len(caller_entries)) if callers_res.get("groups") else 0
            tests_res = query_tests_for(data, sid, limit=15)
            for t in tests_res.get("tests") or []:
                tfile = t["file"]
                if tfile not in related_tests_map:
                    related_tests_map[tfile] = t
            changed_symbols.append({
                "symbol_id": sid,
                "name": qual,
                "kind": sym["kind"],
                "file": rel,
                "line": sline,
                "end_line": eline,
                "changed_lines": overlap_count,
                "exact_callers": exact_cnt,
                "total_callers": total_cnt,
                "callers": caller_entries[:10],
            })

    changed_symbols.sort(
        key=lambda s: (-s["exact_callers"], -s["total_callers"], -s["changed_lines"], s["file"], s["line"])
    )
    shown_syms = changed_symbols[:lim]
    related_tests = sorted(related_tests_map.values(), key=lambda t: (t.get("confidence") != "exact", t["file"]))[:lim]
    side_effect_warnings = _detect_diff_side_effect_shadows(data, root, changed_symbols)[:lim]
    orphaned_symbols = find_orphaned_symbols_in_files(data, root, changed_files, limit=min(lim, 20))

    out: dict[str, Any] = {
        "kind": "diff",
        "base": base_str,
        "graph_digest": str(data.get("graph_digest") or ""),
        "changed_files": changed_files,
        "deleted_files": deleted_files,
        "non_graph_files": non_graph_files,
        "total_changed_symbols": len(changed_symbols),
        "changed_symbols": shown_syms,
        "affected_modules": sorted(affected_modules),
        "related_tests": related_tests,
        "side_effect_warnings": side_effect_warnings,
        "orphaned_symbols": orphaned_symbols,
        "truncated": len(changed_symbols) > len(shown_syms),
        "stale": bool(data.get("_stale")),
    }
    if declared is not None and str(declared).strip():
        out["declared_check"] = _evaluate_declared_scope(
            data,
            str(declared),
            changed_files,
            changed_symbols,
            deleted_files=deleted_files,
            non_graph_files=non_graph_files,
        )
    return out


def format_diff_result(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    stale = _stale_note(res, lang=lang)
    syms = res.get("changed_symbols") or []
    files = res.get("changed_files") or []
    mods = res.get("affected_modules") or []
    tests = res.get("related_tests") or []
    digest = str(res.get("graph_digest") or "")
    digest_part = f", digest={digest}" if digest else ""
    lines = [
        f"Diff Impact (base={res['base']}{digest_part}): {len(files)} file(s), {res.get('total_changed_symbols', len(syms))} symbol(s)"
        if not is_tr else
        f"Değişiklik Etkisi (taban={res['base']}{digest_part}): {len(files)} dosya, {res.get('total_changed_symbols', len(syms))} sembol"
    ]
    if mods:
        lines.append(("Etkilenen modüller: " if is_tr else "Affected modules: ") + ", ".join(mods))
    if not syms:
        lines.append("Değişen sembol bulunamadı." if is_tr else "No changed symbols matched in code graph.")
    else:
        lines.append("Değişen semboller (risk sırası):" if is_tr else "Changed symbols (risk-ranked):")
        for s in syms:
            lines.append(
                f"  {s['symbol_id']} ({s['kind']} @ {s['file']}:{s['line']}-{s['end_line']}) "
                f"| +{s['changed_lines']}L | callers={s['total_callers']} (exact={s['exact_callers']})"
            )
            for c in s.get("callers") or []:
                conf = f" [{c['confidence']}]" if c.get("confidence") else ""
                lines.append(f"    <- {c['file']}:{c['line']} ({c.get('caller', '<module>')}){conf}")
    if tests:
        lines.append(f"İlgili testler ({len(tests)}):" if is_tr else f"Related tests ({len(tests)}):")
        for t in tests:
            lines.append(f"  {t['file']} [{t.get('confidence', 'name-only')}]")
    shadows = res.get("side_effect_warnings") or []
    if shadows:
        lines.append(
            f"⚠️ Yan Etki Gölgesi — Üst Katman Hata Yutma Riski ({len(shadows)}):"
            if is_tr else
            f"⚠️ Side-Effect Shadow — Upstream Exception-Swallowing Risk ({len(shadows)}):"
        )
        for w in shadows:
            stale_tag = (
                f" [BAYAT OK: {w['review_code']} — yeniden doğrula]"
                if (is_tr and w.get("stale_ok"))
                else (f" [STALE OK: {w['review_code']} — re-verify]" if w.get("stale_ok") else "")
            )
            wrap_note = (
                "doğrudan try bloğu içinde çağırıyor" if (is_tr and w.get("direct_try_wrap"))
                else ("çağıran fonksiyonda" if is_tr
                      else ("directly inside try block" if w.get("direct_try_wrap") else "in caller function"))
            )
            hop_note = f" ({w['hop']}-hop)" if w.get("hop", 1) > 1 else ""
            lines.append(
                f"  ! {w['caller_file']}:{w['finding_line']} ({w['caller_function']}){hop_note} [{w['flag']}] "
                f"<- {w['changed_name']} @ L{w['call_line']} ({wrap_note}){stale_tag}"
            )
    orphans = res.get("orphaned_symbols") or []
    if orphans:
        lines.append(
            f"🧹 Değişen Dosyalarda Çağrısız / Yetim Semboller ({len(orphans)}):"
            if is_tr else
            f"🧹 Unreferenced / Orphaned Symbols in Changed Files ({len(orphans)}):"
        )
        for o in orphans:
            if o.get("classification") == "test_only":
                t_refs = ", ".join(o.get("test_callers") or [])
                tag = f" [yalnızca test: {t_refs}]" if is_tr else f" [test-only: {t_refs}]"
            else:
                tag = " [hiç referans yok]" if is_tr else " [unreferenced]"
            lines.append(f"  - {o['symbol_id']} ({o['kind']} @ {o['file']}:{o['line']}){tag}")
    deleted = res.get("deleted_files") or []
    if deleted:
        lines.append(
            f"Silinen graf dosyaları ({len(deleted)}): {', '.join(deleted)}"
            if is_tr else f"Deleted graph files ({len(deleted)}): {', '.join(deleted)}"
        )
    non_graph = res.get("non_graph_files") or []
    if non_graph:
        ng_txt = ", ".join(f"{x['file']} [{x['status']}]" for x in non_graph)
        lines.append(
            f"Graf dışı dosyalar ({len(non_graph)}): {ng_txt}"
            if is_tr else f"Non-graph files ({len(non_graph)}): {ng_txt}"
        )
    if res.get("truncated"):
        lines.append(f"... [truncated at {len(syms)} symbols]")
    dc = res.get("declared_check")
    if dc:
        lines.append("İlan Kapsam Kontrolü:" if is_tr else "Declared Scope Check:")
        lines.append(f"  in_scope ({len(dc['in_scope'])}): {', '.join(dc['in_scope']) or '(none)'}")
        lines.append(f"  out_of_scope ({len(dc['out_of_scope'])}): {', '.join(dc['out_of_scope']) or '(none)'}")
        if dc["out_of_scope_hub_callers"]:
            lines.append(
                f"  out_of_scope_hub_callers ({len(dc['out_of_scope_hub_callers'])}): "
                + ", ".join(dc["out_of_scope_hub_callers"])
            )
        if dc["undeclared_files"]:
            lines.append(f"  undeclared_files ({len(dc['undeclared_files'])}): {', '.join(dc['undeclared_files'])}")
        if dc.get("undeclared_non_graph_files"):
            ng_undec = ", ".join(f"{x['file']} [{x['status']}]" for x in dc["undeclared_non_graph_files"])
            lines.append(f"  undeclared_non_graph_files ({len(dc['undeclared_non_graph_files'])}): {ng_undec}")
        if dc["unknown_declared"]:
            lines.append(f"  unknown_declared: {', '.join(dc['unknown_declared'])}")
    return "\n".join(lines) + stale

