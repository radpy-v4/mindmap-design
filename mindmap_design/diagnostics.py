"""Pure-Python structural graph diagnostics: SPOF (bridges & articulation points), centrality, MST, balance, and blind spots."""

from __future__ import annotations

import contextlib
import json
from collections import defaultdict, deque
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from statistics import median
from typing import Any

from .docs import FINDINGS_SCHEMA_VERSION
from .modules import detect_cycles, module_of_file, resolve_scope
from .query import _stale_note
from .query._base import _symbol_id
from .query.relations import _BARREL_NAMES, _naming_matches_test
from .scanner import is_test_file

SCHEMA_VERSION = 1
MAX_FILE_CENTRALITY_NODES = 300

_ENTRY_BASENAMES = {
    "__init__.py", "__main__.py", "main.py", "app.py", "cli.py", "manage.py",
    "server.py", "wsgi.py", "asgi.py", "index.js", "index.ts", "index.tsx",
    "main.go", "main.rs", "program.cs",
}


def find_articulation_and_bridges(
    nodes: Iterable[str],
    undirected_edges: Iterable[tuple[str, str]],
) -> tuple[list[str], list[dict[str, str]]]:
    """Iterative Tarjan O(V + E) algorithm for articulation points and bridge edges."""
    node_list = sorted(set(nodes))
    adj: dict[str, list[str]] = {n: [] for n in node_list}
    seen_edges: set[tuple[str, str]] = set()
    for u, v in undirected_edges:
        if u == v or u not in adj or v not in adj:
            continue
        pair = (u, v) if u < v else (v, u)
        if pair in seen_edges:
            continue
        seen_edges.add(pair)
        adj[u].append(v)
        adj[v].append(u)
    for n in node_list:
        adj[n].sort()

    disc: dict[str, int] = {}
    low: dict[str, int] = {}
    parent: dict[str, str | None] = {}
    ap: set[str] = set()
    bridges: list[tuple[str, str]] = []
    timer = 0

    for root in node_list:
        if root in disc:
            continue
        parent[root] = None
        disc[root] = low[root] = timer
        timer += 1
        root_children = 0
        # Stack entries: (node, neighbor_index)
        stack: list[tuple[str, int]] = [(root, 0)]
        while stack:
            u, idx = stack[-1]
            nbrs = adj[u]
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                if v not in disc:
                    parent[v] = u
                    if u == root:
                        root_children += 1
                    disc[v] = low[v] = timer
                    timer += 1
                    stack.append((v, 0))
                elif v != parent[u]:
                    low[u] = min(low[u], disc[v])
            else:
                stack.pop()
                p = parent[u]
                if p is not None:
                    low[p] = min(low[p], low[u])
                    if low[u] > disc[p]:
                        bridges.append((p, u) if p < u else (u, p))
                    if p != root and low[u] >= disc[p]:
                        ap.add(p)
                elif root_children > 1:
                    ap.add(root)

    bridges_out = [{"from": a, "to": b} for a, b in sorted(set(bridges))]
    return sorted(ap), bridges_out


def compute_centrality(
    nodes: Iterable[str],
    directed_edges: Iterable[tuple[str, str]],
) -> dict[str, dict[str, Any]]:
    """Compute in/out degree and unweighted Brandes betweenness centrality (O(V * E))."""
    node_list = sorted(set(nodes))
    adj: dict[str, list[str]] = {n: [] for n in node_list}
    in_deg: dict[str, int] = {n: 0 for n in node_list}
    out_deg: dict[str, int] = {n: 0 for n in node_list}

    seen_dir: set[tuple[str, str]] = set()
    for u, v in directed_edges:
        if u == v or u not in adj or v not in adj or (u, v) in seen_dir:
            continue
        seen_dir.add((u, v))
        adj[u].append(v)
        out_deg[u] += 1
        in_deg[v] += 1
    for n in node_list:
        adj[n].sort()

    bc: dict[str, float] = {n: 0.0 for n in node_list}
    for s in node_list:
        stack: list[str] = []
        preds: dict[str, list[str]] = {w: [] for w in node_list}
        sigma: dict[str, int] = {w: 0 for w in node_list}
        sigma[s] = 1
        dist: dict[str, int] = {w: -1 for w in node_list}
        dist[s] = 0
        q: deque[str] = deque([s])
        while q:
            v = q.popleft()
            stack.append(v)
            for w in adj[v]:
                if dist[w] < 0:
                    q.append(w)
                    dist[w] = dist[v] + 1
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    preds[w].append(v)
        delta: dict[str, float] = {w: 0.0 for w in node_list}
        while stack:
            w = stack.pop()
            for v in preds[w]:
                if sigma[w]:
                    delta[v] += (sigma[v] / sigma[w]) * (1.0 + delta[w])
            if w != s:
                bc[w] += delta[w]

    n_cnt = len(node_list)
    norm = float((n_cnt - 1) * (n_cnt - 2)) if n_cnt > 2 else 1.0
    return {
        n: {
            "in_degree": in_deg[n],
            "out_degree": out_deg[n],
            "total_degree": in_deg[n] + out_deg[n],
            "betweenness": round(bc[n] / norm, 4) if norm > 0 else 0.0,
        }
        for n in node_list
    }


def compute_mst(
    nodes: Iterable[str],
    weighted_edges: Iterable[tuple[str, str, int]],
) -> dict[str, Any]:
    """Kruskal maximum-weight spanning forest backbone over undirected weighted edges."""
    node_list = sorted(set(nodes))
    parent: dict[str, str] = {n: n for n in node_list}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    undirected: dict[tuple[str, str], int] = defaultdict(int)
    for u, v, w in weighted_edges:
        if u == v or u not in parent or v not in parent:
            continue
        pair = (u, v) if u < v else (v, u)
        undirected[pair] += max(1, int(w))

    ranked = sorted(undirected.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))
    mst_edges: list[dict[str, Any]] = []
    total_weight = 0
    for (u, v), w in ranked:
        ru, rv = find(u), find(v)
        if ru != rv:
            parent[ru] = rv
            mst_edges.append({"from": u, "to": v, "weight": w})
            total_weight += w

    all_weight = sum(undirected.values())
    return {
        "edge_count": len(mst_edges),
        "total_weight": total_weight,
        "coverage_ratio": round(total_weight / all_weight, 3) if all_weight else 1.0,
        "edges": mst_edges,
    }


def compute_tree_balance(modules: list[dict[str, Any]]) -> dict[str, Any]:
    """Measure module size distribution and flag oversized or shallow outlier branches."""
    if not modules:
        return {"module_count": 0, "min_files": 0, "median_files": 0, "max_files": 0, "max_to_median_ratio": 1.0, "outliers": []}
    sizes = [(m["id"], m["title"], len(m.get("files") or [])) for m in modules]
    counts = [s[2] for s in sizes]
    med = float(median(counts))
    min_f = min(counts)
    max_f = max(counts)
    ratio = round(max_f / med, 2) if med > 0 else float(max_f)
    outliers = [
        {"id": mid, "title": title, "files": cnt}
        for mid, title, cnt in sorted(sizes, key=lambda x: (-x[2], x[0]))
        if med > 0 and cnt >= max(10, int(med * 2.5))
    ]
    return {
        "module_count": len(modules),
        "min_files": min_f,
        "median_files": med,
        "max_files": max_f,
        "max_to_median_ratio": ratio,
        "outliers": outliers,
    }


def compute_blind_spots(
    data: dict[str, Any],
    modules: list[dict[str, Any]],
    *,
    active_files: set[str] | None = None,
    findings_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Identify untested hub files, isolated non-entry files, and swallowed-exception hotspots."""
    files = data.get("files") or {}
    in_deg: dict[str, int] = defaultdict(int)
    out_deg: dict[str, int] = defaultdict(int)
    for src, dst, _ in data.get("edges") or []:
        if active_files is not None and src not in active_files and dst not in active_files:
            continue
        in_deg[dst] += 1
        out_deg[src] += 1

    candidates: list[str] = []
    for rel, info in sorted(files.items()):
        if active_files is not None and rel not in active_files:
            continue
        if info.get("role") == "test":
            continue
        candidates.append(rel)

    hub_files = [rel for rel in candidates if in_deg[rel] >= 2]
    hub_files.sort(key=lambda r: (-in_deg[r], r))

    # Pre-index test links in one pass instead of calling query_tests_for 40 times.
    test_files = [rel for rel, info in files.items() if info.get("role") == "test" or is_test_file(rel)]
    test_set = set(test_files)
    edges_list = data.get("edges") or []
    edge_pairs = {(src, dst) for src, dst, *_ in edges_list}
    test_imported_files = {dst for src, dst, *_ in edges_list if src in test_set}
    callers_by_id = data.get("callers_by_id") or {}
    callers_map = data.get("callers") or {}
    tested_sids = {
        sid for sid, calls in callers_by_id.items()
        if any(c.get("file") in test_set for c in calls)
    }
    tested_names = {
        name for name, calls in callers_map.items()
        if any(c.get("file") in test_set for c in calls)
    }

    def _has_test(rel: str) -> bool:
        if rel in test_imported_files:
            return True
        p = PurePosixPath(rel)
        if p.name not in _BARREL_NAMES:
            parent = p.parent
            for bname in _BARREL_NAMES:
                barrel = bname if parent == PurePosixPath(".") else f"{parent.as_posix()}/{bname}"
                if barrel in test_imported_files and (barrel, rel) in edge_pairs:
                    return True
        syms = files.get(rel, {}).get("symbols") or []
        if any(_symbol_id(rel, s) in tested_sids or s.get("name") in tested_names for s in syms):
            return True
        stem = p.stem
        return stem != "__init__" and any(_naming_matches_test(tf, stem) for tf in test_files)

    untested_hubs: list[dict[str, Any]] = []
    tested_hubs = 0
    for rel in hub_files[:40]:
        if _has_test(rel):
            tested_hubs += 1
        else:
            untested_hubs.append({"file": rel, "in_degree": in_deg[rel], "evidence": "verified"})

    isolated_files: list[dict[str, Any]] = []
    for rel in candidates:
        if in_deg[rel] == 0 and out_deg[rel] == 0:
            if PurePosixPath(rel).name.lower() in _ENTRY_BASENAMES:
                continue
            isolated_files.append({"file": rel, "evidence": "verified"})

    swallowed_counts: dict[str, int] = defaultdict(int)
    if findings_data:
        for f in findings_data.get("findings") or []:
            fpath = str(f.get("file") or "")
            if active_files is not None and fpath not in active_files:
                continue
            if f.get("code") == "SWALLOWED_EXCEPTION":
                swallowed_counts[fpath] += 1
    swallowed_hotspots = [
        {"file": f, "count": cnt, "evidence": "verified"}
        for f, cnt in sorted(swallowed_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    considered_hubs = min(len(hub_files), 40)
    tested_hub_ratio = round(tested_hubs / considered_hubs, 3) if considered_hubs else 1.0
    return {
        "hub_count": considered_hubs,
        "tested_hub_count": tested_hubs,
        "tested_hub_ratio": tested_hub_ratio,
        "untested_hubs": untested_hubs,
        "isolated_files": isolated_files,
        "swallowed_exception_hotspots": swallowed_hotspots,
    }


def extract_ghost_nodes(reviews_items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Surface AI-suggested missing rules/gaps from reviews.json separately as ``ai_hypothesis``."""
    ghosts: list[dict[str, Any]] = []
    for idx, r in enumerate(reviews_items or [], 1):
        verdict = str(r.get("verdict") or "").lower()
        cat = str(r.get("category") or r.get("kind") or "").lower()
        if verdict in ("gap", "missing") or cat in ("gap", "missing", "ghost"):
            ghosts.append({
                "id": f"ghost_{idx}",
                "title": str(r.get("title") or r.get("code") or "Missing scenario"),
                "file": str(r.get("file") or ""),
                "target": str(r.get("target") or ""),
                "detail": str(r.get("detail") or r.get("fix") or ""),
                "evidence": "ai_hypothesis",
            })
    return ghosts


def load_audit_findings(
    out_dir: Path,
    scope: str | None,
    graph: Any,
    modules: list[dict[str, Any]],
    cfg: Any = None,
) -> dict[str, Any] | None:
    """Load scoped ``static_findings.json`` first when ``scope`` is set, falling back to root."""
    candidates: list[Path] = []
    if scope:
        with contextlib.suppress(ValueError):
            scope_dir_name = resolve_scope(scope, graph, modules, cfg)[0]
            candidates.append(out_dir / "scopes" / scope_dir_name / "static_findings.json")
    candidates.append(out_dir / "static_findings.json")
    for path in candidates:
        if not path.is_symlink() and path.is_file():
            with contextlib.suppress(OSError, ValueError, json.JSONDecodeError):
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict) and payload.get("version") == FINDINGS_SCHEMA_VERSION:
                    return payload
    return None


def run_audit(
    data: dict[str, Any],
    modules: list[dict[str, Any]],
    *,
    scope: str | None = None,
    preset: str = "quick_triage",
    include_mst: bool = True,
    findings_data: dict[str, Any] | None = None,
    reviews_items: list[dict[str, Any]] | None = None,
    include_tests: bool = False,
) -> dict[str, Any]:
    """Run deterministic structural graph diagnostics (SPOF, bottlenecks, MST, balance, blind spots)."""
    if preset not in ("quick_triage", "strict_audit"):
        raise ValueError(f"invalid preset '{preset}'; expected 'quick_triage' or 'strict_audit'")

    # Build lightweight graph proxy for cycle/scope helpers
    files = data.get("files") or {}
    edges_raw = data.get("edges") or []

    class _GraphView:
        def __init__(self) -> None:
            self.files = files
            self.edges = {(a, b): int(w) for a, b, w in edges_raw}

    gview = _GraphView()
    active_modules = modules
    active_files: set[str] | None = None
    if scope:
        _, active_modules, active_files, _ = resolve_scope(scope, gview, modules, None)  # type: ignore[arg-type]
    else:
        active_files = {rel for rel, info in files.items() if include_tests or info.get("role") != "test"}

    # Module-level graph
    owner = module_of_file(active_modules)
    mod_nodes = sorted(m["id"] for m in active_modules)
    mod_edges_w: dict[tuple[str, str], int] = defaultdict(int)
    for src, dst, w in edges_raw:
        if active_files is not None and (src not in active_files or dst not in active_files):
            continue
        a, b = owner.get(src), owner.get(dst)
        if a and b and a != b:
            mod_edges_w[(a, b)] += int(w or 1)

    # File-level vs module-level cap (V <= 300)
    file_nodes = sorted(active_files) if active_files is not None else sorted(files)
    file_dir_edges = [
        (src, dst, int(w or 1))
        for src, dst, w in edges_raw
        if src in file_nodes and dst in file_nodes and src != dst
    ]
    if len(file_nodes) <= MAX_FILE_CENTRALITY_NODES and len(file_nodes) > 0:
        centrality_level = "file"
        c_nodes = file_nodes
        c_edges = [(s, d) for s, d, _ in file_dir_edges]
        c_weighted = file_dir_edges
    else:
        centrality_level = "module"
        c_nodes = mod_nodes
        c_edges = list(mod_edges_w.keys())
        c_weighted = [(a, b, w) for (a, b), w in mod_edges_w.items()]

    ap, bridges = find_articulation_and_bridges(c_nodes, c_edges)
    cent = compute_centrality(c_nodes, c_edges)
    bottlenecks = [
        {"node": n, **metrics, "evidence": "verified"}
        for n, metrics in sorted(
            cent.items(),
            key=lambda kv: (-kv[1]["betweenness"], -kv[1]["total_degree"], kv[0]),
        )
        if metrics["betweenness"] > 0 or metrics["total_degree"] >= 2
    ]

    mst_info = compute_mst(c_nodes, c_weighted) if include_mst else {"edge_count": 0, "total_weight": 0, "coverage_ratio": 0.0, "edges": []}
    cycles = detect_cycles(data, active_modules, active_files=active_files, include_tests=include_tests)
    mods_in_cycles = {m for cyc in cycles["module_cycles"] for m in cyc}
    acyclic_ratio = round((len(active_modules) - len(mods_in_cycles)) / len(active_modules), 3) if active_modules else 1.0

    balance = compute_tree_balance(active_modules)
    blind_spots = compute_blind_spots(data, active_modules, active_files=active_files, findings_data=findings_data)
    ghosts = extract_ghost_nodes(reviews_items)

    cap = 10 if preset == "quick_triage" else 50
    return {
        "schema_version": SCHEMA_VERSION,
        "preset": preset,
        "scope": scope,
        "stale": bool(data.get("_stale")),
        "summary": {
            "node_count": len(c_nodes),
            "module_count": len(active_modules),
            "centrality_level": centrality_level,
            "spof_count": len(ap),
            "bridge_count": len(bridges),
            "cycle_count": len(cycles["module_cycles"]) + len(cycles["file_cycles"]),
            "acyclic_module_ratio": acyclic_ratio,
            "tested_hub_ratio": blind_spots["tested_hub_ratio"],
            "ghost_count": len(ghosts),
        },
        "articulation_points": [{"node": n, "evidence": "verified"} for n in ap[:cap]],
        "bridges": [{**b, "evidence": "verified"} for b in bridges[:cap]],
        "bottlenecks": bottlenecks[:cap],
        "mst": {**mst_info, "edges": mst_info["edges"][:cap]},
        "tree_balance": balance,
        "blind_spots": {
            "untested_hubs": blind_spots["untested_hubs"][:cap],
            "isolated_files": blind_spots["isolated_files"][:cap],
            "swallowed_exception_hotspots": blind_spots["swallowed_exception_hotspots"][:cap],
        },
        "ghost_nodes": ghosts[:cap],
    }


def format_audit_result(res: dict[str, Any], lang: str = "en") -> str:
    is_tr = lang == "tr"
    s = res["summary"]
    stale = _stale_note(res, lang=lang)
    lines = [
        (
            f"Yapısal Graf Denetimi (preset={res['preset']}, düzey={s['centrality_level']}): "
            f"{s['spof_count']} SPOF, {s['bridge_count']} köprü, {s['cycle_count']} döngü, "
            f"döngüsüz modül={s['acyclic_module_ratio']}, testli hub={s['tested_hub_ratio']}"
        ) if is_tr else (
            f"Structural Graph Audit (preset={res['preset']}, level={s['centrality_level']}): "
            f"{s['spof_count']} SPOF, {s['bridge_count']} bridge(s), {s['cycle_count']} cycle(s), "
            f"acyclic_modules={s['acyclic_module_ratio']}, tested_hubs={s['tested_hub_ratio']}"
        )
    ]
    if res["articulation_points"]:
        lines.append(("Artikülasyon noktaları (SPOF) [kanıtlanmış]: " if is_tr else "Articulation points (SPOF) [verified]: ")
                     + ", ".join(x["node"] for x in res["articulation_points"][:10]))
    if res["bridges"]:
        lines.append(("Köprü kenarları [kanıtlanmış]: " if is_tr else "Bridge edges [verified]: ")
                     + ", ".join(f"{b['from']}—{b['to']}" for b in res["bridges"][:10]))
    if res["bottlenecks"]:
        lines.append("Darboğazlar [kanıtlanmış]:" if is_tr else "Bottlenecks [verified]:")
        for b in res["bottlenecks"][:8]:
            lines.append(f"  {b['node']} (betweenness={b['betweenness']}, in={b['in_degree']}, out={b['out_degree']})")
    bs = res["blind_spots"]
    if bs["untested_hubs"]:
        lines.append(("Testsiz hub dosyalar [kanıtlanmış]: " if is_tr else "Untested hub files [verified]: ")
                     + ", ".join(f"{h['file']} (in={h['in_degree']})" for h in bs["untested_hubs"][:8]))
    if res["ghost_nodes"]:
        lines.append(f"AI Varsayımı / Hayalet Düğümler ({len(res['ghost_nodes'])}):" if is_tr else f"AI Hypothesis / Ghost Nodes ({len(res['ghost_nodes'])}):")
        for g in res["ghost_nodes"][:5]:
            lines.append(f"  {g['title']} ({g['file'] or 'project'}) [ai_hypothesis]")
    return "\n".join(lines) + stale
