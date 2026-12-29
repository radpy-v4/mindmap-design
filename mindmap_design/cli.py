"""Command line interface: ``mindmap build|init|scan|render|archmap``."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from . import __version__
from .autospec import build_arch_spec
from .config import CONFIG_NAMES, Config, ConfigError, load_config
from .diagnostics import format_audit_result, load_audit_findings, run_audit
from .docs import (
    FINDINGS_SCHEMA_VERSION,
    build_report_payload,
    compute_audit_coverage,
    is_fresh_finding_stamp,
    write_docs,
    write_review_report,
    write_static_findings,
    write_static_findings_json,
)
from .flow import analyze_project, analyze_python_file
from .modules import (
    build_modules,
    check_arch_rules,
    detect_cycles,
    diff_arch_snapshots,
    flat_mega_warnings,
    format_diff_arch,
    module_of_file,
    resolve_scope,
    unmatched_patterns,
)
from .outline import build_mindmap_tree, build_outline
from .query import (
    QUERY_KINDS,
    format_dead_code_candidates,
    format_diff_result,
    format_query_result,
    load_graph_data,
    query_dead_code_candidates,
    query_diff,
    run_query,
)
from .remediation import build_remediation_plan
from .render import (
    build_archmap,
    build_mindmap,
    build_unified,
    format_review_validation,
    load_reviews,
    render_flow_html,
    validate_reviews,
)
from .scanner import CodeGraph

COMMANDS = {"build", "init", "scan", "render", "archmap", "merge", "query", "flow", "report", "diff-arch", "diff", "audit", "install-skill"}

SKILL_FILES = (
    "SKILL.md",
    "references/authoring-contract.md",
    "references/delivery-contract.md",
    "references/review-contract.md",
    "references/remediation-plan-contract.md",
)

_AGENT_SKILL_DIRS: dict[str, tuple[str, str]] = {
    "agents": (".agents/skills", ".agents/skills"),
    "antigravity": (".agents/skills", ".gemini/config/skills"),
    "claude": (".claude/skills", ".claude/skills"),
    "cursor": (".cursor/skills", ".cursor/skills"),
}


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _project(args: argparse.Namespace):
    root = Path(args.project).resolve()
    if not root.is_dir():
        raise SystemExit(f"error: '{args.project}' is not a directory")
    cfg = load_config(root, Path(args.config).resolve() if getattr(args, "config", None) else None)
    if getattr(args, "name", None):
        cfg.name = args.name
    if getattr(args, "lang", None):
        cfg.lang = args.lang
    if getattr(args, "include_tests", False):
        cfg.include_tests = True
    return root, cfg


def _run_review_validation(
    reviews: list[dict[str, Any]],
    graph_files: dict[str, Any] | None,
    project_root: Path | None,
    *,
    strict: bool,
) -> bool:
    if not reviews:
        return True
    vres = validate_reviews(reviews, graph_files, project_root, strict=strict, require_before=strict)
    for msg in format_review_validation(vres, strict=strict):
        print(msg, file=sys.stderr)
    return not (strict and not vres["ok"])


def _graph_dict(graph: CodeGraph) -> dict[str, Any]:
    return {
        "files": graph.files,
        "edges": [[a, b, w] for (a, b), w in sorted(graph.edges.items())],
        "callers": dict(graph.callers),
        "callers_by_id": dict(graph.callers_by_id),
        "truncated": {
            "callers": graph.truncated_callers,
            "callers_by_id": graph.truncated_callers_by_id,
        },
    }


@dataclass
class BuildResult:
    """Structured result of ``build_project`` shared by CLI and MCP."""

    files_scanned: int = 0
    symbols_count: int = 0
    modules_count: int = 0
    edges_count: int = 0
    code_graph_path: Path | None = None
    output_dir: Path | None = None
    warnings: list[str] = field(default_factory=list)
    unparsed_files: list[str] = field(default_factory=list)
    arch_violations: list[dict[str, Any]] = field(default_factory=list)
    file_cycles: int = 0
    module_cycles: int = 0
    lines: list[str] = field(default_factory=list)
    failed: bool = False
    error: str = ""


def _emit_arch_violations(arch_violations: list[dict[str, Any]], lines: list[str]) -> None:
    if not arch_violations:
        return
    sample = ", ".join(f"{v['src_file']}:{v['line']}" for v in arch_violations[:3])
    more = f" (+{len(arch_violations) - 3} more)" if len(arch_violations) > 3 else ""
    lines.append(f"Arch violations     -> {len(arch_violations)} violation(s) ({sample}{more})")


def _write_docs_and_graph(
    graph: CodeGraph,
    render_modules: list[dict[str, Any]],
    all_modules: list[dict[str, Any]],
    cfg: Config,
    root_out_dir: Path,
    render_out_dir: Path,
    *,
    docs: bool,
    refresh_readmes: bool,
    use_cache: bool,
    lines: list[str],
) -> Path:
    if docs:
        written = write_docs(
            graph, render_modules, cfg, render_out_dir / "docs",
            refresh_readmes=refresh_readmes, all_modules=all_modules,
        )
        lines.append(f"Markdown docs       -> {render_out_dir / 'docs'} ({len(written)} files)")
    graph_path = root_out_dir / "code_graph.json"
    graph.save(graph_path, scan_cache=use_cache)
    lines.append(f"Code graph          -> {graph_path}")
    return graph_path


def _load_fresh_cached_findings(
    out_dir: Path,
    root: Path,
    expected_py_files: list[str] | None = None,
) -> list[dict[str, Any]] | None:
    """Reuse ``out_dir/static_findings.json`` when present, schema-matched, confined to ``root``, and fresh."""
    sf_path = out_dir / "static_findings.json"
    if sf_path.is_symlink() or not sf_path.is_file():
        return None
    try:
        payload = json.loads(sf_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    if (
        not isinstance(payload, dict)
        or payload.get("version") != FINDINGS_SCHEMA_VERSION
        or not isinstance(payload.get("findings"), list)
    ):
        return None
    stamps = payload.get("file_stamps") or {}
    if not isinstance(stamps, dict):
        return None
    check_files = (
        [r for r in expected_py_files if r.lower().endswith((".py", ".pyw"))]
        if expected_py_files is not None
        else list(stamps.keys())
    )
    if expected_py_files is not None and set(check_files) != set(stamps.keys()):
        return None
    resolved_root = root.resolve()
    for rel in check_files:
        if not is_fresh_finding_stamp(resolved_root, rel, stamps.get(rel)):
            return None
    return payload["findings"]


def _write_report(
    reviews: list[dict[str, Any]],
    report_arg: str | None,
    gdict: dict[str, Any],
    all_modules: list[dict[str, Any]],
    cfg: Config,
    *,
    title: str,
    want_plan: bool,
    lines: list[str],
    findings: list[dict[str, Any]] | None = None,
    refactor_candidates: list[dict[str, Any]] | None = None,
    dead_code: dict[str, Any] | None = None,
    project_root: Path | None = None,
    target_files: set[str] | None = None,
) -> None:
    if not report_arg:
        return
    eff_dead = dead_code
    if eff_dead is None and Path(report_arg).suffix.lower() in (".html", ".htm") and gdict:
        eff_dead = query_dead_code_candidates(
            gdict, project_root=project_root, target_files=target_files, limit=None
        )
    plan_obj = (
        build_remediation_plan(reviews, gdict, all_modules, cfg, lang=cfg.lang, findings=findings)
        if want_plan else None
    )
    rep = write_review_report(
        reviews,
        report_arg,
        title=title,
        lang=cfg.lang,
        remediation_plan=plan_obj,
        findings=findings,
        refactor_candidates=refactor_candidates,
        dead_code=eff_dead,
    )
    lines.append(f"Audit report        -> {rep.resolve()}")


def _render_html_studio(
    root: Path,
    cfg: Config,
    graph: CodeGraph,
    gdict: dict[str, Any],
    all_modules: list[dict[str, Any]],
    render_modules: list[dict[str, Any]],
    render_out_dir: Path,
    render_title: str,
    flow_files: list[str],
    reviews: list[dict[str, Any]],
    arch_violations: list[dict[str, Any]],
    *,
    scope_arg: str | None,
    max_hotspots: int,
    mindmap: bool = False,
    lines: list[str],
) -> tuple[int, int, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    flow_data, static_findings = analyze_project(
        root, flow_files, max_functions=max_hotspots, lang=cfg.lang, reviews=reviews, graph_data=gdict
    )
    coverage = compute_audit_coverage(static_findings, reviews)
    flow_data["coverage"] = coverage

    want_mindmap = bool(mindmap or (cfg.outline_markdown and not scope_arg))
    if want_mindmap:
        if cfg.outline_markdown and not scope_arg:
            mindmap_source: Any = root / cfg.outline_markdown
            lines.append(f"Using hand-written outline: {mindmap_source}")
        else:
            outline_path = render_out_dir / "mindmap.md"
            outline_path.write_text(build_outline(graph, render_modules, cfg, reviews=reviews), encoding="utf-8")
            mindmap_source = build_mindmap_tree(graph, render_modules, cfg, reviews=reviews)
        mm_out = build_mindmap(mindmap_source, render_out_dir / "mindmap.html", title=render_title, lang=cfg.lang, reviews=reviews)
        lines.append(f"Mind map            -> {mm_out}")

    if cfg.architecture_spec and not scope_arg:
        spec = json.loads((root / cfg.architecture_spec).read_text(encoding="utf-8"))
        lines.append(f"Using hand-written architecture spec: {root / cfg.architecture_spec}")
    else:
        spec = build_arch_spec(
            graph, render_modules, cfg, all_modules=all_modules, reviews=reviews, findings=static_findings
        )
    has_flow = bool(flow_data.get("functions"))
    if not has_flow:
        spec["coverage"] = coverage
    archmap = build_archmap(spec, render_out_dir / "architecture.html", title=f"{render_title} — Architecture", reviews=reviews)
    lines.append(f"Architecture map    -> {archmap}")

    cycles = detect_cycles(graph, render_modules, active_files=set(flow_files), include_tests=cfg.include_tests)
    file_cycles = len(cycles["file_cycles"])
    module_cycles = len(cycles["module_cycles"])
    has_cycles = bool(file_cycles or module_cycles)
    if has_cycles:
        lines.append(f"Import cycles       -> {file_cycles} file cycle(s), {module_cycles} module cycle(s)")
    _emit_arch_violations(arch_violations, lines)
    if flow_data["total_functions"] or has_cycles or arch_violations:
        findings_path = write_static_findings(
            static_findings, render_out_dir / "static_findings.md", title=render_title, lang=cfg.lang, reviews=reviews,
            total_functions=flow_data["total_functions"], flagged_functions=flow_data["flagged_functions"],
            shown=len(flow_data["functions"]), cycles=cycles, arch_violations=arch_violations)
        if flow_data["total_functions"] or arch_violations:
            write_static_findings_json(
                static_findings,
                render_out_dir / "static_findings.json",
                root_name=root.name,
                lang=cfg.lang,
                file_stamps={
                    rel: [graph.files[rel]["mtime_ns"], graph.files[rel]["size"]]
                    for rel in flow_files
                    if rel.lower().endswith((".py", ".pyw")) and rel in graph.files
                },
                module_by_file=module_of_file(render_modules),
                role_by_file={rel: info.get("role", "code") for rel, info in graph.files.items() if rel in flow_files},
                total_functions=flow_data["total_functions"],
                flagged_functions=flow_data["flagged_functions"],
                shown=len(flow_data["functions"]),
                include_tests=cfg.include_tests,
                cycles=cycles,
                arch_violations=arch_violations,
            )
        flow_data["findings_file"] = findings_path.name
        lines.append(
            f"Static findings     -> {findings_path} ({len(static_findings)} unverified flag(s) in "
            f"{flow_data['flagged_functions']} function(s))"
        )
    studio_plan = (
        build_remediation_plan(reviews, gdict, all_modules, cfg, lang=cfg.lang, findings=static_findings)
        if reviews else None
    )
    dead_code_data = query_dead_code_candidates(
        gdict,
        project_root=root,
        target_files=set(flow_files) if scope_arg else None,
        limit=None,
    )
    report_payload = build_report_payload(
        static_findings,
        reviews,
        title=render_title,
        lang=cfg.lang,
        remediation_plan=studio_plan,
        coverage=coverage,
        refactor_candidates=list(flow_data.get("refactor_candidates") or []),
        refactor_summary=flow_data.get("refactor_summary"),
        cycles=cycles,
        arch_violations=arch_violations,
        dead_code=dead_code_data,
        include_flow_metrics=not has_flow,
    )
    unified = build_unified(
        None, spec, render_out_dir / "index.html",
        title=render_title, lang=cfg.lang, flow_data=flow_data, reviews=reviews,
        report_data=report_payload,
    )
    lines.append(f"Unified studio      -> {unified}")
    return (
        file_cycles,
        module_cycles,
        static_findings,
        list(flow_data.get("refactor_candidates") or []),
        dead_code_data,
    )


def build_project(
    root: Path,
    cfg: Config,
    root_out_dir: Path,
    *,
    scope_arg: str | None = None,
    use_cache: bool = False,
    docs: bool = False,
    refresh_readmes: bool = False,
    reviews_arg: str | None = None,
    strict_reviews: bool = False,
    no_html: bool = False,
    mindmap: bool = False,
    hotspots: int | None = None,
    report_arg: str | None = None,
    plan: bool = False,
) -> BuildResult:
    """Scan ``root``, build modules/HTML/docs/graph, and return a structured ``BuildResult``."""
    root_out_dir.mkdir(parents=True, exist_ok=True)
    effective_cache = bool(use_cache or scope_arg)
    cache_path = (root_out_dir / "code_graph.json") if effective_cache else None
    graph = CodeGraph(cfg).scan(cache_path=cache_path)
    if not graph.files:
        return BuildResult(
            output_dir=root_out_dir,
            failed=True,
            error=f"error: no source files found in {root} (extensions: {', '.join(sorted(cfg.extensions))})",
        )

    warnings = [f"warning: {w}" for w in unmatched_patterns(graph, cfg)]
    all_modules = build_modules(graph, cfg)
    if not cfg.modules:
        warnings.extend(f"warning: {w}" for w in flat_mega_warnings(all_modules, cfg.max_auto_module_files))

    cache_note = f" (cached: {graph.cache_hits})" if graph.cache_hits > 0 else ""
    if graph.hash_hits:
        cache_note = f" (cached: {graph.cache_hits}, {graph.hash_hits} via content hash)"
    unparsed_files = list(graph.stats.get("unparsed_files") or [])
    unparsed_n = len(unparsed_files)
    unparsed_note = f", {unparsed_n} unparsed" if unparsed_n else ""
    symbols_count = sum(len(f["symbols"]) for f in graph.files.values())
    lines = [
        f"Scanned {len(graph.files)} files, {symbols_count} symbols, "
        f"{len(all_modules)} modules, {len(graph.edges)} file dependencies{cache_note}{unparsed_note}"
    ]
    if unparsed_files:
        more_unparsed = f" (+{unparsed_n - 5} more)" if unparsed_n > 5 else ""
        lines.append(f"Unparsed files: {', '.join(unparsed_files[:5])}{more_unparsed}")
    if graph.skipped_noise_dirs:
        shown_dirs = sorted(graph.skipped_noise_dirs)
        more = f" (+{len(shown_dirs) - 5} more)" if len(shown_dirs) > 5 else ""
        lines.append(
            f"Skipped sample/fixture dirs: {', '.join(shown_dirs[:5])}{more} "
            f"(add to \"unexclude_dirs\" in {CONFIG_NAMES[0]} to include)"
        )
    sub_repos = [
        p.name for p in sorted(root.iterdir())
        if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")
        and p.name not in cfg.exclude_dirs and (p / ".git").exists()
    ]
    if len(sub_repos) >= 2 and not scope_arg:
        lines.append(
            f"Detected {len(sub_repos)} sub-repositories under {root.name}; "
            "tip: scan a single repo or use --scope <repo>/*"
        )

    if scope_arg:
        scope_dir_name, render_modules, scoped_files, scope_label = resolve_scope(scope_arg, graph, all_modules, cfg)
        render_out_dir = root_out_dir / "scopes" / scope_dir_name
        render_out_dir.mkdir(parents=True, exist_ok=True)
        render_title = f"{cfg.display_name} — {scope_label}"
        flow_files = [rel for rel in sorted(scoped_files) if rel in graph.files]
        lines.append(f"Scoped output       -> {render_out_dir} ({len(flow_files)} file(s) in '{scope_label}')")
    else:
        render_modules = all_modules
        render_out_dir = root_out_dir
        render_title = cfg.display_name
        flow_files = [rel for rel, info in graph.files.items() if cfg.include_tests or info.get("role") != "test"]

    reviews = load_reviews(reviews_arg)
    if reviews:
        vres = validate_reviews(reviews, graph.files, root, strict=strict_reviews, require_before=strict_reviews)
        rv_msgs = format_review_validation(vres, strict=strict_reviews)
        warnings.extend(rv_msgs)
        if strict_reviews and not vres["ok"]:
            return BuildResult(
                files_scanned=len(graph.files),
                symbols_count=symbols_count,
                modules_count=len(all_modules),
                edges_count=len(graph.edges),
                output_dir=root_out_dir,
                warnings=warnings,
                unparsed_files=unparsed_files,
                lines=lines,
                failed=True,
                error="\n".join(rv_msgs) or "strict review validation failed",
            )

    arch_violations = check_arch_rules(
        graph, all_modules, cfg, active_files=set(flow_files) if scope_arg else None
    )
    gdict = _graph_dict(graph)
    file_cycles, module_cycles = 0, 0
    static_findings_for_report: list[dict[str, Any]] | None = None
    refactor_cands_for_report: list[dict[str, Any]] | None = None
    dead_code_for_report: dict[str, Any] | None = None
    if no_html:
        _emit_arch_violations(arch_violations, lines)
        if report_arg:
            cached_sf = _load_fresh_cached_findings(render_out_dir, root, flow_files)
            if cached_sf is not None:
                static_findings_for_report = cached_sf
            else:
                hl_flow, static_findings_for_report = analyze_project(
                    root, flow_files, max_functions=0, lang=cfg.lang, reviews=reviews, graph_data=gdict
                )
                refactor_cands_for_report = list(hl_flow.get("refactor_candidates") or [])
    else:
        (
            file_cycles,
            module_cycles,
            static_findings_for_report,
            refactor_cands_for_report,
            dead_code_for_report,
        ) = _render_html_studio(
            root, cfg, graph, gdict, all_modules, render_modules, render_out_dir,
            render_title, flow_files, reviews, arch_violations,
            scope_arg=scope_arg, max_hotspots=hotspots or cfg.max_hotspots, mindmap=mindmap, lines=lines,
        )

    graph_path = _write_docs_and_graph(
        graph, render_modules, all_modules, cfg, root_out_dir, render_out_dir,
        docs=docs, refresh_readmes=refresh_readmes, use_cache=effective_cache, lines=lines,
    )
    _write_report(
        reviews,
        report_arg,
        gdict,
        all_modules,
        cfg,
        title=render_title,
        want_plan=plan,
        lines=lines,
        findings=static_findings_for_report,
        refactor_candidates=refactor_cands_for_report,
        dead_code=dead_code_for_report,
        project_root=root,
        target_files=set(flow_files) if scope_arg else None,
    )

    return BuildResult(
        files_scanned=len(graph.files),
        symbols_count=symbols_count,
        modules_count=len(all_modules),
        edges_count=len(graph.edges),
        code_graph_path=graph_path,
        output_dir=root_out_dir,
        warnings=warnings,
        unparsed_files=unparsed_files,
        arch_violations=arch_violations,
        file_cycles=file_cycles,
        module_cycles=module_cycles,
        lines=lines,
    )


def cmd_build(args: argparse.Namespace) -> int:
    root, cfg = _project(args)
    res = build_project(
        root,
        cfg,
        Path(args.output).resolve(),
        scope_arg=getattr(args, "scope", None),
        use_cache=bool(args.cache),
        docs=bool(args.docs),
        refresh_readmes=bool(args.refresh_readmes),
        reviews_arg=getattr(args, "reviews", None),
        strict_reviews=bool(getattr(args, "strict_reviews", False)),
        no_html=bool(getattr(args, "no_html", False)),
        mindmap=bool(getattr(args, "mindmap", False)),
        hotspots=getattr(args, "hotspots", None),
        report_arg=getattr(args, "report", None),
        plan=bool(getattr(args, "plan", False)),
    )
    for w in res.warnings:
        print(w, file=sys.stderr)
    for line in res.lines:
        print(line)
    if res.failed:
        if res.error and res.error not in res.warnings:
            print(res.error, file=sys.stderr)
        return 1
    if getattr(args, "fail_on_arch_violations", False) and res.arch_violations:
        return 1
    return 0


def _init_entry(mod: dict, modules: list) -> dict:
    """Config entry for an auto-detected module; exact files when other modules live below it."""
    prefix = mod.get("dir", "")
    has_children = bool(prefix) and any(o is not mod and o.get("dir", "").startswith(prefix + "/") for o in modules)
    include = [f"{prefix}/*"] if prefix and not has_children else list(mod["files"])
    return {"title": mod["title"], "desc": mod.get("desc", ""), "include": include}


def cmd_init(args: argparse.Namespace) -> int:
    root, cfg = _project(args)
    target = root / CONFIG_NAMES[0]
    if target.exists() and not args.force:
        print(f"error: {target} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    graph = CodeGraph(cfg).scan()
    modules = build_modules(graph, cfg)
    config = {
        "name": cfg.display_name,
        "lang": cfg.lang,
        "description": "",
        "exclude_dirs": [],
        "modules": [_init_entry(m, modules) for m in modules if m["id"] != "misc"],
    }
    target.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {target} with {len(config['modules'])} auto-detected modules - edit titles/descriptions/globs, then run `mindmap build`.")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    _root, cfg = _project(args)
    graph = CodeGraph(cfg).scan()
    graph.save(Path(args.output))
    print(f"Scanned {len(graph.files)} files -> {Path(args.output).resolve()}")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    reviews = load_reviews(getattr(args, "reviews", None))
    out = build_mindmap(args.input, args.output, title=args.title, lang=args.lang, reviews=reviews)
    print(f"Mind map -> {out.resolve()}")
    return 0


def cmd_archmap(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    reviews = load_reviews(getattr(args, "reviews", None))
    out = build_archmap(spec, args.output, title=args.title, reviews=reviews)
    print(f"Architecture map -> {out.resolve()}")
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    flow_data = analyze_python_file(args.flow, lang=args.lang) if args.flow else None
    reviews = load_reviews(getattr(args, "reviews", None))
    out = build_unified(args.input, spec, args.output, title=args.title, lang=args.lang,
                        flow_data=flow_data, reviews=reviews)
    print(f"Unified studio -> {out.resolve()}")
    if getattr(args, "report", None):
        rep = write_review_report(reviews, args.report, title=args.title or spec.get("system_name"), lang=args.lang)
        print(f"Audit report -> {rep.resolve()}")
    return 0


def cmd_flow(args: argparse.Namespace) -> int:
    data = analyze_python_file(args.file, func_name=args.function, lang=args.lang)
    if args.json:
        payload = {
            "file": data["file"],
            "lang": data["lang"],
            "functions": data["functions"],
        }
        if getattr(args, "include_source", False):
            payload["source_lines"] = data["source_lines"]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    reviews = load_reviews(getattr(args, "reviews", None))
    src = Path(args.file)
    src_resolved = src.resolve()
    src_posix = src_resolved.as_posix()
    src_norm = src.as_posix().lstrip("./")
    strict_rev = getattr(args, "strict_reviews", False)

    def _matches_src(r: dict[str, Any]) -> bool:
        rf = (r.get("file") or "").replace("\\", "/").lstrip("./")
        if not rf:
            return True
        rf_low = rf.lower()
        if "/" in rf_low:
            return (
                src_posix.lower().endswith("/" + rf_low)
                or rf_low == src_norm.lower()
                or rf_low.endswith("/" + src_norm.lower())
            )
        return rf_low == src.name.lower()

    matched_reviews = [r for r in reviews if _matches_src(r)]
    if reviews:
        flow_syms = [
            {
                "id": f"{src_posix}::{fn['name']}",
                "name": fn["name"].split(".")[-1],
                "parent": fn["name"].rsplit(".", 1)[0] if "." in fn["name"] else "",
                "kind": "method" if "." in fn["name"] else "function",
                "line": fn["line"],
                "end_line": fn.get("end_line", fn["line"]),
            }
            for fn in data.get("functions", [])
        ]
        flow_graph_files = {
            src_posix: {
                "lang": "python",
                "lines": len(data.get("source_lines") or []),
                "symbols": flow_syms,
                "routes": [],
            }
        }
        all_codes = {str(r.get("code") or "").strip() for r in reviews if str(r.get("code") or "").strip()}
        local_codes = {str(r.get("code") or "").strip() for r in matched_reviews if str(r.get("code") or "").strip()}
        rel_reviews = [
            {
                **r,
                "file": src.name if (r.get("file") or "") else "",
                "depends_on": [
                    d for d in (r.get("depends_on") or []) if d in local_codes or d not in all_codes
                ],
            }
            for r in matched_reviews
        ]
        flow_graph_files[src.name] = flow_graph_files[src_posix]
        if not _run_review_validation(rel_reviews, flow_graph_files, src_resolved.parent, strict=strict_rev):
            return 1
    html, _ = render_flow_html(data, title=args.title, reviews=matched_reviews)
    out = Path(args.output) if args.output else src.with_name(f"{src.stem}_flow.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    flags = sum(len(f["findings"]) for f in data["functions"])
    print(f"Flow map ({len(data['functions'])} function(s), {flags} flag(s)) -> {out.resolve()}")
    if getattr(args, "report", None):
        flow_findings = [
            {
                **f,
                "file": src.name,
                "function": fn["name"],
                "fn_line": fn["line"],
                "fn_end": fn.get("end_line", fn["line"]),
                "fn_loc": fn.get("loc", max(1, int(fn.get("end_line", fn["line"])) - int(fn["line"]) + 1)),
                "complexity": fn.get("complexity", 1),
                "max_depth": fn.get("max_depth", 0),
                "cc_x_depth": fn.get("cc_x_depth", 1),
                "refactor_tier": fn.get("refactor_tier", ""),
            }
            for fn in data.get("functions", [])
            for f in fn.get("findings", [])
        ]
        rep_reviews = [{**r, "file": r.get("file") or src.name} for r in matched_reviews]
        rep = write_review_report(
            rep_reviews, args.report, title=args.title or src.name, lang=args.lang, findings=flow_findings
        )
        print(f"Audit report -> {rep.resolve()}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    reviews = load_reviews(args.reviews)
    strict_rev = getattr(args, "strict_reviews", False)
    want_plan = getattr(args, "plan", False)
    is_html_report = Path(args.output).suffix.lower() in (".html", ".htm")
    has_validation_ctx = bool(getattr(args, "project", None) or getattr(args, "graph", None) or strict_rev)
    data: dict[str, Any] | None = None
    proj_dir: Path | None = None
    auto_graph_path: Path | None = None
    cfg = None
    modules: list[dict[str, Any]] | None = None

    if not has_validation_ctx and is_html_report:
        rev_p = Path(args.reviews).resolve()
        base_d = rev_p if rev_p.is_dir() else rev_p.parent
        for cand_g in (base_d / "code_graph.json", base_d.parent / "code_graph.json"):
            if cand_g.is_file() and not cand_g.is_symlink():
                auto_graph_path = cand_g
                break

    if has_validation_ctx or want_plan or auto_graph_path is not None:
        cfg_path = Path(args.config).resolve() if getattr(args, "config", None) else None
        if getattr(args, "project", None):
            proj_dir = Path(args.project).resolve()
        elif not getattr(args, "graph", None) and has_validation_ctx:
            proj_dir = Path(".").resolve()
        eff_graph_arg = Path(args.graph).resolve() if getattr(args, "graph", None) else auto_graph_path
        if eff_graph_arg is not None or proj_dir is not None:
            data = load_graph_data(
                eff_graph_arg,
                proj_dir,
                cfg_path,
            )
        if has_validation_ctx and not _run_review_validation(
            reviews, (data or {}).get("files"), proj_dir, strict=strict_rev
        ):
            return 1
        if want_plan and data and proj_dir is not None and proj_dir.is_dir():
            cfg = load_config(proj_dir, cfg_path)
            gview = CodeGraph(cfg)
            gview.files = data.get("files") or {}
            gview.edges = {(a, b): int(w) for a, b, w in data.get("edges") or []}
            modules = build_modules(gview, cfg)

    report_findings: list[dict[str, Any]] | None = None
    cand_dirs: list[Path] = []
    g_dir: Path | None = None
    eff_graph_for_dir = Path(args.graph).resolve() if getattr(args, "graph", None) else auto_graph_path
    if eff_graph_for_dir is not None:
        g_dir = eff_graph_for_dir if eff_graph_for_dir.is_dir() else eff_graph_for_dir.parent
        cand_dirs.append(g_dir)
    eff_root = proj_dir
    if eff_root is None and g_dir is not None and g_dir.parent.is_dir():
        sample_files = list(((data or {}).get("files") or {}).keys())[:3]
        if sample_files and all((g_dir.parent / sf).is_file() for sf in sample_files):
            eff_root = g_dir.parent
    if eff_root is not None and eff_root.is_dir():
        default_out = eff_root / "mindmap-out"
        if default_out not in cand_dirs:
            cand_dirs.append(default_out)
        for cdir in cand_dirs:
            report_findings = _load_fresh_cached_findings(cdir, eff_root)
            if report_findings is not None:
                break
    plan_obj = (
        build_remediation_plan(reviews, data, modules, cfg, lang=args.lang, findings=report_findings)
        if want_plan else None
    )
    dead_obj = (
        # No resolvable project root -> no AST evidence -> inflated counts; show verified reviews only.
        query_dead_code_candidates(data, project_root=eff_root, limit=None)
        if data and is_html_report and eff_root is not None
        else None
    )
    out = write_review_report(
        reviews, args.output, title=args.title, lang=args.lang,
        remediation_plan=plan_obj, findings=report_findings, dead_code=dead_obj,
    )
    print(f"Audit report -> {out.resolve()}")
    return 0


def cmd_diff_arch(args: argparse.Namespace) -> int:
    diff = diff_arch_snapshots(args.before, args.after)
    if args.json:
        print(json.dumps(diff, indent=2, ensure_ascii=False))
    else:
        print(format_diff_arch(diff, lang=args.lang))
    if args.fail_on_regression and diff["has_regression"]:
        return 1
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    if args.kind not in ("overview", "dead_code") and not (args.target and str(args.target).strip()):
        raise ValueError(f"'target' is required for query kind '{args.kind}'")
    if args.depth is not None and (args.depth < 1 or args.depth > 5):
        raise ValueError(f"'--depth' must be between 1 and 5, got {args.depth}")
    if args.kind != "dead_code" and (args.offset or args.reviews or args.unreviewed_only):
        raise ValueError("'--offset', '--reviews' and '--unreviewed-only' only apply to query kind 'dead_code'")
    proj_arg = args.project if args.project is not None else ("." if args.graph is None else None)
    proj_path = Path(proj_arg).resolve() if proj_arg else None
    data = load_graph_data(
        Path(args.graph).resolve() if args.graph else None,
        proj_path,
        Path(args.config).resolve() if args.config else None,
    )
    revs = load_reviews(args.reviews) if getattr(args, "reviews", None) else None
    res = run_query(
        data,
        args.kind,
        args.target,
        limit=args.limit,
        depth=args.depth,
        project_root=proj_path,
        offset=int(getattr(args, "offset", 0) or 0),
        reviews=revs,
        unreviewed_only=bool(getattr(args, "unreviewed_only", False)),
    )
    print(format_query_result(res, lang=args.lang))
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    proj_dir = Path(args.project).resolve()
    data = load_graph_data(
        Path(args.graph).resolve() if args.graph else None,
        proj_dir,
        Path(args.config).resolve() if args.config else None,
    )
    if getattr(args, "dead_code_candidates", False):
        res = query_dead_code_candidates(data, project_root=proj_dir, limit=args.limit)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(format_dead_code_candidates(res, lang=args.lang))
        return 0
    res = query_diff(data, proj_dir, base=args.base, limit=args.limit, declared=getattr(args, "declared", None))
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(format_diff_result(res, lang=args.lang))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    proj_dir, cfg = _project(args)
    out_raw = Path(args.output)
    out_dir = out_raw if out_raw.is_absolute() else (proj_dir / out_raw)
    data = load_graph_data(project_root=proj_dir, output_dir=out_dir, config_path=cfg.config_path)
    gview = CodeGraph(cfg)
    gview.files = data.get("files") or {}
    gview.edges = {(a, b): int(w) for a, b, w in data.get("edges") or []}
    modules = build_modules(gview, cfg)

    findings_data = load_audit_findings(out_dir, getattr(args, "scope", None), gview, modules, cfg)
    reviews_items = load_reviews(args.reviews) if getattr(args, "reviews", None) else None
    res = run_audit(
        data,
        modules,
        scope=getattr(args, "scope", None),
        preset=args.preset,
        include_mst=not args.no_mst,
        findings_data=findings_data,
        reviews_items=reviews_items,
        include_tests=cfg.include_tests,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(format_audit_result(res, lang=cfg.lang))
    return 0


def cmd_install_skill(args: argparse.Namespace) -> int:
    if args.dest:
        base = Path(args.dest).expanduser()
        target_dir = base if base.name == "mindmap-design" else base / "mindmap-design"
    else:
        local_rel, global_rel = _AGENT_SKILL_DIRS[args.agent]
        base = (Path.home() / global_rel) if args.global_install else Path(local_rel)
        target_dir = base / "mindmap-design"
    target_dir = target_dir.resolve()
    if target_dir.exists() and not target_dir.is_dir():
        raise ValueError(f"destination is not a directory: {target_dir}")
    skill_root = resources.files("mindmap_design").joinpath("assets", "skill")
    for rel in SKILL_FILES:
        content = skill_root.joinpath(*rel.split("/")).read_text(encoding="utf-8")
        dest_file = target_dir / rel
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_text(content, encoding="utf-8")
    print(f"Installed mindmap-design skill ({len(SKILL_FILES)} files) -> {target_dir}")
    return 0


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a positive integer, got '{value}'") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"expected a positive integer, got '{value}'")
    return number


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a non-negative integer, got '{value}'") from None
    if number < 0:
        raise argparse.ArgumentTypeError(f"expected a non-negative integer, got '{value}'")
    return number


def make_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mindmap", description="Interactive mind maps of any code base or Markdown outline.")
    p.add_argument("--version", action="version", version=f"mindmap-design {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def project_opts(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("project", nargs="?", default=".", help="project directory (default: current directory)")
        sp.add_argument("-c", "--config", help="path to a mindmap.config.json (default: auto-detect in the project)")
        sp.add_argument("-n", "--name", help="project name shown in the maps")
        sp.add_argument("--lang", help="UI language of the generated maps: en or tr")

    b = sub.add_parser("build", help="scan a project and build the mind map + architecture map")
    project_opts(b)
    b.add_argument("-o", "--output", default="mindmap-out", help="output directory (default: ./mindmap-out)")
    b.add_argument("--docs", action="store_true", help="also write Markdown docs per module")
    b.add_argument("--refresh-readmes", action="store_true", help="overwrite existing module README.md files when using --docs")
    b.add_argument("--cache", action="store_true",
                   help="incremental mode: re-use unchanged files from the previous build (writes scan_cache.json); "
                        "code_graph.json is always written")
    b.add_argument("--no-html", action="store_true",
                   help="fast refresh: write only code_graph.json (+ docs with --docs), skip HTML and flow analysis")
    b.add_argument("--mindmap", action="store_true",
                   help="opt-in: also write standalone mindmap.md and mindmap.html on code builds")
    b.add_argument("--reviews", help="optional JSON file or directory of JSON files of AI review verdicts to embed in HTML")
    b.add_argument("--strict-reviews", action="store_true",
                   help="fail (exit 1) if reviews fail file/line/target/before grounding checks")
    b.add_argument("--report", help="also write a standalone audit report (.md or .html) from --reviews")
    b.add_argument("--plan", action="store_true",
                   help="include deterministic topological remediation plan (Mermaid + impact matrix + waves) in --report")
    b.add_argument("--scope", help="slice HTML, docs, and static findings to a module slug or file glob while keeping the full root code_graph.json")
    b.add_argument("--hotspots", type=_positive_int, metavar="N",
                   help="functions shown in the Flow Map (default: max_hotspots from config, else 20); "
                        "static_findings.md always lists every flag")
    b.add_argument("--include-tests", action="store_true",
                   help="include test files in maps and static findings (hidden by default)")
    b.add_argument("--fail-on-arch-violations", action="store_true",
                   help="exit 1 when forbid_deps / allowed_deps architectural rules are violated")
    b.set_defaults(func=cmd_build)

    i = sub.add_parser("init", help="write a starter mindmap.config.json with auto-detected modules")
    project_opts(i)
    i.add_argument("--force", action="store_true")
    i.add_argument("--include-tests", action="store_true")
    i.set_defaults(func=cmd_init)

    s = sub.add_parser("scan", help="scan only and write the code graph JSON")
    project_opts(s)
    s.add_argument("-o", "--output", default="code_graph.json")
    s.set_defaults(func=cmd_scan)

    r = sub.add_parser("render", help="Markdown outline -> interactive mind map HTML")
    r.add_argument("input")
    r.add_argument("-o", "--output")
    r.add_argument("-t", "--title")
    r.add_argument("--lang", default="en")
    r.add_argument("--reviews", help="optional JSON file of AI review verdicts")
    r.set_defaults(func=cmd_render)

    a = sub.add_parser("archmap", help="architecture spec JSON -> interactive architecture map HTML")
    a.add_argument("spec")
    a.add_argument("-o", "--output", required=True)
    a.add_argument("-t", "--title")
    a.add_argument("--reviews", help="optional JSON file of AI review verdicts")
    a.set_defaults(func=cmd_archmap)

    m = sub.add_parser("merge", help="combine Markdown outline + architecture spec (+ optional flow) into one unified HTML")
    m.add_argument("input", help="Markdown outline file")
    m.add_argument("spec", help="architecture spec JSON file")
    m.add_argument("--flow", help="optional Python source file to include as the 3rd Flow Map tab")
    m.add_argument("-o", "--output", required=True)
    m.add_argument("-t", "--title")
    m.add_argument("--lang", default="en")
    m.add_argument("--reviews", help="optional JSON file of AI review verdicts")
    m.add_argument("--report", help="also write a Markdown audit report from --reviews")
    m.set_defaults(func=cmd_merge)

    f = sub.add_parser("flow", help="Python file -> Visustin-style control-flow flowchart + static bug flags")
    f.add_argument("file", help="Python source file")
    f.add_argument("function", nargs="?", help="optional function or Class.method name")
    f.add_argument("-o", "--output", help="output HTML file (default: <file>_flow.html)")
    f.add_argument("--json", action="store_true", help="print CFG + findings as JSON instead of HTML")
    f.add_argument("--include-source", action="store_true",
                   help="include source_lines in --json output (omitted by default to keep JSON compact)")
    f.add_argument("-t", "--title")
    f.add_argument("--lang", default="en")
    f.add_argument("--reviews", help="optional JSON file of AI review verdicts")
    f.add_argument("--strict-reviews", action="store_true",
                   help="fail (exit 1) if reviews fail file/line/target/before grounding checks")
    f.add_argument("--report", help="also write a Markdown audit report from --reviews")
    f.set_defaults(func=cmd_flow)

    rp = sub.add_parser("report", help="reviews.json -> structured Markdown or standalone HTML audit report")
    rp.add_argument("reviews", help="JSON file or directory of AI review verdicts")
    rp.add_argument("-o", "--output", required=True, help="output report path (.md or .html)")
    rp.add_argument("-t", "--title", help="report title")
    rp.add_argument("--lang", default="en")
    rp.add_argument("-p", "--project", default=None, help="project directory for file/line/target validation")
    rp.add_argument("-g", "--graph", default=None, help="path to code_graph.json for symbol validation")
    rp.add_argument("-c", "--config", default=None, help="path to mindmap.config.json")
    rp.add_argument("--strict-reviews", action="store_true",
                    help="fail (exit 1) if reviews fail file/line/target/before grounding checks")
    rp.add_argument("--plan", action="store_true",
                    help="include deterministic topological remediation plan (Mermaid + impact matrix + waves)")
    rp.set_defaults(func=cmd_report)

    da = sub.add_parser("diff-arch", help="compare architectural health metrics and SCC cycles between two snapshots")
    da.add_argument("before", help="baseline output dir or code_graph.json")
    da.add_argument("after", help="target output dir or code_graph.json")
    da.add_argument("--json", action="store_true", help="print diff as JSON")
    da.add_argument("--lang", default="en", choices=["en", "tr"], help="output language (en or tr)")
    da.add_argument("--fail-on-regression", action="store_true", help="exit 1 if cycles or bug-risk/high-CC counts increased")
    da.set_defaults(func=cmd_diff_arch)

    q = sub.add_parser("query", help="query callers, callees, deps, file, search, overview, trace, tests_for, subclasses, or dead_code")
    q.add_argument("kind", choices=list(QUERY_KINDS))
    q.add_argument("target", nargs="?", default=None, help="symbol, file/scope, or search query (optional for overview and dead_code)")
    q.add_argument("-g", "--graph", help="path to code_graph.json (default: <project>/mindmap-out/code_graph.json or live scan)")
    q.add_argument("-p", "--project", default=None, help="project directory for live scan or staleness check (default: .)")
    q.add_argument("-c", "--config", help="path to mindmap.config.json")
    q.add_argument("--limit", type=_positive_int, default=40, help="max entries to show (default: 40)")
    q.add_argument("--offset", type=_non_negative_int, default=0, help="page offset for dead_code (default: 0)")
    q.add_argument("--reviews", default=None, help="optional reviews.json or dir for dead_code review status filtering")
    q.add_argument("--unreviewed-only", action="store_true", help="omit already-reviewed dead_code candidates")
    q.add_argument("--depth", type=_positive_int, default=None, help="traversal depth (1-5) for trace (default: 3) and callees (default: 1)")
    q.add_argument("--lang", default="en", choices=["en", "tr"], help="output language (en or tr)")
    q.set_defaults(func=cmd_query)

    df = sub.add_parser("diff", help="map git diff hunks to impacted symbols, callers, modules, and tests")
    df.add_argument("project", nargs="?", default=".", help="project directory (default: .)")
    df.add_argument("--base", default="HEAD", help="git base ref or range to diff against (default: HEAD)")
    df.add_argument("-g", "--graph", help="path to code_graph.json (default: <project>/mindmap-out/code_graph.json or live scan)")
    df.add_argument("-c", "--config", help="path to mindmap.config.json")
    df.add_argument("--limit", type=_positive_int, default=40, help="max symbols/tests to show (default: 40)")
    df.add_argument("--lang", default="en", choices=["en", "tr"], help="output language (en or tr)")
    df.add_argument("--declared", default=None, help="comma-separated declared symbols/files for drift check")
    df.add_argument("--json", action="store_true", help="print diff impact as JSON")
    df.add_argument("--dead-code-candidates", action="store_true",
                    help="experimental: list unreferenced symbol candidates with dynamic-call caveats")
    df.set_defaults(func=cmd_diff)

    au = sub.add_parser("audit", help="run structural graph diagnostics (SPOF, bottlenecks, MST, balance, blind spots)")
    project_opts(au)
    au.add_argument("-o", "--output", default="mindmap-out", help="build output dir (default: ./mindmap-out)")
    au.add_argument("--scope", help="optional module slug or file glob")
    au.add_argument("--preset", default="quick_triage", choices=["quick_triage", "strict_audit"])
    au.add_argument("--no-mst", action="store_true", help="omit MST backbone calculation")
    au.add_argument("--reviews", help="optional reviews.json or dir to surface AI hypothesis ghost nodes")
    au.add_argument("--json", action="store_true", help="print audit report as JSON")
    au.set_defaults(func=cmd_audit)

    isk = sub.add_parser("install-skill", help="install the mindmap-design AI agent skill into a project or global skills folder")
    isk.add_argument("dest", nargs="?", help="optional target skills directory (default: agent-specific skills folder)")
    isk.add_argument("--agent", choices=sorted(_AGENT_SKILL_DIRS), default="agents",
                     help="target agent convention when dest is omitted (default: agents)")
    isk.add_argument("-g", "--global", dest="global_install", action="store_true",
                     help="install into the user's home global skills directory instead of the current project")
    isk.set_defaults(func=cmd_install_skill)
    return p


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    argv = list(sys.argv[1:] if argv is None else argv)
    # Shorthand: `mindmap path/to/project` == `mindmap build path/to/project`
    if argv and argv[0] not in COMMANDS and not argv[0].startswith("-"):
        argv.insert(0, "build")
    args: argparse.Namespace | None = None
    try:
        args = make_parser().parse_args(argv)
        return args.func(args)
    except (ConfigError, FileNotFoundError, RuntimeError, ValueError, SyntaxError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if isinstance(exc, FileNotFoundError) and str(exc).startswith("Reviews path not found:"):
            is_tr = getattr(args, "lang", None) == "tr"
            if is_tr:
                print(
                    "hint: reviews.json dosyasını `mindmap build` otomatik üretmez; önce AI incelemesiyle oluşturulur.\n"
                    "      1) `mindmap build . -o mindmap-out --lang tr --docs --cache` (static_findings.md) "
                    "-> 2) AI adayları inceleyip reviews.json yazar "
                    "-> 3) `--reviews reviews.json --strict-reviews --report mindmap-out/audit_report.md --plan` ile tekrar çalıştırın.",
                    file=sys.stderr,
                )
            else:
                print(
                    "hint: reviews.json is not generated by `mindmap build` automatically; it is written by an AI agent.\n"
                    "      1) `mindmap build . -o mindmap-out --docs --cache` (generates static_findings.md) "
                    "-> 2) AI reviews candidates & writes reviews.json "
                    "-> 3) re-run with `--reviews reviews.json --strict-reviews --report mindmap-out/audit_report.md --plan`.",
                    file=sys.stderr,
                )
        return 1
