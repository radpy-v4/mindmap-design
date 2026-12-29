"""Deterministic topological remediation planner for multi-module audits (roadmap B1)."""

from __future__ import annotations

import heapq
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from .config import Config
from .modules import OTHER_LAYER, detect_layer, module_edges, module_of_file

_CORE_FIRST_LAYER_RANK = {
    "persistence": 0,
    "domain": 1,
    "application": 2,
    "other": 3,
    "presentation": 4,
    "tooling": 5,
}
_VERDICT_RANK = {"bug": 0, "risk": 1, "info": 2}
_ACTIONABLE_VERDICTS = frozenset({"bug", "risk"})
MAX_MERMAID_NODES = 36

PLAN_TEXT = {
    "en": {
        "heading": "Deterministic Remediation Plan",
        "intro": (
            "Ordered topologically so core/high-fan-in contracts are stabilized before downstream callers "
            "(explicit `depends_on` overrides structural edges for caller-prep migrations)."
        ),
        "flow_h": "Remediation Dependency Flow",
        "matrix_h": "Cross-Module Impact Matrix",
        "waves_h": "Phase & Topological Fix Order",
        "col_step": "#",
        "col_code": "Code",
        "col_sev": "Severity",
        "col_role": "Node Role",
        "col_mod": "Module",
        "col_target": "Location / Target",
        "col_prereq": "Prerequisites",
        "col_phase": "Phase / Wave",
        "col_fanin": "Fan-In (File / Sym)",
        "col_imp_mods": "Impacted Modules",
        "col_imp_findings": "Downstream Findings",
        "wave_core": "Wave 1: Core & High-Fan-In Hubs",
        "wave_service": "Wave 2: Application & Services",
        "wave_leaf": "Wave 3: Presentation & Leaf Modules",
        "role_hub": "🔴 HUB",
        "role_service": "🟡 SERVICE",
        "role_leaf": "🟢 LEAF",
        "sev_bug": "🔴 Critical",
        "sev_risk": "🟡 Medium",
        "shadows_h": "⚠️ Post-Fix Side-Effect Shadows (Upstream Exception Swallowing)",
        "shadows_intro": (
            "These upstream callers contain silent exception/return handlers around the findings below. "
            "Re-verify them (even if previously marked `ok`) so newly raised exceptions are not silently swallowed."
        ),
        "col_caller": "Upstream Caller",
        "col_shadow_flag": "Caller Flag",
        "col_shadow_note": "Side-Effect Note",
        "shadow_direct": "Direct `try` wrap around call",
        "shadow_fn": "Inside calling function",
        "shadow_stale_ok": "⚠️ Stale `ok` ({code}) — re-verify",
        "tour_name": "🐞 Remediation Tour",
        "tour_badge": "Fix Order",
        "tour_desc": "Walk modules with open findings in topological remediation order (core hubs -> callers).",
        "tour_step": "Wave {step}: fix {codes} in {mod} ({count} open finding(s)).",
    },
    "tr": {
        "heading": "Deterministik Düzeltme Planı (Remediation Plan)",
        "intro": (
            "Çekirdek ve yüksek fan-in sözleşmeleri üst çağırıcıları kırmadan önce sabitlenecek şekilde "
            "topolojik olarak sıralanmıştır (açık `depends_on` bağları çağırıcı hazırlığı için yapısal sırayı ezer)."
        ),
        "flow_h": "İlişkisel Düzeltme Akışı",
        "matrix_h": "Çapraz Modül Etki Matrisi",
        "waves_h": "Faz / Dalga Öncelik ve Düzeltme Sırası",
        "col_step": "#",
        "col_code": "Kod",
        "col_sev": "Önem",
        "col_role": "Rol",
        "col_mod": "Modül",
        "col_target": "Konum / Hedef",
        "col_prereq": "Ön Koşullar",
        "col_phase": "Faz / Dalga",
        "col_fanin": "Fan-In (Dosya / Sembol)",
        "col_imp_mods": "Etkilenen Modüller",
        "col_imp_findings": "Alt Bulgular",
        "wave_core": "Dalga 1: Çekirdek & Yüksek Fan-In Hub'lar",
        "wave_service": "Dalga 2: Uygulama & Servis Katmanı",
        "wave_leaf": "Dalga 3: Sunum & Yaprak Modüller",
        "role_hub": "🔴 ÇEKİRDEK",
        "role_service": "🟡 SERVİS",
        "role_leaf": "🟢 YAPRAK",
        "sev_bug": "🔴 Kritik",
        "sev_risk": "🟡 Orta",
        "shadows_h": "⚠️ Güncelleme Sonrası Yan Etki Gölgeleri (Üst Katman Hata Yutma Kontrolü)",
        "shadows_intro": (
            "Aşağıdaki düzeltmeleri çağıran üst katmanlarda sessiz istisna/çıkış yakalayıcıları bulunuyor. "
            "Daha önce `ok` verilmiş olsa bile yeni fırlatılacak hataların yutulmaması için yeniden doğrulayın."
        ),
        "col_caller": "Üst Çağırıcı",
        "col_shadow_flag": "Yakalayıcı Bayrak",
        "col_shadow_note": "Yan Etki Notu",
        "shadow_direct": "Çağrıyı doğrudan `try` bloğu içinde sarıyor",
        "shadow_fn": "Çağıran fonksiyon içinde",
        "shadow_stale_ok": "⚠️ Bayat `ok` ({code}) — yeniden doğrula",
        "tour_name": "🐞 Düzeltme Turu",
        "tour_badge": "Düzeltme Sırası",
        "tour_desc": "Açık bulgulu modülleri topolojik düzeltme sırasıyla (çekirdek hub -> çağırıcılar) gezin.",
        "tour_step": "Adım {step}: {mod} modülünde {codes} düzeltilir ({count} açık bulgu).",
    },
}


def _norm_rel(raw: Any) -> str:
    rel = str(raw or "").replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def build_finding_occ_map(findings: list[dict[str, Any]]) -> dict[tuple[str, str, str], list[int]]:
    """Map ``(file, function, FLAG_CODE)`` to sorted line numbers for collision-free review matching."""
    occ: dict[tuple[str, str, str], list[int]] = {}
    for f in findings:
        key = (str(f.get("file") or ""), str(f.get("function") or ""), str(f.get("code") or "").strip().upper())
        occ.setdefault(key, []).append(int(f.get("line") or 0))
    for lines in occ.values():
        lines.sort()
    return occ


def index_reviews_by_finding_file(
    reviews: list[dict[str, Any]] | None,
    finding_files: set[str] | list[str],
) -> dict[str, list[dict[str, Any]]]:
    """Pre-index ``reviews`` by exact/suffix-matched ``finding_files`` so matching is O(1) per finding."""
    valid = [r for r in (reviews or []) if _norm_rel(r.get("file"))]
    if not valid or not finding_files:
        return {}
    unique_files = sorted(set(finding_files))
    by_exact: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_name: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    suffix_revs: list[tuple[str, dict[str, Any]]] = []
    for r in valid:
        rf = _norm_rel(r.get("file"))
        by_exact[rf].append(r)
        base = rf.rsplit("/", 1)[-1]
        by_name[base].append((rf, r))
        if "/" in rf:
            suffix_revs.append((rf, r))

    indexed: dict[str, list[dict[str, Any]]] = {}
    for ff in unique_files:
        hits: list[dict[str, Any]] = list(by_exact.get(ff) or ())
        seen_ids = {id(r) for r in hits}
        base = ff.rsplit("/", 1)[-1]
        for rf, r in by_name.get(base) or ():
            if id(r) not in seen_ids and (ff.endswith("/" + rf) or rf.endswith("/" + ff)):
                seen_ids.add(id(r))
                hits.append(r)
        for rf, r in suffix_revs:
            if id(r) not in seen_ids and rf.endswith("/" + ff):
                seen_ids.add(id(r))
                hits.append(r)
        if hits:
            indexed[ff] = hits
    return indexed


def review_matches_finding(
    finding: dict[str, Any],
    review: dict[str, Any],
    *,
    occ_map: dict[tuple[str, str, str], list[int]] | None = None,
    file_already_matched: bool = False,
) -> bool:
    """Match a review to a static finding by file + target/line, narrowed by ``flag``, ``line``, and ``occurrence``."""
    ff = str(finding.get("file") or "")
    if not file_already_matched:
        rf = _norm_rel(review.get("file"))
        if not rf or not (rf == ff or rf.endswith("/" + ff) or ff.endswith("/" + rf)):
            return False

    rflag = str(review.get("flag") or "").strip().upper()
    fflag = str(finding.get("code") or "").strip().upper()
    if rflag and rflag != fflag:
        return False

    target = str(review.get("resolved_target") or review.get("target") or "")
    fn = str(finding.get("function") or "")
    target_ok = bool(target) and (target == fn or target.endswith("." + fn) or fn.endswith("." + target))
    rline = review.get("line")
    rline_int = rline if isinstance(rline, int) and not isinstance(rline, bool) else None
    fn_line = int(finding.get("fn_line") or finding.get("line") or 0)
    fn_end = int(finding.get("fn_end") or fn_line)
    line_in_fn = rline_int is not None and fn_line <= rline_int <= fn_end
    if target:
        class_match = fn.startswith(target + ".") and line_in_fn
        if not (target_ok or class_match):
            return False
    elif not line_in_fn:
        return False

    fline = int(finding.get("line") or 0)
    lines_for_code = (occ_map or {}).get((ff, fn, fflag)) or [fline]

    rocc = review.get("occurrence")
    if isinstance(rocc, int) and not isinstance(rocc, bool) and rocc >= 1:
        occ_idx = (lines_for_code.index(fline) + 1) if fline in lines_for_code else (sum(1 for ln in lines_for_code if ln <= fline) or 1)
        return occ_idx == rocc

    if rline_int is not None:
        if rflag:
            if rline_int == fline:
                return True
            if len(lines_for_code) > 1:
                best = min(lines_for_code, key=lambda ln: abs(ln - rline_int))
                return abs(best - rline_int) <= 2 and fline == best
            return abs(fline - rline_int) <= 2 or rline_int == fn_line
        if len(lines_for_code) > 1 and rline_int != fn_line:
            best = min(lines_for_code, key=lambda ln: abs(ln - rline_int))
            if abs(best - rline_int) <= 2:
                return fline == best
    return True


def lookup_caller_shadow_findings(
    by_fn: dict[tuple[str, str], list[dict[str, Any]]],
    caller_file: str,
    caller_fn: str,
) -> list[dict[str, Any]]:
    """Return shadow findings for ``(caller_file, caller_fn)``, matching ``Class.method`` when ``caller_fn`` is bare."""
    hits = by_fn.get((caller_file, caller_fn))
    if hits:
        return hits
    if "." not in caller_fn:
        suffix = "." + caller_fn
        for (kf, kfn), vals in by_fn.items():
            if kf == caller_file and kfn.endswith(suffix):
                return vals
    return []


def match_caller_shadow_finding(
    finding: dict[str, Any],
    call_line: int,
    called_bare: str,
    ok_by_file: dict[str, list[dict[str, Any]]],
    occ_map: dict[tuple[str, str, str], list[int]] | None,
    *,
    hop: int = 1,
) -> tuple[bool, str] | None:
    """Check whether ``finding`` shadows a call at ``call_line``; return ``(in_try, stale_ok_code)`` or ``None``."""
    f_code = str(finding.get("code") or "")
    f_line = int(finding.get("line") or 0)
    try_lo = int(finding.get("try_line") or 0)
    try_hi = int(finding.get("try_end_line") or f_line)
    if try_lo > 0 and call_line > 0:
        in_try = try_lo <= call_line <= try_hi
    else:
        wrapped = {str(w).rsplit(".", 1)[-1] for w in (finding.get("wrapped_calls") or [])}
        in_try = bool(called_bare and called_bare in wrapped)
    if hop == 2 and not (in_try and f_code in ("SWALLOWED_EXCEPTION", "FINALLY_OVERRIDES_EXIT")):
        return None
    if f_code == "SWALLOWED_EXCEPTION" and not in_try and (f_line < call_line or (try_lo > 0 and call_line > 0)):
        return None
    c_file = str(finding.get("file") or "")
    ok_code = next(
        (
            str(r.get("code") or "ok")
            for r in (ok_by_file.get(c_file) or ())
            if review_matches_finding(finding, r, occ_map=occ_map, file_already_matched=True)
        ),
        "",
    )
    return in_try, ok_code


def _cell(value: Any) -> str:
    return " ".join(str(value or "").replace("|", "\\|").split())


_ENTRY_BASENAMES = frozenset({
    "main.py", "app.py", "cli.py", "__main__.py", "manage.py", "server.py", "wsgi.py", "asgi.py",
})


def _is_entry_file(rel: str) -> bool:
    return bool(rel) and Path(rel).name.lower() in _ENTRY_BASENAMES


def _p80_threshold(values: list[int], floor: int) -> int:
    nz = sorted(v for v in values if v > 0)
    if not nz:
        return floor
    p80 = nz[min(len(nz) - 1, int(0.8 * len(nz)))]
    return max(floor, p80)


def classify_file_role(
    file_fan_in: int,
    symbol_fan_in: int = 0,
    impacted_modules: int = 0,
    *,
    is_entry: bool = False,
    hub_threshold: int | None = None,
    sym_hub_threshold: int | None = None,
) -> str:
    """Classify a file/finding node into ``'hub'``, ``'service'``, or ``'leaf'``."""
    if file_fan_in <= 0 or (is_entry and file_fan_in <= 1):
        return "leaf"
    eff_hub = max(3, hub_threshold) if hub_threshold is not None else 3
    eff_sym = max(5, sym_hub_threshold) if sym_hub_threshold is not None else 5
    if file_fan_in >= eff_hub or symbol_fan_in >= eff_sym or impacted_modules >= 2:
        return "hub"
    return "service"


def _match_graph_file(rel: str, files: dict[str, Any]) -> str:
    if not rel or not files:
        return rel
    if rel in files:
        return rel
    hits = [k for k in files if k.endswith("/" + rel) or rel.endswith("/" + k)]
    return hits[0] if len(hits) == 1 else rel


def _build_reverse_reachability(edges: list[Any]) -> tuple[dict[str, set[str]], dict[str, int]]:
    """Build ``callee -> set_of_transitive_callers`` (bounded BFS) and direct incoming file fan-in."""
    rev_adj: dict[str, set[str]] = defaultdict(set)
    for item in edges:
        if len(item) >= 2 and item[0] != item[1]:
            src, dst = str(item[0]), str(item[1])
            rev_adj[dst].add(src)
    direct_fan_in = {f: len(callers) for f, callers in rev_adj.items()}
    transitive: dict[str, set[str]] = {}
    for start in list(rev_adj):
        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        while queue:
            cur, depth = queue.popleft()
            if depth >= 4:
                continue
            for caller in rev_adj.get(cur, ()):
                if caller != start and caller not in visited:
                    visited.add(caller)
                    queue.append((caller, depth + 1))
        transitive[start] = visited
    return transitive, direct_fan_in


def _symbol_fan_in(
    rel: str,
    target: str,
    files: dict[str, Any],
    callers_by_id: dict[str, Any],
    callers_map: dict[str, Any],
    trunc_by_id: dict[str, Any],
) -> int:
    if not target:
        return 0
    finfo = files.get(rel) or {}
    best = 0
    for sym in finfo.get("symbols") or []:
        qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else str(sym["name"])
        sid = str(sym.get("id") or f"{rel}::{qual}")
        if target in (qual, str(sym["name"]), sid):
            exact_n = max(len(callers_by_id.get(sid) or []), int(trunc_by_id.get(sid) or 0))
            best = max(best, exact_n)
    if best == 0:
        bare = target.rsplit(".", 1)[-1]
        best = len(callers_map.get(bare) or [])
    return best


def _can_reach(adj: dict[str, set[str]], start: str, goal: str) -> bool:
    if start == goal:
        return True
    seen: set[str] = {start}
    queue: deque[str] = deque([start])
    while queue:
        cur = queue.popleft()
        for nxt in adj.get(cur, ()):
            if nxt == goal:
                return True
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return False


def _default_wave_label(role: str, layer_id: str, t: dict[str, str]) -> str:
    if role == "hub" or layer_id in ("persistence", "domain"):
        return t["wave_core"]
    if role == "leaf" or layer_id in ("presentation", "tooling"):
        return t["wave_leaf"]
    return t["wave_service"]


def _mermaid_safe_id(code: str, idx: int) -> str:
    clean = re.sub(r"[^A-Za-z0-9_]", "_", code).strip("_")
    return f"F_{idx}_{clean}" if clean else f"F_{idx}"


def _mermaid_label(step_no: int, item: dict[str, Any], t: dict[str, str]) -> str:
    role_map = {"hub": t["role_hub"], "service": t["role_service"], "leaf": t["role_leaf"]}
    role_badge = role_map.get(item["role"], t["role_service"])
    target_short = item["target"] or Path(item["file"]).name or item["code"]
    if len(target_short) > 34:
        target_short = target_short[:31] + "..."
    raw = f"{step_no}. {item['code']} ({role_badge})\\n{target_short}"
    return raw.replace('"', "'").replace("<", "").replace(">", "")


def _build_mermaid(
    steps: list[dict[str, Any]],
    explicit_edges: list[tuple[str, str]],
    structural_edges: list[tuple[str, str]],
    t: dict[str, str],
) -> str:
    shown = steps[:MAX_MERMAID_NODES]
    id_map = {s["code"]: _mermaid_safe_id(s["code"], s["step"]) for s in shown}
    lines = ["flowchart TD"]
    for s in shown:
        nid = id_map[s["code"]]
        lbl = _mermaid_label(s["step"], s, t)
        lines.append(f'  {nid}["{lbl}"]')
    shown_codes = set(id_map)
    added_pairs: set[tuple[str, str]] = set()
    for src, dst in explicit_edges:
        if src in shown_codes and dst in shown_codes and (src, dst) not in added_pairs:
            added_pairs.add((src, dst))
            lines.append(f"  {id_map[src]} --> {id_map[dst]}")
    for src, dst in structural_edges:
        if src in shown_codes and dst in shown_codes and (src, dst) not in added_pairs:
            added_pairs.add((src, dst))
            lines.append(f"  {id_map[src]} -.-> {id_map[dst]}")
    if not added_pairs and len(shown) >= 2:
        # Chain waves sequentially when findings have no direct edges between them
        for a, b in zip(shown, shown[1:]):
            if a["wave"] != b["wave"]:
                lines.append(f"  {id_map[a['code']]} -.-> {id_map[b['code']]}")
    return "\n".join(lines)


def _prepare_actionable_items(
    reviews: list[dict[str, Any]],
    files: dict[str, Any],
    owner: dict[str, str],
    mod_by_id: dict[str, dict[str, Any]],
    layer_by_mod: dict[str, tuple[str, str, str, str]],
    trans_callers: dict[str, set[str]],
    direct_fan_in: dict[str, int],
    callers_by_id: dict[str, Any],
    callers_map: dict[str, Any],
    trunc_by_id: dict[str, Any],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    used_codes: set[str] = set()
    hub_threshold = _p80_threshold(list(direct_fan_in.values()), 3)
    for idx, r in enumerate(reviews, 1):
        verdict = str(r.get("verdict") or "info").lower()
        kind = str(r.get("kind") or "").lower()
        if verdict not in _ACTIONABLE_VERDICTS or kind in ("gap", "missing", "ghost"):
            continue
        raw_code = str(r.get("code") or "").strip() or f"F-{idx:02d}"
        code = raw_code
        suffix = 2
        while code in used_codes:
            code = f"{raw_code}_{suffix}"
            suffix += 1
        used_codes.add(code)

        rel = _match_graph_file(_norm_rel(r.get("file")), files)
        mod_id = owner.get(rel, "")
        mod = mod_by_id.get(mod_id)
        mod_title = mod["title"] if mod else (Path(rel).parts[0] if rel and "/" in rel else "Project")
        layer_id, layer_name, _, _ = layer_by_mod.get(mod_id, OTHER_LAYER)
        f_fan = direct_fan_in.get(rel, 0)
        target = str(r.get("resolved_target") or r.get("target") or "").strip()
        s_fan = _symbol_fan_in(rel, target, files, callers_by_id, callers_map, trunc_by_id)
        downstream_files = trans_callers.get(rel, set())
        imp_mods = sorted({owner[df] for df in downstream_files if df in owner and owner[df] != mod_id})
        role = classify_file_role(
            f_fan,
            s_fan,
            len(imp_mods),
            is_entry=_is_entry_file(rel),
            hub_threshold=hub_threshold,
        )
        raw_deps = r.get("depends_on") if isinstance(r.get("depends_on"), list) else []
        items.append({
            "code": code,
            "verdict": verdict,
            "title": str(r.get("title") or target or rel or code).strip(),
            "file": rel,
            "line": r.get("line") if isinstance(r.get("line"), int) and not isinstance(r.get("line"), bool) else None,
            "target": target,
            "module_id": mod_id,
            "module_title": mod_title,
            "layer_id": layer_id,
            "layer_name": layer_name,
            "role": role,
            "file_fan_in": f_fan,
            "symbol_fan_in": s_fan,
            "explicit_phase": str(r.get("phase") or "").strip(),
            "raw_depends_on": [str(d).strip() for d in raw_deps if str(d).strip()],
            "impacted_modules": imp_mods,
            "_downstream_files": downstream_files,
        })
    return items


def _build_dependency_dag(
    items: list[dict[str, Any]],
) -> tuple[dict[str, set[str]], list[tuple[str, str]], list[tuple[str, str]], dict[str, list[str]]]:
    by_code = {it["code"]: it for it in items}
    adj: dict[str, set[str]] = {it["code"]: set() for it in items}
    explicit_edges: list[tuple[str, str]] = []
    structural_edges: list[tuple[str, str]] = []
    valid_deps_by_code: dict[str, list[str]] = {it["code"]: [] for it in items}

    # 1. Explicit depends_on edges take strict precedence (dep -> item)
    for it in items:
        dst = it["code"]
        for dep in it["raw_depends_on"]:
            if dep in by_code and dep != dst and not _can_reach(adj, dst, dep):
                if dst not in adj[dep]:
                    adj[dep].add(dst)
                    explicit_edges.append((dep, dst))
                valid_deps_by_code[dst].append(dep)

    # 2. Structural edges: callee file finding -> caller file finding (unless conflicting or mutual file cycle)
    for a in items:
        if not a["file"]:
            continue
        a_down = a["_downstream_files"]
        for b in items:
            if a["code"] == b["code"] or not b["file"] or a["file"] == b["file"]:
                continue
            if (
                b["file"] in a_down
                and a["file"] not in b["_downstream_files"]
                and not _can_reach(adj, b["code"], a["code"])
                and b["code"] not in adj[a["code"]]
            ):
                adj[a["code"]].add(b["code"])
                structural_edges.append((a["code"], b["code"]))

    return adj, explicit_edges, structural_edges, valid_deps_by_code


def _detect_plan_side_effect_shadows(
    steps: list[dict[str, Any]],
    findings: list[dict[str, Any]] | None,
    reviews: list[dict[str, Any]],
    files: dict[str, Any],
    callers_by_id: dict[str, Any],
    callers_map: dict[str, Any],
    *,
    has_id_index: bool = False,
) -> list[dict[str, Any]]:
    """Cross-check planned remediation targets against upstream ``SWALLOWED_EXCEPTION`` / ``FINALLY_OVERRIDES_EXIT``."""
    if not findings or not steps:
        return []
    shadow_codes = {"SWALLOWED_EXCEPTION", "FINALLY_OVERRIDES_EXIT", "INCONSISTENT_RETURN"}
    shadow_list = [f for f in findings if f.get("code") in shadow_codes]
    if not shadow_list:
        return []
    by_fn: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for f in shadow_list:
        by_fn[(str(f.get("file") or ""), str(f.get("function") or ""))].append(f)

    ok_reviews = [r for r in reviews if str(r.get("verdict") or "").lower() == "ok" and r.get("file")]
    occ_map = build_finding_occ_map(shadow_list) if ok_reviews else None
    ok_by_file = index_reviews_by_finding_file(ok_reviews, {str(f.get("file") or "") for f in shadow_list}) if ok_reviews else {}
    eff_id_index = bool(has_id_index or callers_by_id)

    shadows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, int]] = set()
    for s in steps:
        rel = s["file"]
        target = s["target"]
        if not rel or not target:
            continue
        finfo = files.get(rel) or {}
        caller_hits: list[dict[str, Any]] = []
        matched_method = "." in target
        for sym in finfo.get("symbols") or []:
            qual = f"{sym['parent']}.{sym['name']}" if sym.get("parent") else str(sym["name"])
            sid = str(sym.get("id") or f"{rel}::{qual}")
            if target in (qual, str(sym["name"]), sid):
                if sym.get("parent") or sym.get("kind") == "method":
                    matched_method = True
                caller_hits.extend(callers_by_id.get(sid) or [])
        if not caller_hits and not (matched_method and eff_id_index):
            caller_hits = list(callers_map.get(target.rsplit(".", 1)[-1]) or [])
        bare_target = target.rsplit(".", 1)[-1]

        for c in caller_hits[:25]:
            c_file = str(c.get("file") or "")
            c_fn = str(c.get("caller") or "<module>")
            c_line = int(c.get("line") or 0)
            if not c_file or (files.get(c_file) or {}).get("role") == "test":
                continue
            for f in lookup_caller_shadow_findings(by_fn, c_file, c_fn):
                matched = match_caller_shadow_finding(f, c_line, bare_target, ok_by_file, occ_map)
                if matched is None:
                    continue
                in_try, ok_code = matched
                fln = int(f.get("line") or 0)
                key = (s["code"], c_file, c_fn, fln)
                if key in seen:
                    continue
                seen.add(key)
                shadows.append({
                    "finding_code": s["code"],
                    "target": target,
                    "caller_file": c_file,
                    "caller_function": c_fn,
                    "call_line": c_line,
                    "flag_line": fln,
                    "flag": str(f.get("code") or ""),
                    "direct_try_wrap": bool(in_try),
                    "stale_ok_code": ok_code,
                })
    shadows.sort(key=lambda x: (not x["direct_try_wrap"], not bool(x["stale_ok_code"]), x["finding_code"], x["caller_file"]))
    return shadows[:25]


def build_remediation_plan(
    reviews: list[dict[str, Any]],
    graph_data: dict[str, Any] | None = None,
    modules: list[dict[str, Any]] | None = None,
    cfg: Config | None = None,
    *,
    lang: str = "en",
    findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute a deterministic topological remediation plan combining ``code_graph`` fan-in and ``reviews``."""
    t = PLAN_TEXT.get(lang, PLAN_TEXT["en"])
    gdata = graph_data or {}
    files = gdata.get("files") or {}
    mods = modules or []
    owner = module_of_file(mods)
    mod_by_id = {m["id"]: m for m in mods}
    eff_cfg = cfg or Config(root=Path("."), lang=lang)
    layer_by_mod = {m["id"]: detect_layer(m, eff_cfg) for m in mods}

    trans_callers, direct_fan_in = _build_reverse_reachability(gdata.get("edges") or [])
    trunc_by_id = ((gdata.get("truncated") or {}).get("callers_by_id")) or {}
    items = _prepare_actionable_items(
        reviews,
        files,
        owner,
        mod_by_id,
        layer_by_mod,
        trans_callers,
        direct_fan_in,
        gdata.get("callers_by_id") or {},
        gdata.get("callers") or {},
        trunc_by_id,
    )
    if len(items) < 2:
        return {
            "active": False,
            "lang": lang,
            "total_actionable": len(items),
            "steps": [],
            "impact_matrix": [],
            "phases": [],
            "mermaid": "",
        }

    adj, explicit_edges, structural_edges, valid_deps = _build_dependency_dag(items)
    by_code = {it["code"]: it for it in items}

    # Explicit phase appearance rank so declared phases (e.g. Faz 1 -> Faz 2A -> Faz 2B) stay grouped naturally
    phase_order: dict[str, int] = {}
    for it in items:
        if it["explicit_phase"]:
            phase_order.setdefault(it["explicit_phase"], len(phase_order))

    def priority_key(code: str) -> tuple[int, int, int, int, int, str, int, str]:
        it = by_code[code]
        p_rank = phase_order.get(it["explicit_phase"], len(phase_order))
        l_rank = _CORE_FIRST_LAYER_RANK.get(it["layer_id"], 3)
        v_rank = _VERDICT_RANK.get(it["verdict"], 2)
        fan = max(it["file_fan_in"], it["symbol_fan_in"])
        return (p_rank, l_rank, v_rank, -fan, -len(it["impacted_modules"]), it["file"], it["line"] or 0, code)

    in_deg: dict[str, int] = {it["code"]: 0 for it in items}
    for src, dsts in adj.items():
        for dst in dsts:
            in_deg[dst] += 1

    heap: list[tuple[tuple[int, int, int, int, int, str, int, str], str]] = [
        (priority_key(code), code) for code, deg in in_deg.items() if deg == 0
    ]
    heapq.heapify(heap)

    ordered_codes: list[str] = []
    while heap:
        _, cur = heapq.heappop(heap)
        ordered_codes.append(cur)
        for nxt in sorted(adj.get(cur, ())):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                heapq.heappush(heap, (priority_key(nxt), nxt))

    struct_prereqs: dict[str, list[str]] = defaultdict(list)
    for src, dst in structural_edges:
        struct_prereqs[dst].append(src)

    steps: list[dict[str, Any]] = []
    for step_idx, code in enumerate(ordered_codes, 1):
        it = by_code[code]
        down_findings = sorted(
            other["code"]
            for other in items
            if other["code"] != code and (other["file"] in it["_downstream_files"] or code in valid_deps[other["code"]])
        )
        wave_lbl = it["explicit_phase"] or _default_wave_label(it["role"], it["layer_id"], t)
        steps.append({
            "step": step_idx,
            "code": code,
            "verdict": it["verdict"],
            "title": it["title"],
            "file": it["file"],
            "line": it["line"],
            "target": it["target"],
            "module_id": it["module_id"],
            "module_title": it["module_title"],
            "layer_id": it["layer_id"],
            "layer_name": it["layer_name"],
            "role": it["role"],
            "file_fan_in": it["file_fan_in"],
            "symbol_fan_in": it["symbol_fan_in"],
            "phase": it["explicit_phase"],
            "wave": wave_lbl,
            "depends_on": valid_deps[code],
            "structural_prereqs": sorted(struct_prereqs.get(code, ())),
            "blocks": sorted(adj.get(code, ())),
            "impacted_modules": it["impacted_modules"],
            "impacted_findings": down_findings,
        })

    impact_matrix = sorted(
        (
            {
                "code": s["code"],
                "step": s["step"],
                "module_id": s["module_id"],
                "module_title": s["module_title"],
                "target": s["target"] or s["file"],
                "role": s["role"],
                "file_fan_in": s["file_fan_in"],
                "symbol_fan_in": s["symbol_fan_in"],
                "impacted_modules": s["impacted_modules"],
                "impacted_findings": s["impacted_findings"],
            }
            for s in steps
            if s["role"] == "hub" or s["impacted_modules"] or s["impacted_findings"]
        ),
        key=lambda r: (-len(r["impacted_modules"]), -len(r["impacted_findings"]), -r["file_fan_in"], r["step"]),
    )

    phases_map: dict[str, list[dict[str, Any]]] = {}
    for s in steps:
        phases_map.setdefault(s["wave"], []).append(s)
    phases = [
        {"name": wname, "count": len(wsteps), "codes": [ws["code"] for ws in wsteps], "steps": wsteps}
        for wname, wsteps in phases_map.items()
    ]

    shadows = _detect_plan_side_effect_shadows(
        steps,
        findings,
        reviews,
        files,
        gdata.get("callers_by_id") or {},
        gdata.get("callers") or {},
        has_id_index=bool(gdata.get("callers_by_id") or "callers_by_id" in gdata),
    )

    return {
        "active": True,
        "lang": lang,
        "total_actionable": len(steps),
        "steps": steps,
        "impact_matrix": impact_matrix,
        "side_effect_shadows": shadows,
        "phases": phases,
        "mermaid": _build_mermaid(steps, explicit_edges, structural_edges, t),
    }


def _format_tour_codes(mod_steps: list[dict[str, Any]]) -> str:
    labels: list[str] = []
    for s in mod_steps[:3]:
        code = str(s["code"])
        title = str(s.get("title") or "").strip()
        if title and title != code:
            short = title[:57] + "..." if len(title) > 60 else title
            labels.append(f"{code} ({short})")
        else:
            labels.append(code)
    extra = len(mod_steps) - 3
    return ", ".join(labels) + (f" (+{extra})" if extra > 0 else "")


def build_remediation_tour(
    plan: dict[str, Any],
    modules: list[dict[str, Any]] | None = None,
    graph_edges: dict[tuple[str, str], int] | None = None,
    *,
    lang: str = "en",
) -> dict[str, Any] | None:
    """Build an optional ``architecture.html`` scenario touring modules with open findings in fix order."""
    if not plan.get("active"):
        return None
    t = PLAN_TEXT.get(lang, PLAN_TEXT["en"])
    mod_titles = {m["id"]: m["title"] for m in (modules or [])}
    ordered_mods: list[str] = []
    steps_by_mod: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in plan.get("steps") or []:
        mid = s.get("module_id") or ""
        if not mid:
            continue
        if mid not in steps_by_mod:
            ordered_mods.append(mid)
        steps_by_mod[mid].append(s)
    if len(ordered_mods) < 2:
        return None

    edges_set = set((graph_edges or {}).keys())
    tour_steps: list[dict[str, Any]] = []
    visited: set[str] = set()
    for idx, mid in enumerate(ordered_mods[:8], 1):
        active_edges = [
            f"mod_{other}->mod_{mid}"
            for other in visited
            if (other, mid) in edges_set
        ] + [
            f"mod_{mid}->mod_{other}"
            for other in visited
            if (mid, other) in edges_set
        ]
        visited.add(mid)
        mod_steps = steps_by_mod[mid]
        mtitle = mod_titles.get(mid, mid)
        findings = [
            {
                "code": s["code"],
                "title": s.get("title") or s["code"],
                "verdict": s.get("verdict") or "risk",
                "file": s.get("file") or "",
                "line": s.get("line"),
            }
            for s in mod_steps[:6]
        ]
        tour_steps.append({
            "step": idx,
            "target_node": f"mod_{mid}",
            "active_nodes": [f"mod_{mid}"],
            "active_edges": active_edges[:8],
            "title": f"{idx}. {mtitle}",
            "findings": findings,
            "text": t["tour_step"].format(
                step=idx,
                mod=mtitle,
                codes=_format_tour_codes(mod_steps),
                count=len(mod_steps),
            ),
        })
    return {
        "id": "scenario_remediation",
        "name": t["tour_name"],
        "badge": t["tour_badge"],
        "color": "#F43F5E",
        "description": t["tour_desc"],
        "steps": tour_steps,
    }


def format_remediation_plan_markdown(plan: dict[str, Any], *, lang: str | None = None) -> str:
    """Render the Mermaid remediation flowchart, cross-module impact matrix, and phase/wave table."""
    if not plan.get("active"):
        return ""
    eff_lang = lang or str(plan.get("lang") or "en")
    t = PLAN_TEXT.get(eff_lang, PLAN_TEXT["en"])
    role_map = {"hub": t["role_hub"], "service": t["role_service"], "leaf": t["role_leaf"]}
    sev_map = {"bug": t["sev_bug"], "risk": t["sev_risk"]}

    lines: list[str] = [
        f"## {t['heading']}",
        "",
        f"> {t['intro']}",
        "",
        f"### {t['flow_h']}",
        "",
        "```mermaid",
        plan["mermaid"],
        "```",
        "",
    ]

    matrix = plan.get("impact_matrix") or []
    if matrix:
        lines.extend([
            f"### {t['matrix_h']}",
            "",
            f"| {t['col_code']} | {t['col_role']} | {t['col_mod']} | {t['col_fanin']} | {t['col_imp_mods']} | {t['col_imp_findings']} |",
            "| :--- | :--- | :--- | :---: | :--- | :--- |",
        ])
        for row in matrix:
            imods = ", ".join(f"`{_cell(m)}`" for m in row["impacted_modules"][:6]) or "—"
            if len(row["impacted_modules"]) > 6:
                imods += f" (+{len(row['impacted_modules']) - 6})"
            ifinds = ", ".join(f"`{_cell(c)}`" for c in row["impacted_findings"][:6]) or "—"
            if len(row["impacted_findings"]) > 6:
                ifinds += f" (+{len(row['impacted_findings']) - 6})"
            lines.append(
                f"| `{_cell(row['code'])}` | {role_map.get(row['role'], row['role'])} | {_cell(row['module_title'])} "
                f"| `{row['file_fan_in']} / {row['symbol_fan_in']}` | {imods} | {ifinds} |"
            )
        lines.append("")

    shadows = plan.get("side_effect_shadows") or []
    if shadows:
        lines.extend([
            f"### {t['shadows_h']}",
            "",
            f"> {t['shadows_intro']}",
            "",
            f"| {t['col_code']} | {t['col_caller']} | {t['col_shadow_flag']} | {t['col_shadow_note']} |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for sh in shadows:
            note = t["shadow_direct"] if sh.get("direct_try_wrap") else t["shadow_fn"]
            if sh.get("stale_ok_code"):
                note += " · " + t["shadow_stale_ok"].format(code=sh["stale_ok_code"])
            lines.append(
                f"| `{_cell(sh['finding_code'])}` (`{_cell(sh['target'])}`) "
                f"| `{_cell(sh['caller_file'])}:{sh['call_line']}` (`{_cell(sh['caller_function'])}`) "
                f"| `{_cell(sh['flag'])}` (L{sh['flag_line']}) | {_cell(note)} |"
            )
        lines.append("")

    lines.extend([
        f"### {t['waves_h']}",
        "",
        f"| {t['col_step']} | {t['col_phase']} | {t['col_code']} | {t['col_sev']} | {t['col_role']} | {t['col_mod']} | {t['col_target']} | {t['col_prereq']} |",
        "| --: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for s in plan["steps"]:
        loc = f"{s['file']}:{s['line']}" if (s["file"] and s["line"]) else (s["file"] or "—")
        if s["target"]:
            loc = f"{loc} ({s['target']})"
        prereqs = [*s["depends_on"], *(f"{p} (graph)" for p in s["structural_prereqs"] if p not in s["depends_on"])]
        prereq_txt = ", ".join(f"`{_cell(p)}`" for p in prereqs[:4]) or "—"
        if len(prereqs) > 4:
            prereq_txt += f" (+{len(prereqs) - 4})"
        lines.append(
            f"| {s['step']} | {_cell(s['wave'])} | `{_cell(s['code'])}` | {sev_map.get(s['verdict'], s['verdict'])} "
            f"| {role_map.get(s['role'], s['role'])} | {_cell(s['module_title'])} | `{_cell(loc)}` | {prereq_txt} |"
        )
    lines.append("")
    return "\n".join(lines)


__all__ = [
    "PLAN_TEXT",
    "build_finding_occ_map",
    "build_remediation_plan",
    "build_remediation_tour",
    "classify_file_role",
    "format_remediation_plan_markdown",
    "index_reviews_by_finding_file",
    "module_edges",
    "review_matches_finding",
]
