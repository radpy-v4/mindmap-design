"""Generate a Markdown mind-map outline (project -> modules -> files -> symbols) from a scan."""

from __future__ import annotations

import re
from typing import Any

from .config import Config
from .modules import module_edges, plural
from .parser import MindMapNode
from .scanner import CodeGraph

TEXT = {
    "en": {"file": "file", "files": "files", "module": "module", "modules": "modules", "symbols": "symbols",
           "more": "… and {n} more files", "tables": "Tables used", "related": "Related", "routes": "Routes",
           "lines": "lines", "overview": "Overview", "rules": "Rules",
           "kind_class": "class", "kind_function": "function", "kind_method": "method",
           "line_word": "line", "more_syms": "… (+{n} more)"},
    "tr": {"file": "dosya", "files": "dosya", "module": "modül", "modules": "modül", "symbols": "sembol",
           "more": "… ve {n} dosya daha", "tables": "Kullanılan tablolar", "related": "İlişki", "routes": "Rotalar",
           "lines": "satır", "overview": "Genel Bakış", "rules": "Kurallar",
           "kind_class": "sınıf", "kind_function": "fonksiyon", "kind_method": "metot",
           "line_word": "satır", "more_syms": "… (+{n} daha)"},
}

_VERDICT_PRIORITY = {"bug": 0, "risk": 1, "info": 2, "ok": 3}


def clean(text: str, limit: int = 140) -> str:
    """Make arbitrary text safe for the Markdown parser (no tags, relations or line breaks)."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = text.replace("#", "").replace("[", "(").replace("]", ")")
    text = text.lstrip(">-*+ ")
    return text[: limit - 1] + "…" if len(text) > limit else text


def _norm_review_file(raw: Any) -> str:
    rel = str(raw or "").replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _reviews_by_file(reviews: list[dict[str, Any]] | None, known_files: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    if not reviews:
        return {}
    by_file: dict[str, list[dict[str, Any]]] = {}
    keys = list(known_files.keys())
    for rev in reviews:
        rf = _norm_review_file(rev.get("file"))
        if not rf:
            continue
        if rf in known_files:
            by_file.setdefault(rf, []).append(rev)
        else:
            for k in keys:
                if k.endswith("/" + rf) or rf.endswith("/" + k):
                    by_file.setdefault(k, []).append(rev)
    return by_file


def _sym_review_rank(sym: dict[str, Any], stem: str, file_reviews: list[dict[str, Any]] | None) -> int:
    if not file_reviews:
        return 99
    sname = str(sym.get("name") or "").lower()
    parent = str(sym.get("parent") or "").lower()
    qual = f"{parent}.{sname}" if parent else sname
    sid = str(sym.get("id") or "").lower()
    stem_qual = f"{stem.lower()}.{qual}" if stem else qual
    candidates = {sname, qual, sid, stem_qual}
    sline = int(sym.get("line") or 0)
    eline = int(sym.get("end_line") or sline)
    best = 99
    for rev in file_reviews:
        rt = str(rev.get("resolved_target") or rev.get("target") or "").strip().lower()
        rline = rev.get("line")
        line_hit = isinstance(rline, int) and not isinstance(rline, bool) and sline <= rline <= eline
        target_hit = bool(rt) and (
            rt in candidates
            or qual.endswith("." + rt)
            or (rt.startswith(qual + ".") and line_hit)
        )
        if target_hit or line_hit:
            rank = _VERDICT_PRIORITY.get(str(rev.get("verdict") or "info").lower(), 2)
            if rank < best:
                best = rank
    return best


def _select_file_symbols(
    info: dict[str, Any],
    limit: int,
    file_reviews: list[dict[str, Any]] | None = None,
    stem: str = "",
) -> tuple[list[dict[str, Any]], int]:
    """Select file symbols prioritizing review targets, returning ``(picked, hidden_top)``."""
    syms = info["symbols"]
    classes = [(idx, s) for idx, s in enumerate(syms) if s["kind"] == "class"]
    funcs = [(idx, s) for idx, s in enumerate(syms) if s["kind"] == "function"]
    all_top = classes + funcs

    ranked_top: list[tuple[int, int, int, bool, int, dict[str, Any]]] = []
    for idx, sym in all_top:
        all_members = sorted(
            (s for s in syms if s["kind"] == "method" and s["parent"] == sym["name"] and not s["name"].startswith("__")),
            key=lambda s: (_sym_review_rank(s, stem, file_reviews), s["name"].startswith("_"), s["line"]),
        )
        targeted_m = [m for m in all_members if _sym_review_rank(m, stem, file_reviews) < 99]
        other_m = [m for m in all_members if _sym_review_rank(m, stem, file_reviews) >= 99]
        picked_m = targeted_m + other_m[: max(0, 8 - len(targeted_m))]
        hidden_m = len(all_members) - len(picked_m)

        member_best = min((_sym_review_rank(m, stem, file_reviews) for m in all_members), default=99)
        eff_rank = min(_sym_review_rank(sym, stem, file_reviews), member_best)
        is_private = sym["name"].startswith("_") if sym["kind"] == "function" else False
        ranked_top.append((
            0 if eff_rank < 99 else 1,
            eff_rank,
            0 if sym["kind"] == "class" else 1,
            is_private,
            idx,
            {**sym, "members": picked_m, "hidden_members": hidden_m},
        ))

    ranked_top.sort(key=lambda item: item[:5])
    targeted_top = [item[5] for item in ranked_top if item[0] == 0]
    other_top = [item[5] for item in ranked_top if item[0] == 1]
    picked = targeted_top + other_top[: max(0, limit - len(targeted_top))]
    hidden_top = max(0, len(all_top) - len(picked))
    return picked, hidden_top


def _file_symbols(info: dict[str, Any], limit: int, file_reviews: list[dict[str, Any]] | None = None,
                  stem: str = "") -> list[dict[str, Any]]:
    """Classes (with a few public methods) first, then public functions; capped at ``limit`` entries."""
    picked, _ = _select_file_symbols(info, limit, file_reviews=file_reviews, stem=stem)
    return picked


def _trim(text: str, limit: int = 160) -> str:
    """Collapse whitespace without stripping ``#``, ``[``, or ``]`` for direct IR nodes."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


def build_mindmap_tree(graph: CodeGraph, modules: list[dict[str, Any]], cfg: Config,
                       reviews: list[dict[str, Any]] | None = None) -> MindMapNode:
    """Build a lossless ``MindMapNode`` tree directly from ``CodeGraph`` + ``modules`` (code mode IR)."""
    t = TEXT.get(cfg.lang, TEXT["en"])
    dependents = graph.dependents()
    reviews_map = _reviews_by_file(reviews, graph.files)
    titles = {m["id"]: m["title"] for m in modules}
    deps_by_module: dict[str, list[tuple[int, str]]] = {}
    for (a, b), n in module_edges(graph, modules).items():
        deps_by_module.setdefault(a, []).append((n, b))

    focal = {rel for rel, n in sorted(dependents.items(), key=lambda kv: -kv[1])[:3] if n >= 2}
    total_syms = sum(len(f["symbols"]) for f in graph.files.values())

    counter = 0

    def next_id() -> str:
        nonlocal counter
        counter += 1
        return f"node_{counter}"

    root = MindMapNode(
        id=next_id(),
        label=_trim(cfg.display_name, 80),
        depth=0,
        details=f"{plural(len(graph.files), t['file'], t['files'])} · {total_syms} {t['symbols']} · {plural(len(modules), t['module'], t['modules'])}",
        citation=_trim(cfg.description, 300) if cfg.description else None,
    )

    for mod in modules:
        files = mod["files"]
        sym_count = sum(len(graph.files[f]["symbols"]) for f in files)
        mod_details = f"{plural(len(files), t['file'], t['files'])} · {sym_count} {t['symbols']}" + (f" · {mod['dir']}/" if mod.get("dir") else "")
        cite_parts: list[str] = []
        if mod.get("desc"):
            cite_parts.append(_trim(mod["desc"], 300))
        if mod.get("rules"):
            rules_text = "; ".join(_trim(str(r), 120) for r in mod["rules"][:4])
            cite_parts.append(f"{t['rules']}: {rules_text}")
        relations = [
            _trim(titles[dep], 80)
            for _, dep in sorted(deps_by_module.get(mod["id"], []), reverse=True)[:3]
        ]
        mod_node = MindMapNode(
            id=next_id(),
            label=_trim(mod["title"], 80),
            depth=1,
            details=mod_details,
            citation="\n".join(cite_parts) if cite_parts else None,
            relations=relations,
            module_id=mod["id"],
        )

        ranked = sorted(files, key=lambda f: (-dependents.get(f, 0), -graph.files[f]["lines"], f))
        base = mod.get("dir", "")
        for rel in ranked[: cfg.max_files_per_module]:
            info = graph.files[rel]
            shown = rel[len(base) + 1:] if base and rel.startswith(base + "/") else rel
            detail = f"{rel} · {info['lines']} {t['lines']}"
            if info["tables"]:
                detail += f" · {t['tables']}: {', '.join(info['tables'][:6])}"
            is_focal = rel in focal
            file_node = MindMapNode(
                id=next_id(),
                label=_trim(shown, 90),
                depth=2,
                details=_trim(detail, 220),
                citation=_trim(info["doc"], 240) if info.get("doc") else None,
                tags=["focal"] if is_focal else [],
                accent=is_focal,
                file=rel,
                line=1,
                end_line=int(info.get("lines") or 1),
                module_id=mod["id"],
            )

            for route in info.get("routes", [])[:6]:
                rline = int(route.get("line") or 1)
                handler = route.get("handler") or ""
                rdet = f"{rel}:{rline}" + (f" ({handler})" if handler else "")
                file_node.children.append(MindMapNode(
                    id=next_id(),
                    label=_trim(route["route"], 80),
                    depth=3,
                    details=rdet,
                    citation=rdet,
                    file=rel,
                    line=rline,
                    end_line=rline,
                    module_id=mod["id"],
                ))

            stem = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            picked_syms, hidden_top = _select_file_symbols(
                info, cfg.max_symbols_per_file, file_reviews=reviews_map.get(rel), stem=stem
            )
            for sym in picked_syms:
                sline = int(sym["line"])
                eline = int(sym.get("end_line", sline))
                sid = str(sym.get("id") or f"{rel}::{sym['name']}")
                kind_lbl = t.get(f"kind_{sym['kind']}", sym["kind"])
                loc = f"{kind_lbl} · {rel}:{sline}"
                sym_node = MindMapNode(
                    id=next_id(),
                    label=f"{_trim(sym['name'], 60)}{'' if sym['kind'] == 'class' else '()'}",
                    depth=3,
                    details=loc,
                    citation=_trim(sym["doc"], 240) if sym.get("doc") else loc,
                    file=rel,
                    line=sline,
                    end_line=eline,
                    symbol_id=sid,
                    module_id=mod["id"],
                )
                for member in sym["members"]:
                    mline = int(member["line"])
                    m_eline = int(member.get("end_line", mline))
                    msid = str(member.get("id") or f"{rel}::{sym['name']}.{member['name']}")
                    mloc = f"{t['kind_method']} · {rel}:{mline}"
                    sym_node.children.append(MindMapNode(
                        id=next_id(),
                        label=f"{_trim(member['name'], 60)}()",
                        depth=4,
                        details=mloc,
                        citation=_trim(member["doc"], 240) if member.get("doc") else mloc,
                        file=rel,
                        line=mline,
                        end_line=m_eline,
                        symbol_id=msid,
                        module_id=mod["id"],
                    ))
                if sym.get("hidden_members", 0) > 0:
                    sym_node.children.append(MindMapNode(
                        id=next_id(),
                        label=t["more_syms"].format(n=sym["hidden_members"]),
                        depth=4,
                        tags=["more"],
                        file=rel,
                        module_id=mod["id"],
                    ))
                file_node.children.append(sym_node)
            if hidden_top > 0:
                file_node.children.append(MindMapNode(
                    id=next_id(),
                    label=t["more_syms"].format(n=hidden_top),
                    depth=3,
                    tags=["more"],
                    file=rel,
                    module_id=mod["id"],
                ))
            mod_node.children.append(file_node)

        hidden = len(ranked) - cfg.max_files_per_module
        if hidden > 0:
            mod_node.children.append(MindMapNode(
                id=next_id(),
                label=t["more"].format(n=hidden),
                depth=2,
                tags=["more"],
                module_id=mod["id"],
            ))
        root.children.append(mod_node)
    return root


def build_outline(graph: CodeGraph, modules: list[dict[str, Any]], cfg: Config,
                  reviews: list[dict[str, Any]] | None = None) -> str:
    t = TEXT.get(cfg.lang, TEXT["en"])
    dependents = graph.dependents()
    reviews_map = _reviews_by_file(reviews, graph.files)
    titles = {m["id"]: m["title"] for m in modules}
    deps_by_module: dict[str, list[tuple[int, str]]] = {}
    for (a, b), n in module_edges(graph, modules).items():
        deps_by_module.setdefault(a, []).append((n, b))

    focal = {rel for rel, n in sorted(dependents.items(), key=lambda kv: -kv[1])[:3] if n >= 2}
    total_syms = sum(len(f["symbols"]) for f in graph.files.values())

    out = [f"# {clean(cfg.display_name, 80)}", "",
           f"{plural(len(graph.files), t['file'], t['files'])} · {total_syms} {t['symbols']} · {plural(len(modules), t['module'], t['modules'])}"]
    if cfg.description:
        out.append(f"> {clean(cfg.description, 300)}")
    out.append("")

    for mod in modules:
        files = mod["files"]
        sym_count = sum(len(graph.files[f]["symbols"]) for f in files)
        out += [f"## {clean(mod['title'], 80)}",
                f"{plural(len(files), t['file'], t['files'])} · {sym_count} {t['symbols']}" + (f" · {mod['dir']}/" if mod.get("dir") else "")]
        if mod.get("desc"):
            out.append(f"> {clean(mod['desc'], 300)}")
        if mod.get("rules"):
            rules_text = "; ".join(clean(str(r), 120) for r in mod["rules"][:4])
            out.append(f"> {t['rules']}: {rules_text}")
        for _, dep in sorted(deps_by_module.get(mod["id"], []), reverse=True)[:3]:
            out.append(f"[{t['related']}: {clean(titles[dep], 80)}]")

        ranked = sorted(files, key=lambda f: (-dependents.get(f, 0), -graph.files[f]["lines"], f))
        base = mod.get("dir", "")
        for rel in ranked[: cfg.max_files_per_module]:
            info = graph.files[rel]
            shown = rel[len(base) + 1:] if base and rel.startswith(base + "/") else rel
            tag = " #focal" if rel in focal else ""
            out.append(f"- {clean(shown, 90)}{tag}")
            detail = f"{rel} · {info['lines']} {t['lines']}"
            if info["tables"]:
                detail += f" · {t['tables']}: {', '.join(info['tables'][:6])}"
            out.append(f"  {clean(detail, 220)}")
            if info["doc"]:
                out.append(f"  > {clean(info['doc'])}")
            for route in info["routes"][:6]:
                out.append(f"  - {clean(route['route'], 80)}")
            stem = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            picked_syms, hidden_top = _select_file_symbols(
                info, cfg.max_symbols_per_file, file_reviews=reviews_map.get(rel), stem=stem
            )
            for sym in picked_syms:
                out.append(f"  - {clean(sym['name'], 60)}{'' if sym['kind'] == 'class' else '()'}")
                kind_lbl = t.get(f"kind_{sym['kind']}", sym["kind"])
                fallback = f"{kind_lbl} · {t['line_word']} {sym['line']}"
                out.append("    > " + clean(sym["doc"] or fallback))
                for member in sym["members"]:
                    out.append(f"    - {clean(member['name'], 60)}()")
                    if member["doc"]:
                        out.append(f"      > {clean(member['doc'])}")
                if sym.get("hidden_members", 0) > 0:
                    out.append(f"    - {t['more_syms'].format(n=sym['hidden_members'])}")
            if hidden_top > 0:
                out.append(f"  - {t['more_syms'].format(n=hidden_top)}")
        hidden = len(ranked) - cfg.max_files_per_module
        if hidden > 0:
            out.append(f"- {t['more'].format(n=hidden)}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"
