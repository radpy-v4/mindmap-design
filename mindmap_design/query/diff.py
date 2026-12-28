"""git-diff impact analysis and dead-code candidates."""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

from ._base import _find_definitions, _resolve_file_matches, _stale_note, _symbol_fan_in, _symbol_id
from .basic import query_callers
from .overview import _module_bucket
from .relations import query_tests_for
from .traverse import _scope_for_symbol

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


def query_dead_code_candidates(data: dict[str, Any], *, limit: int = 100) -> dict[str, Any]:
    """Experimental opt-in list of symbols with zero observed callers (subject to dynamic dispatch caveats)."""
    files = data.get("files") or {}
    callers = data.get("callers") or {}
    callers_by_id = data.get("callers_by_id") or {}
    lim = max(1, min(200, int(limit)))

    candidates: list[dict[str, Any]] = []
    for rel, info in sorted(files.items()):
        if info.get("role") == "test":
            continue
        route_handlers = {str(r.get("handler") or "") for r in info.get("routes") or []}
        for sym in info.get("symbols") or []:
            name = sym["name"]
            if name.startswith("__") and name.endswith("__"):
                continue
            qual = _scope_for_symbol(sym)
            if qual in route_handlers or name in route_handlers:
                continue
            sid = _symbol_id(rel, sym)
            if callers_by_id.get(sid) or callers.get(name):
                continue
            candidates.append({
                "symbol_id": sid,
                "name": qual,
                "kind": sym["kind"],
                "file": rel,
                "line": int(sym["line"]),
            })

    shown = candidates[:lim]
    return {
        "kind": "dead_code_candidates",
        "experimental": True,
        "caveat": (
            "Heuristic only: symbols invoked via dynamic dispatch, pytest fixtures, decorators, "
            "CLI entry points, or external plugins may appear unreferenced."
        ),
        "total": len(candidates),
        "shown": len(shown),
        "truncated": len(candidates) > len(shown),
        "candidates": shown,
    }


def format_dead_code_candidates(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    lines = [
        f"Deneysel Kullanılmayan Sembol Adayları ({res['total']}):"
        if is_tr else f"Experimental Unreferenced Symbol Candidates ({res['total']}):",
        f"Uyarı: {res['caveat']}" if is_tr else f"Warning: {res['caveat']}",
    ]
    for c in res.get("candidates") or []:
        lines.append(f"  {c['symbol_id']} ({c['kind']} @ {c['file']}:{c['line']})")
    if res.get("truncated"):
        lines.append(f"... [truncated at {res['shown']} of {res['total']}]")
    return "\n".join(lines)
