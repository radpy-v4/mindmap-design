"""Generate a Markdown mind-map outline (project -> modules -> files -> symbols) from a scan."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import Config
from .modules import module_edges, plural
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
        picked.append({**fn, "members": []})
    return picked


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
