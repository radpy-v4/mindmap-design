"""Fill the two HTML templates (Markdown mind map and architecture map) safely."""

from __future__ import annotations

import json
import re
from html import escape
from importlib import resources
from pathlib import Path
from typing import Any

from .flow import analyze_python_file
from .parser import MarkdownMindMapParser, MindMapNode

_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$")


def _asset(name: str) -> str:
    return resources.files("mindmap_design").joinpath("assets", name).read_text(encoding="utf-8")


def safe_json(data: Any) -> str:
    """JSON that is safe to embed inside a ``<script>`` element."""
    text = json.dumps(data, default=lambda o: o.__dict__, ensure_ascii=False)
    return (text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _fill(template: str, pattern: str, values: dict[str, str]) -> str:
    """Single-pass substitution so substituted text is never re-scanned for placeholders."""
    return re.sub(pattern, lambda m: values[m.group(1)], template)


def _lang(lang: str) -> str:
    return lang if _LANG_RE.match(lang or "") else "en"


def _normalize_review_items(raw: Any, source: str | Path) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise ValueError(f"Reviews payload must be a JSON array of objects ({source})")
    normalized: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        raw_verdict = str(item.get("verdict", "info")).lower()
        kind_val = str(item.get("kind") or item.get("category") or "").lower()
        if not kind_val and raw_verdict in ("gap", "missing"):
            kind_val = raw_verdict
        verdict = raw_verdict if raw_verdict in ("bug", "risk", "ok", "info") else "info"
        raw_line = item.get("line")
        line_val = int(raw_line) if isinstance(raw_line, int) and not isinstance(raw_line, bool) else None
        raw_occ = item.get("occurrence")
        occ_val = int(raw_occ) if isinstance(raw_occ, int) and not isinstance(raw_occ, bool) and raw_occ >= 1 else None
        normalized.append({
            "code": str(item.get("code", "")),
            "target": str(item.get("target", "")),
            "file": str(item.get("file", "")),
            "line": line_val,
            "flag": str(item.get("flag") or "").strip().upper(),
            "occurrence": occ_val,
            "verdict": verdict,
            "kind": kind_val,
            "title": str(item.get("title", "")),
            "explanation": str(item.get("explanation", "")),
            "suggestion": str(item.get("suggestion", "")),
            "before": str(item.get("before", "")),
            "after": str(item.get("after", "")),
        })
    return normalized


def load_reviews(reviews: list[dict[str, Any]] | str | Path | None) -> list[dict[str, Any]]:
    """Load and normalize AI review verdict entries from a list, JSON file, or directory of JSON files."""
    if not reviews:
        return []
    if isinstance(reviews, (str, Path)):
        path = Path(reviews)
        if path.is_symlink() or not path.exists():
            raise FileNotFoundError(f"Reviews path not found: {reviews}")
        if path.is_dir():
            json_files = sorted(
                p for p in path.iterdir()
                if p.suffix.lower() == ".json" and not p.is_symlink() and p.is_file()
            )
            if not json_files:
                return []
            per_file: list[tuple[str, list[dict[str, Any]]]] = []
            code_sources: dict[str, set[str]] = {}
            for jf in json_files:
                items = _normalize_review_items(json.loads(jf.read_text(encoding="utf-8")), jf)
                per_file.append((jf.stem, items))
                for entry in items:
                    if entry["code"]:
                        code_sources.setdefault(entry["code"], set()).add(jf.stem)
            colliding = {code for code, stems in code_sources.items() if len(stems) > 1}
            merged: list[dict[str, Any]] = []
            for stem, items in per_file:
                for entry in items:
                    if entry["code"] in colliding:
                        entry["code"] = f"{stem}:{entry['code']}"
                    merged.append(entry)
            return merged
        if not path.is_file():
            raise FileNotFoundError(f"Reviews file not found: {reviews}")
        return _normalize_review_items(json.loads(path.read_text(encoding="utf-8")), path)
    return _normalize_review_items(reviews, "<in-memory>")


def render_mindmap_html(input_path: str | Path | MindMapNode, title: str | None = None, lang: str = "en",
                        reviews: list[dict[str, Any]] | None = None) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for a Markdown outline or direct ``MindMapNode`` IR."""
    if isinstance(input_path, MindMapNode):
        tree = input_path
        map_title = str(title or tree.label or "MindMap")
    else:
        in_file = Path(input_path)
        if not in_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        tree = MarkdownMindMapParser().parse_markdown(in_file.read_text(encoding="utf-8"))
        map_title = str(title or tree.label or in_file.stem.replace("_", " ").title())
    html = _fill(_asset("mindmap_template.html"), r"\{\{(TITLE|LANG|DATA_JSON|REVIEWS_JSON)\}\}", {
        "TITLE": escape(map_title, quote=True),
        "LANG": _lang(lang),
        "DATA_JSON": safe_json(tree),
        "REVIEWS_JSON": safe_json(reviews or []),
    })
    return html, map_title


def build_mindmap(input_path: str | Path | MindMapNode, output_path: str | Path | None = None,
                  title: str | None = None, lang: str = "en",
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Markdown outline or ``MindMapNode`` IR -> standalone interactive mind map HTML."""
    html, _ = render_mindmap_html(input_path, title=title, lang=lang, reviews=reviews)
    if output_path is not None:
        out = Path(output_path)
    elif isinstance(input_path, MindMapNode):
        raise ValueError("output_path is required when rendering a MindMapNode directly")
    else:
        out = Path(input_path).with_suffix(".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def validate_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Check an architecture spec and repair what can be repaired (never trusts the input)."""
    if not isinstance(spec, dict):
        raise ValueError("Architecture spec must be a JSON object")
    zones = [z for z in spec.get("zones", []) if isinstance(z, dict) and z.get("id")]
    nodes = [n for n in spec.get("nodes", []) if isinstance(n, dict) and n.get("id")]
    if not nodes:
        raise ValueError("Architecture spec needs at least one node (\"nodes\": [{\"id\": ..., \"title\": ...}])")
    zone_ids = {z["id"] for z in zones}
    if any(n.get("zone_id") not in zone_ids for n in nodes):
        if "unassigned" not in zone_ids:
            zones.append({"id": "unassigned", "name": "Unassigned", "subtitle": "", "color": "#94A3B8"})
        for n in nodes:
            if n.get("zone_id") not in zone_ids:
                n["zone_id"] = "unassigned"
    node_ids = {n["id"] for n in nodes}
    edges = [e for e in spec.get("edges", []) if isinstance(e, dict)
             and e.get("from") in node_ids and e.get("to") in node_ids]
    scenarios = []
    for sc in spec.get("scenarios", []) or []:
        if isinstance(sc, dict) and sc.get("id") and sc.get("steps"):
            for step in sc["steps"]:
                step["active_nodes"] = [n for n in step.get("active_nodes", []) if n in node_ids]
                step["active_edges"] = [k for k in step.get("active_edges", [])
                                        if all(part in node_ids for part in k.split("->"))]
            scenarios.append(sc)
    return {**spec, "zones": zones, "nodes": nodes, "edges": edges, "scenarios": scenarios}


def render_archmap_html(spec: dict[str, Any], title: str | None = None,
                        reviews: list[dict[str, Any]] | None = None) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for an architecture spec."""
    spec = validate_spec(spec)
    name = str(spec.get("system_name") or title or "Architecture Map")
    version = str(spec.get("version") or "")
    resolved_title = str(title or name)
    html = _fill(_asset("archmap_template.html"), r"__(TITLE|LANG|SYSTEM_NAME|VERSION|ARCH_DATA_JSON|REVIEWS_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": _lang(str(spec.get("lang", "en"))),
        "SYSTEM_NAME": escape(name),
        "VERSION": escape(f"v{version}" if version and not version.startswith("v") else version),
        "ARCH_DATA_JSON": safe_json(spec),
        "REVIEWS_JSON": safe_json(reviews or []),
    })
    return html, resolved_title


def build_archmap(spec: dict[str, Any], output_path: str | Path, title: str | None = None,
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Architecture spec (zones / nodes / edges / scenarios) -> standalone interactive HTML."""
    html, _ = render_archmap_html(spec, title=title, reviews=reviews)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def render_flow_html(flow_data: dict[str, Any], title: str | None = None,
                     reviews: list[dict[str, Any]] | None = None) -> tuple[str, str]:
    """Return ``(html, resolved_title)`` for a Visustin-style control-flow chart."""
    resolved_title = str(title or Path(str(flow_data.get("file", "FlowMap"))).name)
    html = _fill(_asset("flow_template.html"), r"__(TITLE|LANG|FLOW_DATA_JSON|REVIEWS_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": _lang(str(flow_data.get("lang", "en"))),
        "FLOW_DATA_JSON": safe_json(flow_data),
        "REVIEWS_JSON": safe_json(reviews or []),
    })
    return html, resolved_title


def build_flowmap(file_path: str | Path, output_path: str | Path | None = None,
                  func_name: str | None = None, title: str | None = None, lang: str = "en",
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Python source file -> standalone interactive control-flow flowchart HTML."""
    src = Path(file_path)
    flow_data = analyze_python_file(src, func_name=func_name, lang=lang)
    html, _ = render_flow_html(flow_data, title=title, reviews=reviews)
    out = Path(output_path) if output_path else src.with_name(f"{src.stem}_flow.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def build_unified(input_path: str | Path | MindMapNode, spec: dict[str, Any], output_path: str | Path,
                  title: str | None = None, lang: str = "en",
                  flow_data: dict[str, Any] | None = None,
                  reviews: list[dict[str, Any]] | None = None) -> Path:
    """Combine mind map + architecture map (+ optional flow map) into a single-file offline HTML studio."""
    mindmap_html, mm_title = render_mindmap_html(input_path, title=title, lang=lang, reviews=reviews)
    archmap_html, _ = render_archmap_html(spec, title=title, reviews=reviews)
    flow_html = ""
    if flow_data and flow_data.get("functions"):
        flow_html, _ = render_flow_html(flow_data, title=title, reviews=reviews)
    resolved_title = str(title or spec.get("system_name") or mm_title or "MindMap Design")
    html = _fill(_asset("unified_template.html"), r"__(TITLE|LANG|MINDMAP_HTML_JSON|ARCHMAP_HTML_JSON|FLOW_HTML_JSON)__", {
        "TITLE": escape(resolved_title, quote=True),
        "LANG": _lang(lang or str(spec.get("lang", "en"))),
        "MINDMAP_HTML_JSON": safe_json(mindmap_html),
        "ARCHMAP_HTML_JSON": safe_json(archmap_html),
        "FLOW_HTML_JSON": safe_json(flow_html),
    })
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
