"""Build an architecture-map spec (zones / nodes / edges / scenarios) from a scan - no hand-writing needed."""

from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any

from .config import Config, slugify
from .diagnostics import (
    compute_blind_spots,
    compute_centrality,
    compute_mst,
    compute_tree_balance,
    find_articulation_and_bridges,
)
from .modules import build_bridge_edges, detect_cycles, detect_layer, module_edges, module_of_file, plural, prettify
from .remediation import (
    build_finding_occ_map,
    build_remediation_plan,
    build_remediation_tour,
    index_reviews_by_finding_file,
    review_matches_finding,
)
from .scanner import CodeGraph

MAX_FILE_LEVEL_NODES = 36
MAX_EXECUTION_ROOTS = 40
_DEFAULT_LAYER_ORDER = ("presentation", "application", "domain", "persistence", "tooling")


def _order_zones(zones: dict[str, dict[str, Any]], cfg: Config) -> list[dict[str, Any]]:
    if cfg.layers:
        custom_rank: dict[str, int] = {}
        for idx, layer in enumerate(cfg.layers):
            lid = layer.get("id") or slugify(str(layer.get("name", "")))
            custom_rank.setdefault(lid, idx)
        fallback = len(custom_rank)
        return sorted(zones.values(), key=lambda z: custom_rank.get(z["id"], fallback))
    default_rank = {lid: idx for idx, lid in enumerate(_DEFAULT_LAYER_ORDER)}
    fallback = len(default_rank)
    return sorted(zones.values(), key=lambda z: default_rank.get(z["id"], fallback))

ENTRY_NAMES = {"main.py", "main.pyw", "__main__.py", "app.py", "manage.py", "cli.py", "server.py", "index.js",
               "index.ts", "index.tsx", "main.ts", "main.js", "main.go", "program.cs", "main.rs", "main.java"}

TEXT = {
    "en": {"module": "Module", "file": "file", "files": "files", "classes": "classes", "functions": "functions",
           "sym_unit": "sym", "depends": "Depends on", "used_by": "Used by", "tables": "Tables",
           "tour": "Dependency tour",
           "tour_desc": "Follow the dependencies outward from the entry point, layer by layer.",
           "start": "Entry point", "step_start": "{a} is where execution starts.",
           "step_next": "{a} relies on {b}.",
           "badge_bug": "🔴 Bug", "badge_risk": "🟡 Risk", "callers_lbl": "callers",
           "flow_badge": "▶️ Flow: {name}",
           "flow_desc": "Actual current execution chain traced directly from code entry point to data/side effects.",
           "flow_entry": "Entry ({entry}): starts in {mod} -> {fn}().",
           "flow_step": "Calls {fn}() in {mod}.",
           "flow_tables": "Touches table(s): {tables}.",
           "flow_swallow": "⚠️ Swallowed error (L{ln}): hides failure and continues.",
           "flow_inconsistent": "⚠️ Inconsistent return: some paths return None.",
           "flow_monolith": "🧱 Deep monolith ({loc} LOC, CC={cc}, depth={d}).",
           "flow_unexplained": "❓ {n} static flag(s) in this step not yet explained by AI."},
    "tr": {"module": "Modül", "file": "dosya", "files": "dosya", "classes": "sınıf", "functions": "fonksiyon",
           "sym_unit": "sem", "depends": "Bağımlı olduğu", "used_by": "Kullanan", "tables": "Tablolar",
           "tour": "Bağımlılık turu",
           "tour_desc": "Giriş noktasından başlayarak bağımlılıkları katman katman izleyin.",
           "start": "Giriş noktası", "step_start": "{a} yürütmenin başladığı yerdir.",
           "step_next": "{a}, {b} modüllerine dayanır.",
           "badge_bug": "🔴 Hata", "badge_risk": "🟡 Risk", "callers_lbl": "çağıran",
           "flow_badge": "▶️ Mevcut Akış: {name}",
           "flow_desc": "Kodun şu anki gerçek çalışma zinciri (giriş kapısından karar dallarına ve tablolara).",
           "flow_entry": "Giriş ({entry}): {mod} içinde {fn}() ile başlar.",
           "flow_step": "{mod} modülünde {fn}() adımına geçer.",
           "flow_tables": "Dokunulan tablo(lar): {tables}.",
           "flow_swallow": "⚠️ Gizlenen hata (L{ln}): hata çıkarsa sistem durmaz, gizleyip devam eder.",
           "flow_inconsistent": "⚠️ Tutarsız çıkış: bazı koşullar veri, bazıları boş (None) döner.",
           "flow_monolith": "🧱 Derin monolit ({loc} satır, KK={cc}, derinlik={d}).",
           "flow_unexplained": "❓ Bu adımda AI tarafından henüz açıklanmamış {n} statik aday var."},
}

_VERDICT_PRIORITY = {"bug": 0, "risk": 1, "info": 2, "ok": 2}
_NOISY_METHOD_NAMES = frozenset({
    "__init__", "__repr__", "__str__", "__len__", "__iter__", "__next__", "__enter__", "__exit__",
    "get", "set", "run", "init", "save", "load", "read", "write", "update", "delete", "create", "render",
})


def _norm_rel(path: Any) -> str:
    s = str(path or "").replace("\\", "/").strip()
    while s.startswith("./"):
        s = s[2:]
    return s


def _qual_sym_name(sym: dict[str, Any]) -> str:
    parent = sym.get("parent") or ""
    return f"{parent}.{sym['name']}" if parent else str(sym["name"])


def _index_reviews_by_file(reviews: list[dict[str, Any]] | None) -> dict[str, list[dict[str, Any]]]:
    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in reviews or []:
        f = _norm_rel(r.get("file"))
        if f:
            by_file[f].append(r)
    return by_file


def _matching_reviews_for_file(rel: str, reviews_by_file: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    norm = _norm_rel(rel)
    if norm in reviews_by_file:
        return reviews_by_file[norm]
    hits: list[dict[str, Any]] = []
    for rfile, items in reviews_by_file.items():
        if norm.endswith("/" + rfile) or rfile.endswith("/" + norm):
            hits.extend(items)
    return hits


def _best_review_verdict(rel: str, sym: dict[str, Any], file_reviews: list[dict[str, Any]]) -> str | None:
    if not file_reviews:
        return None
    qual = _qual_sym_name(sym)
    sid = str(sym.get("id") or f"{rel}::{qual}")
    stem = PurePosixPath(rel).stem
    cands = {str(sym["name"]), qual, sid, f"{stem}.{qual}"}
    s_start = int(sym.get("line") or 0)
    s_end = int(sym.get("end_line") or s_start)
    best: str | None = None
    best_rank = 99
    for r in file_reviews:
        tgt = str(r.get("resolved_target") or r.get("target") or "").strip()
        rline = r.get("line")
        line_hit = (
            isinstance(rline, int) and not isinstance(rline, bool)
            and s_start > 0 and s_start <= rline <= s_end
        )
        if (tgt and tgt in cands) or line_hit:
            v = str(r.get("verdict") or "info").lower()
            rank = _VERDICT_PRIORITY.get(v, 2)
            if rank < best_rank:
                best_rank = rank
                best = v
    return best


def _sym_caller_count(graph: CodeGraph, rel: str, sym: dict[str, Any]) -> int:
    qual = _qual_sym_name(sym)
    sid = str(sym.get("id") or f"{rel}::{qual}")
    by_id = len(graph.callers_by_id.get(sid) or [])
    if sym.get("kind") != "method":
        return max(by_id, len(graph.callers.get(sym["name"]) or []))
    if by_id > 0:
        return by_id
    if sym["name"] in _NOISY_METHOD_NAMES or str(sym["name"]).startswith("_"):
        return 0
    return len(graph.callers.get(qual) or [])


def _rank_key_symbols(
    graph: CodeGraph,
    files: list[str],
    dependents: dict[str, int],
    reviews_by_file: dict[str, list[dict[str, Any]]],
    t: dict[str, str],
    *,
    limit: int = 10,
) -> list[str]:
    candidates: list[tuple[tuple[int, int, int, int, int, str], str]] = []
    for f in files:
        file_revs = _matching_reviews_for_file(f, reviews_by_file)
        f_dep = dependents.get(f, 0)
        for s in graph.files[f]["symbols"]:
            kind = s.get("kind")
            verdict = _best_review_verdict(f, s, file_revs)
            callers = _sym_caller_count(graph, f, s)
            if kind == "method" and verdict is None and callers == 0:
                continue
            v_rank = _VERDICT_PRIORITY.get(verdict or "", 3)
            span = max(0, int(s.get("end_line") or s.get("line") or 0) - int(s.get("line") or 0))
            display = _qual_sym_name(s)
            if kind != "class":
                display = f"{display}()"
            tags: list[str] = []
            if verdict == "bug":
                tags.append(f"[{t['badge_bug']}]")
            elif verdict == "risk":
                tags.append(f"[{t['badge_risk']}]")
            if callers > 0:
                tags.append(f"[{t['callers_lbl']}: {callers}]")
            tag_str = (" " + " ".join(tags)) if tags else ""
            entry = f"{display}{tag_str} — {f}:{s['line']}"
            if s.get("doc"):
                entry += f" — {s['doc']}"
            rank = (v_rank, -callers, -f_dep, -span, int(s.get("line") or 0), entry)
            candidates.append((rank, entry))
    candidates.sort(key=lambda item: item[0])
    picked: list[str] = []
    for idx, (rank, entry) in enumerate(candidates):
        if idx < limit or rank[0] <= 1:
            picked.append(entry)
        else:
            break
    return picked


def _entry_module(graph: CodeGraph, modules: list[dict[str, Any]], edges: dict[tuple[str, str], int]) -> str | None:
    for mod in modules:
        if any(PurePosixPath(f).name.lower() in ENTRY_NAMES for f in mod["files"]):
            return mod["id"]
    out_deg: dict[str, int] = defaultdict(int)
    in_deg: dict[str, int] = defaultdict(int)
    for (a, b) in edges:
        out_deg[a] += 1
        in_deg[b] += 1
    roots = [m["id"] for m in modules if in_deg[m["id"]] == 0 and out_deg[m["id"]] > 0]
    return max(roots, key=lambda m: out_deg[m], default=None)


def _tour(modules: list[dict[str, Any]], edges: dict[tuple[str, str], int], start: str, t: dict[str, str]) -> dict[str, Any] | None:
    titles = {m["id"]: m["title"] for m in modules}
    adj: dict[str, list[str]] = defaultdict(list)
    for (a, b), w in sorted(edges.items(), key=lambda kv: -kv[1]):
        adj[a].append(b)
    seen, frontier = {start}, [start]
    steps = [{"step": 1, "active_nodes": [f"mod_{start}"], "active_edges": [],
              "title": t["start"], "text": t["step_start"].format(a=titles[start])}]
    while frontier and len(steps) < 6:
        nxt: list[str] = []
        used_edges: list[str] = []
        for a in frontier:
            for b in adj[a][:3]:
                if b not in seen:
                    seen.add(b)
                    nxt.append(b)
                    used_edges.append(f"mod_{a}->mod_{b}")
        if not nxt:
            break
        owners = sorted({k.split("->")[0] for k in used_edges})
        steps.append({"step": len(steps) + 1, "active_nodes": [f"mod_{n}" for n in nxt[:6]],
                      "active_edges": used_edges[:8],
                      "title": ", ".join(titles[n] for n in nxt[:3]),
                      "text": t["step_next"].format(a=", ".join(titles[o[4:]] for o in owners[:3]),
                                                    b=", ".join(titles[n] for n in nxt[:4]))})
        frontier = nxt
    if len(steps) < 2:
        return None
    return {"id": "scenario_tour", "name": t["tour"], "badge": t["tour"], "color": "#38BDF8",
            "description": t["tour_desc"], "steps": steps}


def _build_file_level_spec(
    graph: CodeGraph,
    mod: dict[str, Any],
    cfg: Config,
    t: dict[str, str],
    reviews: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Zoom into a single module's files and intra-module import edges when a scope has one module."""
    dependents = graph.dependents()
    reviews_by_file = _index_reviews_by_file(reviews)
    mod_files = set(mod["files"])
    internal_out: dict[str, list[str]] = defaultdict(list)
    internal_in: dict[str, list[str]] = defaultdict(list)
    edge_weights: dict[tuple[str, str], int] = {}
    for (src, dst), weight in graph.edges.items():
        if src in mod_files and dst in mod_files and dst != src:
            internal_out[src].append(dst)
            internal_in[dst].append(src)
            edge_weights[(src, dst)] = int(weight or 1)

    def _file_rank(rel: str) -> tuple[int, int, int, str]:
        ideg = len(internal_out.get(rel, ())) + len(internal_in.get(rel, ()))
        return (-ideg, -dependents.get(rel, 0), -graph.files[rel]["lines"], rel)

    shown_files = sorted(mod["files"], key=_file_rank)[:MAX_FILE_LEVEL_NODES]
    shown_set = set(shown_files)

    # Map each file to a unique DOM/URL-safe node ID
    node_ids: dict[str, str] = {}
    used_ids: set[str] = set()
    for rel in shown_files:
        base_id = f"file_{slugify(rel)}"
        nid = base_id
        suffix = 2
        while nid in used_ids:
            nid = f"{base_id}_{suffix}"
            suffix += 1
        used_ids.add(nid)
        node_ids[rel] = nid

    # Group by first subdirectory under mod["dir"] when files span multiple subdirs; otherwise reuse module layer
    base_dir = (mod.get("dir") or "").strip("/")
    prefix = f"{base_dir}/" if base_dir else ""
    subdirs: dict[str, str] = {}
    for rel in shown_files:
        rel_sub = rel[len(prefix):] if prefix and rel.startswith(prefix) else rel
        part = rel_sub.split("/", 1)[0] if "/" in rel_sub else ""
        subdirs[rel] = part
    distinct_subdirs = sorted({s for s in subdirs.values() if s})
    use_subdir_zones = len(distinct_subdirs) > 1

    base_zid, base_zname, base_zsub, base_zcolor = detect_layer(mod, cfg)
    palette = ["#8B5CF6", "#3B82F6", "#10B981", "#F59E0B", "#38BDF8", "#EC4899"]
    sub_zone_ids: dict[str, str] = {}
    used_zone_ids: set[str] = {base_zid}
    for idx, sub in enumerate(distinct_subdirs):
        base_sub_id = f"sub_{slugify(sub)}"
        zid = base_sub_id
        suffix = 2
        while zid in used_zone_ids:
            zid = f"{base_sub_id}_{suffix}"
            suffix += 1
        used_zone_ids.add(zid)
        sub_zone_ids[sub] = zid
    zones: dict[str, dict[str, Any]] = {}
    nodes: list[dict[str, Any]] = []
    rules = list(dict.fromkeys([str(r) for r in mod.get("rules", [])] + [str(r) for r in cfg.common_rules]))

    for rel in shown_files:
        if use_subdir_zones:
            sub = subdirs[rel]
            if sub:
                zid = sub_zone_ids[sub]
                color = palette[distinct_subdirs.index(sub) % len(palette)]
                zones.setdefault(zid, {"id": zid, "name": prettify(sub), "subtitle": base_zname, "color": color})
            else:
                zid = base_zid
                zones.setdefault(zid, {"id": base_zid, "name": base_zname, "subtitle": base_zsub, "color": base_zcolor})
        else:
            zid = base_zid
            zones.setdefault(zid, {"id": base_zid, "name": base_zname, "subtitle": base_zsub, "color": base_zcolor})

        info = graph.files[rel]
        syms = [s for s in info["symbols"] if s["kind"] != "method"]
        classes = sum(1 for s in syms if s["kind"] == "class")
        funcs = len(syms) - classes
        methods = _rank_key_symbols(graph, [rel], dependents, reviews_by_file, t, limit=10)

        summary_parts = [info["doc"]] if info.get("doc") else [f"{info['lines']} L, {classes} {t['classes']}, {funcs} {t['functions']}."]
        out_names = [PurePosixPath(d).name for d in sorted(internal_out.get(rel, ())) if d in shown_set]
        in_names = [PurePosixPath(s).name for s in sorted(internal_in.get(rel, ())) if s in shown_set]
        if out_names:
            summary_parts.append(f"{t['depends']}: " + ", ".join(out_names[:6]))
        if in_names:
            summary_parts.append(f"{t['used_by']}: " + ", ".join(in_names[:6]))
        if info.get("tables"):
            summary_parts.append(f"{t['tables']}: " + ", ".join(info["tables"][:8]))
        first_sym = info["symbols"][0] if info["symbols"] else None
        nodes.append({
            "id": node_ids[rel],
            "zone_id": zid,
            "title": PurePosixPath(rel).name,
            "type": f"{info['lines']} L · {len(info['symbols'])} {t['sym_unit']}",
            "file": rel,
            "loc": f"L{first_sym['line']}" if first_sym else "",
            "summary": " ".join(summary_parts),
            "methods": methods,
            "rules": rules,
        })

    top_file_edges = sorted(
        ((pair, w) for pair, w in edge_weights.items() if pair[0] in shown_set and pair[1] in shown_set),
        key=lambda kv: (-kv[1], kv[0][0], kv[0][1]),
    )[: cfg.max_edges]
    file_edges: list[dict[str, Any]] = [
        {"from": node_ids[src], "to": node_ids[dst], "weight": w}
        for (src, dst), w in top_file_edges
    ]

    scenarios: list[dict[str, Any]] = []
    if file_edges:
        out_deg: dict[str, int] = defaultdict(int)
        in_deg: dict[str, int] = defaultdict(int)
        adj: dict[str, list[str]] = defaultdict(list)
        id_to_title = {n["id"]: n["title"] for n in nodes}
        for e in file_edges:
            out_deg[e["from"]] += 1
            in_deg[e["to"]] += 1
            adj[e["from"]].append(e["to"])
        start_id = next((node_ids[r] for r in shown_files if PurePosixPath(r).name.lower() in ENTRY_NAMES), None)
        if not start_id:
            start_id = max(out_deg.keys(), key=lambda nid: (in_deg[nid] == 0, out_deg[nid]))
        seen_n, frontier = {start_id}, [start_id]
        steps = [{"step": 1, "active_nodes": [start_id], "active_edges": [],
                  "title": t["start"], "text": t["step_start"].format(a=id_to_title[start_id])}]
        while frontier and len(steps) < 6:
            nxt: list[str] = []
            used_e: list[str] = []
            for a in frontier:
                for b in adj[a][:3]:
                    if b not in seen_n:
                        seen_n.add(b)
                        nxt.append(b)
                        used_e.append(f"{a}->{b}")
            if not nxt:
                break
            owners = sorted({k.split("->")[0] for k in used_e})
            steps.append({
                "step": len(steps) + 1,
                "active_nodes": nxt[:6],
                "active_edges": used_e[:8],
                "title": ", ".join(id_to_title[n] for n in nxt[:3]),
                "text": t["step_next"].format(
                    a=", ".join(id_to_title[o] for o in owners[:3]),
                    b=", ".join(id_to_title[n] for n in nxt[:4]),
                ),
            })
            frontier = nxt
        if len(steps) >= 2:
            scenarios.append({
                "id": "scenario_tour", "name": t["tour"], "badge": t["tour"],
                "color": "#38BDF8", "description": t["tour_desc"], "steps": steps,
            })

    return {
        "system_name": cfg.display_name,
        "version": cfg.version,
        "description": cfg.description,
        "lang": cfg.lang,
        "zones": list(zones.values()),
        "nodes": nodes,
        "edges": file_edges,
        "scenarios": scenarios,
    }


def _build_symbol_call_graph(
    graph: CodeGraph,
    owner: dict[str, str],
) -> tuple[dict[str, tuple[str, dict[str, Any]]], dict[tuple[str, str], str], dict[str, list[tuple[int, str]]], set[str]]:
    sym_meta: dict[str, tuple[str, dict[str, Any]]] = {}
    by_file_qual: dict[tuple[str, str], str] = {}
    for rel, info in graph.files.items():
        if rel not in owner:
            continue
        for sym in info.get("symbols") or []:
            qual = _qual_sym_name(sym)
            sid = str(sym.get("id") or f"{rel}::{qual}")
            sym_meta[sid] = (rel, sym)
            by_file_qual[(rel, qual)] = sid
            by_file_qual.setdefault((rel, str(sym["name"])), sid)

    callees_by_sid: dict[str, list[tuple[int, str]]] = defaultdict(list)
    has_internal_caller: set[str] = set()
    for target_sid, call_list in (graph.callers_by_id or {}).items():
        if target_sid not in sym_meta:
            continue
        for c in call_list or []:
            c_file, c_fn = str(c.get("file") or ""), str(c.get("caller") or "")
            if not c_file or c_file not in owner or not c_fn or c_fn == "<module>":
                continue
            caller_sid = by_file_qual.get((c_file, c_fn))
            if caller_sid and caller_sid != target_sid:
                callees_by_sid[caller_sid].append((int(c.get("line") or 0), target_sid))
                has_internal_caller.add(target_sid)

    for sid in callees_by_sid:
        callees_by_sid[sid].sort(key=lambda pair: (pair[0], pair[1]))
    return sym_meta, by_file_qual, callees_by_sid, has_internal_caller


def _collect_entry_roots(
    graph: CodeGraph,
    owner: dict[str, str],
    sym_meta: dict[str, tuple[str, dict[str, Any]]],
    by_file_qual: dict[tuple[str, str], str],
    callees_by_sid: dict[str, list[tuple[int, str]]],
    has_internal_caller: set[str],
) -> list[tuple[int, str, str]]:
    roots: list[tuple[int, int, str, str]] = []
    seen_roots: set[str] = set()
    for rel, info in sorted(graph.files.items()):
        if rel not in owner:
            continue
        for rt in info.get("routes") or []:
            hname = str(rt.get("handler") or "").strip()
            rlabel = str(rt.get("route") or hname).strip()
            sid = by_file_qual.get((rel, hname)) or by_file_qual.get((rel, hname.rsplit(".", 1)[-1]))
            if sid and sid not in seen_roots and callees_by_sid.get(sid):
                seen_roots.add(sid)
                roots.append((0, -len(callees_by_sid[sid]), rlabel, sid))
    for sid, (rel, sym) in sorted(sym_meta.items()):
        if sid in seen_roots or not callees_by_sid.get(sid):
            continue
        sname = str(sym.get("name") or "")
        if sname.startswith("_"):
            continue
        is_entry_f = PurePosixPath(rel).name.lower() in ENTRY_NAMES
        if is_entry_f or (sym.get("kind") == "function" and sid not in has_internal_caller):
            seen_roots.add(sid)
            label = f"{PurePosixPath(rel).name}:{sname}" if is_entry_f else sname
            roots.append((1 if is_entry_f else 2, -len(callees_by_sid[sid]), label, sid))
    roots.sort()
    return [(prio, lbl, sid) for prio, _, lbl, sid in roots[:MAX_EXECUTION_ROOTS]]


def _build_execution_step(
    idx: int,
    sid: str,
    entry_lbl: str,
    prev_mod: str | None,
    *,
    graph: CodeGraph,
    owner: dict[str, str],
    titles: dict[str, str],
    sym_meta: dict[str, tuple[str, dict[str, Any]]],
    shown_edges: set[tuple[str, str]],
    t: dict[str, str],
    findings_by_sid: dict[str, list[dict[str, Any]]],
    reviews_by_file: dict[str, list[dict[str, Any]]],
    occ_map: dict[tuple[str, str, str], list[int]] | None,
) -> tuple[dict[str, Any], str]:
    rel, sym = sym_meta[sid]
    mid = owner[rel]
    mtitle = titles.get(mid, mid)
    qual = _qual_sym_name(sym)
    parts: list[str] = [
        t["flow_entry"].format(entry=entry_lbl, mod=mtitle, fn=qual)
        if idx == 1 else t["flow_step"].format(mod=mtitle, fn=qual)
    ]
    doc = str(sym.get("doc") or "").strip()
    if doc:
        parts.append(doc)
    tbls = (graph.files.get(rel) or {}).get("tables") or []
    if tbls:
        parts.append(t["flow_tables"].format(tables=", ".join(tbls[:4])))

    fn_flags = findings_by_sid.get(sid) or []
    file_revs = reviews_by_file.get(rel) or []
    s_start = int(sym.get("line") or 0)
    s_end = int(sym.get("end_line") or s_start)
    step_findings: list[dict[str, Any]] = []

    for r in file_revs:
        rtgt = str(r.get("resolved_target") or r.get("target") or "").strip()
        rline = r.get("line")
        in_span = isinstance(rline, int) and not isinstance(rline, bool) and s_start <= rline <= s_end
        if (rtgt in (qual, str(sym["name"]), sid) or in_span) and r.get("verdict") in ("bug", "risk"):
            step_findings.append({
                "code": r.get("code") or "",
                "title": r.get("title") or qual,
                "verdict": r.get("verdict"),
                "file": rel,
                "line": rline or s_start,
            })
            if len(step_findings) >= 3:
                break

    swallows = [f for f in fn_flags if f.get("code") == "SWALLOWED_EXCEPTION"]
    if swallows:
        parts.append(t["flow_swallow"].format(ln=swallows[0]["line"]))
    if any(f.get("code") == "INCONSISTENT_RETURN" for f in fn_flags):
        parts.append(t["flow_inconsistent"])
    monos = [f for f in fn_flags if f.get("refactor_tier") == "monolith"]
    if monos:
        m0 = monos[0]
        parts.append(t["flow_monolith"].format(
            loc=m0.get("fn_loc", s_end - s_start + 1), cc=m0.get("complexity", 1), d=m0.get("max_depth", 0),
        ))

    bug_flags = [
        f for f in fn_flags
        if f.get("category") != "maintainability" and f.get("code") not in ("HIGH_COMPLEXITY", "DEEP_NESTING")
    ]
    unexplained_flags = [
        bf for bf in bug_flags
        if not any(review_matches_finding(bf, r, occ_map=occ_map, file_already_matched=True) for r in file_revs)
    ]
    if unexplained_flags:
        parts.append(t["flow_unexplained"].format(n=len(unexplained_flags)))
        for bf in unexplained_flags[:2]:
            step_findings.append({
                "code": bf["code"],
                "title": bf.get("human_impact") or bf["code"],
                "verdict": "unexplained",
                "file": rel,
                "line": bf.get("line") or s_start,
            })

    active_edges = [f"mod_{prev_mod}->mod_{mid}"] if (prev_mod and prev_mod != mid and (prev_mod, mid) in shown_edges) else []
    return {
        "step": idx,
        "target_node": f"mod_{mid}",
        "active_nodes": [f"mod_{mid}"],
        "active_edges": active_edges,
        "title": f"{mtitle} · {qual}()",
        "text": " ".join(parts),
        "flow_file": rel if rel.lower().endswith((".py", ".pyw")) else "",
        "symbol_id": sid,
        "findings": step_findings,
    }, mid


def _build_current_execution_scenarios(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
    shown_edges: set[tuple[str, str]],
    t: dict[str, str],
    *,
    findings: list[dict[str, Any]] | None = None,
    reviews: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Trace 1-2 real end-to-end execution chains from routes/entry points across modules."""
    if len(modules) < 2:
        return []
    owner = module_of_file(modules)
    titles = {m["id"]: m["title"] for m in modules}
    sym_meta, by_file_qual, callees_by_sid, has_internal_caller = _build_symbol_call_graph(graph, owner)
    roots = _collect_entry_roots(graph, owner, sym_meta, by_file_qual, callees_by_sid, has_internal_caller)
    if not roots:
        return []

    findings_list = list(findings or [])
    findings_by_sid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in findings_list:
        findings_by_sid[str(f.get("symbol_id") or f"{f.get('file', '')}::{f.get('function', '')}")].append(f)
    occ_map = build_finding_occ_map(findings_list) if (reviews and findings_list) else None
    reviews_by_file = index_reviews_by_finding_file(reviews, set(owner.keys())) if reviews else {}

    def _trace_chain(start_sid: str) -> list[str]:
        chain, visited, cur = [start_sid], {start_sid}, start_sid
        while len(chain) < 6:
            cur_mod = owner[sym_meta[cur][0]]
            options = [dst for _, dst in callees_by_sid.get(cur, ()) if dst not in visited and dst in sym_meta]
            if not options:
                break
            options.sort(key=lambda cand: (
                0 if owner[sym_meta[cand][0]] != cur_mod else 1,
                -len(callees_by_sid.get(cand, ())),
                -len(findings_by_sid.get(cand, ())),
            ))
            cur = options[0]
            visited.add(cur)
            chain.append(cur)
        return chain

    traced_candidates: list[tuple[tuple[int, int, int, int, str], str, list[str]]] = []
    for prio, entry_lbl, rsid in roots:
        chain = _trace_chain(rsid)
        mods_in_chain = list(dict.fromkeys(owner[sym_meta[s][0]] for s in chain))
        if len(mods_in_chain) < 2:
            continue
        tables_hit = sum(len(graph.files[sym_meta[s][0]].get("tables") or []) for s in chain)
        flags_hit = sum(len(findings_by_sid.get(s, ())) for s in chain)
        traced_candidates.append(((prio, -len(mods_in_chain), -int(tables_hit > 0), -flags_hit, entry_lbl), entry_lbl, chain))

    traced_candidates.sort(key=lambda item: item[0])
    scenarios_out: list[dict[str, Any]] = []
    used_mod_signatures: set[tuple[str, ...]] = set()
    for _, entry_lbl, chain in traced_candidates:
        mod_sig = tuple(dict.fromkeys(owner[sym_meta[s][0]] for s in chain))
        if mod_sig in used_mod_signatures:
            continue
        used_mod_signatures.add(mod_sig)
        steps: list[dict[str, Any]] = []
        prev_mod: str | None = None
        for idx, sid in enumerate(chain, 1):
            step_obj, prev_mod = _build_execution_step(
                idx, sid, entry_lbl, prev_mod,
                graph=graph, owner=owner, titles=titles, sym_meta=sym_meta,
                shown_edges=shown_edges, t=t, findings_by_sid=findings_by_sid,
                reviews_by_file=reviews_by_file, occ_map=occ_map,
            )
            steps.append(step_obj)
        short_lbl = entry_lbl if len(entry_lbl) <= 26 else (entry_lbl[:23] + "...")
        badge_txt = t["flow_badge"].format(name=short_lbl)
        scenarios_out.append({
            "id": f"scenario_exec_{len(scenarios_out) + 1}",
            "name": badge_txt,
            "badge": badge_txt,
            "color": "#10B981",
            "description": t["flow_desc"],
            "steps": steps,
        })
        if len(scenarios_out) >= 2:
            break
    return scenarios_out


def build_arch_spec(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
    cfg: Config,
    *,
    all_modules: list[dict[str, Any]] | None = None,
    reviews: list[dict[str, Any]] | None = None,
    findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    t = TEXT.get(cfg.lang, TEXT["en"])
    if len(modules) == 1 and len(modules[0]["files"]) > 1:
        return _build_file_level_spec(graph, modules[0], cfg, t, reviews=reviews)
    reviews_by_file = _index_reviews_by_file(reviews)
    dependents = graph.dependents()
    edges = module_edges(graph, modules)
    full_modules = all_modules or modules
    full_edges = module_edges(graph, full_modules) if all_modules is not None else edges
    titles = {m["id"]: m["title"] for m in full_modules}
    deps_out: dict[str, list[tuple[int, str]]] = defaultdict(list)
    deps_in: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for (a, b), w in full_edges.items():
        deps_out[a].append((w, b))
        deps_in[b].append((w, a))

    zones: dict[str, dict[str, Any]] = {}
    nodes: list[dict[str, Any]] = []
    for mod in modules:
        zid, zname, zsub, zcolor = detect_layer(mod, cfg)
        zones.setdefault(zid, {"id": zid, "name": zname, "subtitle": zsub, "color": zcolor})
        files = sorted(mod["files"], key=lambda f: (-dependents.get(f, 0), -graph.files[f]["lines"], f))
        top_syms = [(f, s) for f in files for s in graph.files[f]["symbols"] if s["kind"] != "method"]
        classes = sum(1 for _, s in top_syms if s["kind"] == "class")
        funcs = len(top_syms) - classes
        tables = sorted({tb for f in mod["files"] for tb in graph.files[f]["tables"]})

        methods = _rank_key_symbols(graph, files, dependents, reviews_by_file, t, limit=10)

        summary = mod.get("desc") or f"{plural(len(mod['files']), t['file'], t['files'])}, {classes} {t['classes']}, {funcs} {t['functions']}."
        extra = []
        if deps_out[mod["id"]]:
            extra.append(f"{t['depends']}: " + ", ".join(titles[b] for _, b in sorted(deps_out[mod["id"]], reverse=True)[:4]))
        if deps_in[mod["id"]]:
            extra.append(f"{t['used_by']}: " + ", ".join(titles[a] for _, a in sorted(deps_in[mod["id"]], reverse=True)[:4]))
        if tables:
            extra.append(f"{t['tables']}: " + ", ".join(tables[:8]))
        main_file = files[0]
        main_sym = next((s for s in graph.files[main_file]["symbols"]), None)
        rules = list(dict.fromkeys([str(r) for r in mod.get("rules", [])] + [str(r) for r in cfg.common_rules]))
        nodes.append({
            "id": f"mod_{mod['id']}", "zone_id": zid, "title": mod["title"],
            "type": f"{t['module']} · {plural(len(mod['files']), t['file'], t['files'])}",
            "file": main_file, "files": files, "loc": f"L{main_sym['line']}" if main_sym else "",
            "summary": " ".join([summary, *extra]),
            "methods": methods, "rules": rules,
        })

    top_edges = sorted(edges.items(), key=lambda kv: -kv[1])[: cfg.max_edges]
    arch_edges = [{"from": f"mod_{a}", "to": f"mod_{b}", "weight": w} for (a, b), w in top_edges]

    scenarios = _build_current_execution_scenarios(
        graph,
        modules,
        set(dict(top_edges).keys()),
        t,
        findings=findings,
        reviews=reviews,
    )
    entry = _entry_module(graph, modules, edges)
    if entry and edges:
        tour = _tour(modules, dict(top_edges), entry, t)
        if tour:
            scenarios.append(tour)

    ordered = _order_zones(zones, cfg)
    bridges = build_bridge_edges(graph, modules)

    # Compact module-level diagnostics for archmap overlays
    mod_ids = [f"mod_{m['id']}" for m in modules]
    mod_dir_edges = [(f"mod_{a}", f"mod_{b}") for (a, b) in edges]
    mod_weighted = [(f"mod_{a}", f"mod_{b}", int(w or 1)) for (a, b), w in edges.items()]
    ap_nodes, bridge_edges = find_articulation_and_bridges(mod_ids, mod_dir_edges)
    cent = compute_centrality(mod_ids, mod_dir_edges)
    bottleneck_nodes = [
        n for n, m in sorted(cent.items(), key=lambda kv: (-kv[1]["betweenness"], -kv[1]["total_degree"], kv[0]))
        if m["betweenness"] > 0 or m["total_degree"] >= 2
    ][:8]
    mst = compute_mst(mod_ids, mod_weighted)
    cycles = detect_cycles(graph, modules)
    mods_in_cycles = {f"mod_{m}" for cyc in cycles["module_cycles"] for m in cyc}
    acyclic_ratio = round((len(mod_ids) - len(mods_in_cycles)) / len(mod_ids), 3) if mod_ids else 1.0
    graph_data = {
        "files": graph.files,
        "edges": [[a, b, w] for (a, b), w in graph.edges.items()],
        "callers": graph.callers,
        "callers_by_id": graph.callers_by_id,
    }
    if reviews:
        rem_plan = build_remediation_plan(reviews, graph_data, modules, cfg, lang=cfg.lang)
        rem_tour = build_remediation_tour(rem_plan, modules, dict(top_edges), lang=cfg.lang)
        if rem_tour:
            scenarios.append(rem_tour)
    balance = compute_tree_balance(modules)
    blind = compute_blind_spots(graph_data, modules)
    owner = module_of_file(modules)
    mod_title_by_id = {m["id"]: m["title"] for m in modules}
    enriched_hubs: list[dict[str, Any]] = []
    for h in blind["untested_hubs"][:8]:
        entry = dict(h)
        mid = owner.get(h["file"])
        if mid:
            entry["module_id"] = f"mod_{mid}"
            entry["module_title"] = mod_title_by_id.get(mid, mid)
        enriched_hubs.append(entry)
    untested_hub_nodes = sorted({
        f"mod_{owner[h['file']]}" for h in blind["untested_hubs"] if h["file"] in owner
    })
    diagnostics = {
        "spof_nodes": ap_nodes,
        "bridges": bridge_edges,
        "bottleneck_nodes": bottleneck_nodes,
        "mst_edges": mst["edges"],
        "untested_hubs": enriched_hubs,
        "untested_hub_nodes": untested_hub_nodes,
        "tree_balance": balance,
        "summary": {
            "spof_count": len(ap_nodes),
            "bridge_count": len(bridge_edges),
            "cycle_count": len(cycles["module_cycles"]),
            "acyclic_module_ratio": acyclic_ratio,
            "tested_hub_ratio": blind["tested_hub_ratio"],
            "untested_hub_count": len(blind["untested_hubs"]),
            "hub_count": blind["hub_count"],
        },
    }

    return {
        "system_name": cfg.display_name, "version": cfg.version, "description": cfg.description,
        "lang": cfg.lang, "zones": ordered, "nodes": nodes, "edges": arch_edges, "scenarios": scenarios,
        "bridges": bridges, "diagnostics": diagnostics,
    }
