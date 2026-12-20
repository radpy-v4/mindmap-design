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
           "lines": "lines", "overview": "Overview", "rules": "Rules"},
    "tr": {"file": "dosya", "files": "dosya", "module": "modül", "modules": "modül", "symbols": "sembol",
           "more": "… ve {n} dosya daha", "tables": "Kullanılan tablolar", "related": "İlişki", "routes": "Rotalar",
           "lines": "satır", "overview": "Genel Bakış", "rules": "Kurallar"},
}


def clean(text: str, limit: int = 140) -> str:
    """Make arbitrary text safe for the Markdown parser (no tags, relations or line breaks)."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = text.replace("#", "").replace("[", "(").replace("]", ")")
    text = text.lstrip(">-*+ ")
    return text[: limit - 1] + "…" if len(text) > limit else text


def _file_symbols(info: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    """Classes (with a few public methods) first, then public functions; capped at ``limit`` entries."""
    syms = info["symbols"]
    classes = [s for s in syms if s["kind"] == "class"]
    funcs = sorted((s for s in syms if s["kind"] == "function"), key=lambda s: s["name"].startswith("_"))
    picked: list[dict[str, Any]] = []
    for cls in classes[:limit]:
        methods = sorted((s for s in syms if s["kind"] == "method" and s["parent"] == cls["name"] and not s["name"].startswith("__")),
                         key=lambda s: (s["name"].startswith("_"), s["line"]))
        picked.append({**cls, "members": methods[:8]})
    for fn in funcs[: max(0, limit - len(picked))]:
        members = sorted((s for s in syms if s["kind"] == "method" and s["parent"] == fn["name"] and not s["name"].startswith("__")),
                         key=lambda s: (s["name"].startswith("_"), s["line"]))
        picked.append({**fn, "members": members[:8]})
    return picked


def _trim(text: str, limit: int = 160) -> str:
    """Collapse whitespace without stripping ``#``, ``[``, or ``]`` for direct IR nodes."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


def build_mindmap_tree(graph: CodeGraph, modules: list[dict[str, Any]], cfg: Config) -> MindMapNode:
    """Build a lossless ``MindMapNode`` tree directly from ``CodeGraph`` + ``modules`` (code mode IR)."""
    t = TEXT.get(cfg.lang, TEXT["en"])
    dependents = graph.dependents()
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

            for sym in _file_symbols(info, cfg.max_symbols_per_file):
                sline = int(sym["line"])
                eline = int(sym.get("end_line", sline))
                sid = str(sym.get("id") or f"{rel}::{sym['name']}")
                loc = f"{sym['kind']} · {rel}:{sline}"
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
                    mloc = f"method · {rel}:{mline}"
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
                file_node.children.append(sym_node)
            mod_node.children.append(file_node)

        hidden = len(ranked) - cfg.max_files_per_module
        if hidden > 0:
            mod_node.children.append(MindMapNode(
                id=next_id(),
                label=t["more"].format(n=hidden),
                depth=2,
                module_id=mod["id"],
            ))
        root.children.append(mod_node)
    return root


def build_outline(graph: CodeGraph, modules: list[dict[str, Any]], cfg: Config) -> str:
    t = TEXT.get(cfg.lang, TEXT["en"])
    dependents = graph.dependents()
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
            for sym in _file_symbols(info, cfg.max_symbols_per_file):
                out.append(f"  - {clean(sym['name'], 60)}{'' if sym['kind'] == 'class' else '()'}")
                fallback = "{} · line {}".format(sym["kind"], sym["line"])
                out.append("    > " + clean(sym["doc"] or fallback))
                for member in sym["members"]:
                    out.append(f"    - {clean(member['name'], 60)}()")
                    if member["doc"]:
                        out.append(f"      > {clean(member['doc'])}")
        hidden = len(ranked) - cfg.max_files_per_module
        if hidden > 0:
            out.append(f"- {t['more'].format(n=hidden)}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"
