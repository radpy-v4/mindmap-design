"""Build an architecture-map spec (zones / nodes / edges / scenarios) from a scan - no hand-writing needed."""

from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any

from .config import Config
from .modules import detect_layer, module_edges, plural
from .scanner import CodeGraph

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


def build_arch_spec(
    graph: CodeGraph,
    modules: list[dict[str, Any]],
    cfg: Config,
    *,
    all_modules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    t = TEXT.get(cfg.lang, TEXT["en"])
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
            "file": main_file, "loc": f"L{main_sym['line']}" if main_sym else "",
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

    ordered = sorted(zones.values(), key=lambda z: ["presentation", "application", "domain", "persistence", "tooling"].index(z["id"])
                     if z["id"] in ("presentation", "application", "domain", "persistence", "tooling") else 9)
    return {
        "system_name": cfg.display_name, "version": cfg.version, "description": cfg.description,
        "lang": cfg.lang, "zones": ordered, "nodes": nodes, "edges": arch_edges, "scenarios": scenarios,
    }
