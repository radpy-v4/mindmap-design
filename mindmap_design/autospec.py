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
from .remediation import build_remediation_plan, build_remediation_tour
from .scanner import CodeGraph

MAX_FILE_LEVEL_NODES = 36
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
           "depends": "Depends on", "used_by": "Used by", "tables": "Tables", "tour": "Dependency tour",
           "tour_desc": "Follow the dependencies outward from the entry point, layer by layer.",
           "start": "Entry point", "step_start": "{a} is where execution starts.",
           "step_next": "{a} relies on {b}."},
    "tr": {"module": "Modül", "file": "dosya", "files": "dosya", "classes": "sınıf", "functions": "fonksiyon",
           "depends": "Bağımlı olduğu", "used_by": "Kullanan", "tables": "Tablolar", "tour": "Bağımlılık turu",
           "tour_desc": "Giriş noktasından başlayarak bağımlılıkları katman katman izleyin.",
           "start": "Giriş noktası", "step_start": "{a} yürütmenin başladığı yerdir.",
           "step_next": "{a}, {b} modüllerine dayanır."},
}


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
) -> dict[str, Any]:
    """Zoom into a single module's files and intra-module import edges when a scope has one module."""
    dependents = graph.dependents()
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
        top = sorted((s for s in syms if s["kind"] == "class"), key=lambda s: s["line"])
        top += [s for s in syms if s["kind"] == "function"]
        methods = []
        for s in top[:8]:
            line = f"{s['name']}{'' if s['kind'] == 'class' else '()'} — {rel}:{s['line']}"
            methods.append(f"{line} — {s['doc']}" if s["doc"] else line)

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
            "type": f"{info['lines']} L · {len(info['symbols'])} sym",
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


def build_arch_spec(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
    cfg: Config,
    *,
    all_modules: list[dict[str, Any]] | None = None,
    reviews: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    t = TEXT.get(cfg.lang, TEXT["en"])
    if len(modules) == 1 and len(modules[0]["files"]) > 1:
        return _build_file_level_spec(graph, modules[0], cfg, t)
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
        syms = [(f, s) for f in files for s in graph.files[f]["symbols"] if s["kind"] != "method"]
        classes = sum(1 for _, s in syms if s["kind"] == "class")
        funcs = len(syms) - classes
        tables = sorted({tb for f in mod["files"] for tb in graph.files[f]["tables"]})

        top = sorted(((f, s) for f, s in syms if s["kind"] == "class"), key=lambda fs: -dependents.get(fs[0], 0))
        top += [(f, s) for f, s in syms if s["kind"] == "function"]
        methods = []
        for f, s in top[:8]:
            line = f"{s['name']}{'' if s['kind'] == 'class' else '()'} — {f}:{s['line']}"
            methods.append(f"{line} — {s['doc']}" if s["doc"] else line)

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

    scenarios = []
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
    untested_hub_nodes = sorted({
        f"mod_{owner[h['file']]}" for h in blind["untested_hubs"] if h["file"] in owner
    })
    diagnostics = {
        "spof_nodes": ap_nodes,
        "bridges": bridge_edges,
        "bottleneck_nodes": bottleneck_nodes,
        "mst_edges": mst["edges"],
        "untested_hubs": blind["untested_hubs"][:8],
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
