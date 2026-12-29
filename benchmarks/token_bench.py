"""Reproducible token benchmark comparing classic discovery, targeted line-slice reading, and MCP (roadmap A11).

Usage:
    python benchmarks/token_bench.py --markdown --json-out benchmarks/results_synthetic_1020.json
    python benchmarks/token_bench.py --repo /path/to/open-webui --markdown --json-out results_open_webui.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.flow import analyze_project  # noqa: E402
from mindmap_design.mcp_server import TOOLS, call_tool  # noqa: E402
from mindmap_design.modules import build_modules  # noqa: E402
from mindmap_design.query import load_graph_data, run_query  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402

CHARS_PER_TOKEN = 4
DEFAULT_BASE_PROMPT_TOKENS = 3000


def _tok(chars: int) -> int:
    return max(1, round(chars / CHARS_PER_TOKEN))


def _cumulative_tokens(turn_chars: list[int], base_prompt_tokens: int = DEFAULT_BASE_PROMPT_TOKENS) -> dict[str, int]:
    """Compute raw output tokens and cumulative multi-turn input+output context tokens."""
    turn_tokens = [_tok(c) for c in turn_chars]
    raw_total = sum(turn_tokens)
    cumulative = 0
    running_history = base_prompt_tokens
    for t_tok in turn_tokens:
        running_history += t_tok
        cumulative += running_history
    return {
        "turns": len(turn_chars),
        "raw_chars": sum(turn_chars),
        "raw_tokens": raw_total,
        "cumulative_tokens": cumulative,
    }


def _pct_saving(baseline: int, mcp: int) -> float:
    if baseline <= 0:
        return 0.0
    return round((1.0 - (mcp / baseline)) * 100.0, 1)


def _git_head_sha(repo: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except OSError:
        return ""


def _read_text(repo: Path, rel: str) -> str:
    try:
        return (repo / rel).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _read_slice(repo: Path, rel: str, center_line: int, half_window: int = 40) -> str:
    lines = _read_text(repo, rel).splitlines()
    if not lines:
        return ""
    lo = max(0, center_line - 1 - half_window)
    hi = min(len(lines), center_line - 1 + half_window)
    return "\n".join(f"{idx + 1}:{lines[idx]}" for idx in range(lo, hi))


def _grep_repo(repo: Path, files: list[str], needle: str, *, max_hits: int | None = None) -> tuple[str, list[tuple[str, int]]]:
    out_lines: list[str] = []
    hits: list[tuple[str, int]] = []
    for rel in files:
        for idx, line in enumerate(_read_text(repo, rel).splitlines(), 1):
            if needle in line:
                hits.append((rel, idx))
                if max_hits is None or len(out_lines) < max_hits:
                    out_lines.append(f"{rel}:{idx}:{line.strip()}")
    if max_hits is not None and len(hits) > max_hits:
        out_lines.append(f"... [{len(hits) - max_hits} more matches truncated]")
    return "\n".join(out_lines), hits


def _select_benchmark_targets(repo: Path, out_dir: Path) -> dict[str, Any]:
    cfg = load_config(repo)
    graph = CodeGraph(cfg).scan()
    modules = build_modules(graph, cfg)
    data = load_graph_data(output_dir=out_dir, project_root=repo)
    overview = run_query(data, "overview", limit=15)

    # 1. Highest fan-in hub symbol for impact analysis
    hubs = overview.get("hubs") or []
    if hubs:
        hub = hubs[0]
        hub_name = str(hub["name"])
        hub_bare = hub_name.rsplit(".", 1)[-1]
        hub_file = str(hub["file"])
        hub_line = int(hub["line"])
    else:
        first_rel = next(iter(graph.files))
        first_sym = (graph.files[first_rel].get("symbols") or [{"name": "main", "line": 1}])[0]
        hub_name = hub_bare = str(first_sym["name"])
        hub_file = first_rel
        hub_line = int(first_sym.get("line") or 1)

    # 2. Best Python function for deep code review (flagged + highest complexity)
    py_code_files = [
        rel for rel, info in sorted(graph.files.items())
        if info.get("lang") == "python" and info.get("role") != "test"
    ]
    hotspots, all_findings = analyze_project(repo, py_code_files, max_functions=20)
    # Nested closures (e.g. ``Cls.method.visit``) are not graph symbols; review_context would return "not found".
    graph_quals = {
        (rel, f"{s['parent']}.{s['name']}" if s.get("parent") else s["name"])
        for rel, info in graph.files.items()
        for s in info.get("symbols") or []
    }
    reviewable = [fn for fn in hotspots["functions"] if (fn["file"], fn["name"]) in graph_quals]
    if reviewable:
        top_fn = reviewable[0]
        review_symbol = str(top_fn["name"])
        review_file = str(top_fn["file"])
        review_line = int(top_fn["line"])
        review_end_line = int(top_fn.get("end_line") or review_line + 40)
    elif py_code_files:
        review_file = py_code_files[0]
        syms = graph.files[review_file].get("symbols") or [{"name": hub_bare, "line": 1, "end_line": 40}]
        review_symbol = str(syms[0]["name"])
        review_line = int(syms[0].get("line") or 1)
        review_end_line = int(syms[0].get("end_line") or review_line + 40)
    else:
        review_file, review_symbol, review_line, review_end_line = hub_file, hub_name, hub_line, hub_line + 40

    # 3. Module with most Python findings (or largest Python module) for bug triage
    findings_by_mod: dict[str, int] = {}
    mod_by_file = {rel: m["id"] for m in modules for rel in m["files"]}
    for f in all_findings:
        mid = mod_by_file.get(f["file"], "")
        if mid:
            findings_by_mod[mid] = findings_by_mod.get(mid, 0) + 1
    py_modules = [
        m for m in modules
        if any(rel.endswith((".py", ".pyw")) for rel in m["files"])
    ] or modules
    triage_mod = max(
        py_modules,
        key=lambda m: (findings_by_mod.get(m["id"], 0), len(m["files"])),
    )

    return {
        "files_count": len(graph.files),
        "symbols_count": sum(len(f.get("symbols") or []) for f in graph.files.values()),
        "modules_count": len(modules),
        "all_files": sorted(graph.files.keys()),
        "entry_points": (overview.get("entry_points") or sorted(graph.files.keys()))[:3],
        "hub_symbol": hub_name,
        "hub_bare": hub_bare,
        "hub_file": hub_file,
        "hub_line": hub_line,
        "review_symbol": review_symbol,
        "review_file": review_file,
        "review_line": review_line,
        "review_end_line": review_end_line,
        "review_imports": list((graph.files.get(review_file) or {}).get("imports") or [])[:2],
        "triage_module_id": triage_mod["id"],
        "triage_module_files": [rel for rel in triage_mod["files"] if rel.endswith((".py", ".pyw"))] or list(triage_mod["files"]),
    }


def run_benchmark(
    repo: Path,
    *,
    label: str = "",
    base_prompt_tokens: int = DEFAULT_BASE_PROMPT_TOKENS,
) -> dict[str, Any]:
    """Run the 4 standard benchmark tasks on ``repo`` and return structured measurements."""
    repo = repo.resolve()
    with tempfile.TemporaryDirectory() as tmp_out:
        out_dir = Path(tmp_out) / "mindmap-out"
        call_tool("mindmap_build", {"project": str(repo), "output": str(out_dir)}, workspace_root="*")
        targets = _select_benchmark_targets(repo, out_dir)
        all_files: list[str] = targets["all_files"]

        # --- Task 1: Impact analysis (callers of top hub symbol) ---
        grep_full, hits = _grep_repo(repo, all_files, targets["hub_bare"])
        grep_capped, _ = _grep_repo(repo, all_files, targets["hub_bare"], max_hits=120)
        caller_files: list[str] = []
        caller_sites: list[tuple[str, int]] = []
        for h_rel, h_ln in hits:
            if h_rel != targets["hub_file"] and h_rel not in caller_files:
                caller_files.append(h_rel)
                caller_sites.append((h_rel, h_ln))
            if len(caller_files) >= 3:
                break
        test_listing = "\n".join(rel for rel in all_files if "test" in rel.lower())

        t1_full = [
            len(grep_full),
            len(_read_text(repo, targets["hub_file"])),
            *(len(_read_text(repo, cf)) for cf in caller_files[:2]),
            len(test_listing) + (len(_read_text(repo, caller_files[2])) if len(caller_files) > 2 else 0),
        ]
        t1_sliced = [
            len(grep_capped),
            len(_read_slice(repo, targets["hub_file"], targets["hub_line"], 40)),
            sum(len(_read_slice(repo, cf, cln, 30)) for cf, cln in caller_sites),
            len(test_listing),
        ]
        t1_mcp_txt = call_tool(
            "mindmap_query",
            {"kind": "callers", "target": targets["hub_symbol"], "project": str(repo)},
            workspace_root="*",
        )
        t1_mcp = [len(t1_mcp_txt)]

        # --- Task 2: Deep code review (1 complex method + callers + contracts + tests) ---
        rev_bare = targets["review_symbol"].rsplit(".", 1)[-1]
        rev_grep_full, rev_hits = _grep_repo(repo, all_files, rev_bare)
        rev_grep_capped, _ = _grep_repo(repo, all_files, rev_bare, max_hits=80)
        dep_files = [
            rel for rel in all_files
            if rel != targets["review_file"] and any(Path(rel).stem in imp for imp in targets["review_imports"])
        ][:2]
        if not dep_files:
            dep_files = [rel for rel, _ in rev_hits if rel != targets["review_file"]][:2]

        t2_full = [
            len(_read_text(repo, targets["review_file"])),
            len(rev_grep_full),
            sum(len(_read_text(repo, df)) for df in dep_files) or 400,
            len(test_listing) or 200,
        ]
        fn_span_half = min(105, max(45, (targets["review_end_line"] - targets["review_line"]) // 2 + 10))
        fn_center = targets["review_line"] + min(100, max(0, (targets["review_end_line"] - targets["review_line"]) // 2))
        t2_sliced = [
            len(_read_slice(repo, targets["review_file"], fn_center, fn_span_half)),
            len(rev_grep_capped),
            sum(len(_read_slice(repo, df, 1, 55)) for df in dep_files) or 300,
            min(len(test_listing), 1200) or 200,
        ]
        t2_mcp_txt = call_tool(
            "mindmap_review_context",
            {"project": str(repo), "output": str(out_dir), "symbols": [targets["review_symbol"]]},
            workspace_root="*",
        )
        t2_mcp = [len(t2_mcp_txt)]

        # --- Task 3: Module bug triage ---
        mod_files: list[str] = targets["triage_module_files"][:15]
        chunk = max(1, (len(mod_files) + 2) // 3)
        batches = [mod_files[i: i + chunk] for i in range(0, len(mod_files), chunk)][:3]
        t3_full = [sum(len(_read_text(repo, f)) for f in b) for b in batches] or [400]

        mod_grep, mod_hits = _grep_repo(repo, mod_files, "except", max_hits=80)
        mod_listing = "\n".join(mod_files)
        unique_mod_sites: list[tuple[str, int]] = []
        seen_mod_files: set[str] = set()
        for rel, ln in [*mod_hits, *((f, 1) for f in mod_files)]:
            if rel not in seen_mod_files:
                seen_mod_files.add(rel)
                unique_mod_sites.append((rel, ln))
            if len(unique_mod_sites) >= 5:
                break
        top_mod_slices = [_read_slice(repo, rel, ln, 35) for rel, ln in unique_mod_sites]
        t3_sliced = [
            len(mod_listing) + len(mod_grep),
            *( [sum(len(s) for s in top_mod_slices[:3])] if top_mod_slices else [200] ),
            *( [sum(len(s) for s in top_mod_slices[3:])] if len(top_mod_slices) > 3 else [] ),
        ]
        t3_mcp_txt = call_tool(
            "mindmap_findings",
            {"project": str(repo), "output": str(out_dir), "scope": targets["triage_module_id"]},
            workspace_root="*",
        )
        t3_mcp = [len(t3_mcp_txt)]

        # --- Task 4: Repo onboarding + structural health audit ---
        tree_txt = "\n".join(all_files)
        entry_files: list[str] = targets["entry_points"]
        route_grep_full, _ = _grep_repo(repo, all_files, "import ")
        route_grep_capped, _ = _grep_repo(repo, all_files, "import ", max_hits=150)

        t4_full = [
            len(tree_txt),
            *(len(_read_text(repo, ef)) for ef in entry_files[:2]),
            len(_read_text(repo, entry_files[2])) if len(entry_files) > 2 else 400,
            min(len(route_grep_full), 40000),
        ]
        t4_sliced = [
            min(len(tree_txt), 12000),
            sum(len(_read_slice(repo, ef, 1, 45)) for ef in entry_files),
            len(route_grep_capped),
        ]
        t4_ov_txt = call_tool("mindmap_query", {"kind": "overview", "project": str(repo)}, workspace_root="*")
        t4_aud_txt = call_tool(
            "mindmap_audit",
            {"project": str(repo), "output": str(out_dir), "preset": "quick_triage"},
            workspace_root="*",
        )
        t4_mcp = [len(t4_ov_txt) + len(t4_aud_txt)]

        # Task 5 (B12c): Unknown target discovery + review (search -> declare -> review_context)
        disc_needle = targets["review_symbol"].rsplit(".", 1)[-1]
        disc_grep_full, disc_hits = _grep_repo(repo, targets["all_files"], disc_needle, max_hits=30)
        detour_files = [rel for rel, _ in disc_hits if rel != targets["review_file"]][:2]
        t5_full = [
            len(disc_grep_full),
            *(len(_read_text(repo, df)) for df in detour_files),
            len(_read_text(repo, targets["review_file"])),
        ]
        t5_sliced = [
            min(len(disc_grep_full), 8000),
            *(len(_read_slice(repo, df, 1, 35)) for df in detour_files),
            len(_read_slice(repo, targets["review_file"], targets["review_line"], 45)),
        ]
        t5_search_txt = call_tool(
            "mindmap_query",
            {"kind": "search", "target": f"sym:{disc_needle}", "project": str(repo), "limit": 5},
            workspace_root="*",
        )
        t5_mcp = [len(t5_search_txt), len(t2_mcp_txt)]

        def build_task_row(
            task_id: str,
            title: str,
            target_desc: str,
            full_c: list[int],
            sliced_c: list[int],
            mcp_c: list[int],
            extra: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            m_full = _cumulative_tokens(full_c, base_prompt_tokens)
            m_sliced = _cumulative_tokens(sliced_c, base_prompt_tokens)
            m_mcp = _cumulative_tokens(mcp_c, base_prompt_tokens)
            row: dict[str, Any] = {
                "id": task_id,
                "task": title,
                "target": target_desc,
                "full_file_baseline": m_full,
                "targeted_slice_baseline": m_sliced,
                "mcp": m_mcp,
                "savings_vs_full_file": {
                    "raw_pct": _pct_saving(m_full["raw_tokens"], m_mcp["raw_tokens"]),
                    "cumulative_pct": _pct_saving(m_full["cumulative_tokens"], m_mcp["cumulative_tokens"]),
                },
                "savings_vs_targeted_slice": {
                    "raw_pct": _pct_saving(m_sliced["raw_tokens"], m_mcp["raw_tokens"]),
                    "cumulative_pct": _pct_saving(m_sliced["cumulative_tokens"], m_mcp["cumulative_tokens"]),
                },
            }
            if extra:
                row.update(extra)
            return row

        tasks = [
            build_task_row("impact_analysis", "Impact analysis (hub callers)", targets["hub_symbol"], t1_full, t1_sliced, t1_mcp),
            build_task_row("deep_code_review", "Deep code review (1 complex symbol)", targets["review_symbol"], t2_full, t2_sliced, t2_mcp),
            build_task_row("module_bug_triage", f"Module bug triage ({len(mod_files)} files)", targets["triage_module_id"], t3_full, t3_sliced, t3_mcp),
            build_task_row("onboarding_and_audit", "Repo onboarding + structural audit", repo.name, t4_full, t4_sliced, t4_mcp),
            build_task_row(
                "target_discovery_and_review",
                "Target discovery + review (unknown target)",
                targets["review_symbol"],
                t5_full,
                t5_sliced,
                t5_mcp,
                extra={"wrong_file_detours": {"baseline": len(detour_files), "mcp": 0}},
            ),
        ]

        # B12d-4: Silent drift detection accuracy & verifier context size
        from mindmap_design.query import load_graph_data
        from mindmap_design.query.diff import _evaluate_declared_scope

        gdata = load_graph_data(out_dir / "code_graph.json", project_root=repo)
        drift_changed_files = [targets["review_file"], targets["hub_file"]]
        drift_changed_syms = [
            {"symbol_id": f"{targets['review_file']}::{targets['review_symbol']}", "name": targets["review_symbol"], "file": targets["review_file"]},
            {"symbol_id": f"{targets['hub_file']}::{targets['hub_symbol']}", "name": targets["hub_symbol"], "file": targets["hub_file"]},
        ]
        dc = _evaluate_declared_scope(gdata, targets["review_symbol"], drift_changed_files, drift_changed_syms)
        drift_detected = bool(dc["out_of_scope"] or dc["out_of_scope_hub_callers"])
        verifier_ctx_chars = len(json.dumps(dc, ensure_ascii=False)) + len(targets["review_symbol"]) + 120
        transcript_chars = sum(t5_full)

        schema_chars = len(json.dumps(TOOLS, ensure_ascii=False, separators=(",", ":")))
        return {
            "benchmark_version": 1,
            "dataset": label or repo.name,
            "git_commit": _git_head_sha(repo) or None,
            "assumptions": {
                "chars_per_token": CHARS_PER_TOKEN,
                "base_prompt_tokens": base_prompt_tokens,
                "mcp_7_tool_schema_tokens": _tok(schema_chars),
                "turn_model": "Turns are a modeled fixed-step workflow per task (not live LLM runs); raw character/token sizes are measured directly on the repository and live MCP outputs.",
            },
            "repo_stats": {
                "files": targets["files_count"],
                "symbols": targets["symbols_count"],
                "modules": targets["modules_count"],
            },
            "tasks": tasks,
            "drift_detection": {
                "declared": targets["review_symbol"],
                "drift_detected": drift_detected,
                "out_of_scope_count": len(dc["out_of_scope"]) + len(dc["out_of_scope_hub_callers"]),
                "verifier_context_tokens": _tok(verifier_ctx_chars),
                "full_transcript_tokens": _tok(transcript_chars),
            },
        }


def _fmt_saving(pct: float) -> str:
    rounded = round(pct)
    if rounded > 0:
        return f"-{rounded}%"
    if rounded < 0:
        return f"+{abs(rounded)}%"
    return "0%"


def format_markdown_table(report: dict[str, Any]) -> str:
    stats = report["repo_stats"]
    commit_note = f" @ `{report['git_commit']}`" if report.get("git_commit") else ""
    lines = [
        f"Dataset: **{report['dataset']}**{commit_note} "
        f"({stats['files']} files, {stats['symbols']} symbols, {stats['modules']} modules; "
        f"`{report['assumptions']['chars_per_token']} chars ≈ 1 token`, "
        f"`{report['assumptions']['base_prompt_tokens']}` base prompt tokens)",
        "",
        "| Task | Full-File Baseline (Raw / Cum.) | Targeted-Slice Baseline (Raw / Cum.) | `mindmap-design` MCP (Raw / Cum.) | Savings vs Full (Raw / Cum.) | Savings vs Sliced (Raw / Cum.) |",
        "| :-- | :-- | :-- | :-- | :-- | :-- |",
    ]
    for row in report["tasks"]:
        ff = row["full_file_baseline"]
        sl = row["targeted_slice_baseline"]
        mc = row["mcp"]
        sf = row["savings_vs_full_file"]
        ss = row["savings_vs_targeted_slice"]
        lines.append(
            f"| **{row['task']}** | {ff['turns']}t · `{ff['raw_tokens']:,}` / `{ff['cumulative_tokens']:,}` | "
            f"{sl['turns']}t · `{sl['raw_tokens']:,}` / `{sl['cumulative_tokens']:,}` | "
            f"{mc['turns']}t · **`{mc['raw_tokens']:,}`** / **`{mc['cumulative_tokens']:,}`** | "
            f"**{_fmt_saving(sf['raw_pct'])}** / **{_fmt_saving(sf['cumulative_pct'])}** | "
            f"**{_fmt_saving(ss['raw_pct'])}** / **{_fmt_saving(ss['cumulative_pct'])}** |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reproducible MCP token efficiency benchmark for mindmap-design.")
    parser.add_argument(
        "--repo",
        help="Path to a local repository checkout (e.g. open-webui). Omit to run on the deterministic 1,020-file synthetic repo.",
    )
    parser.add_argument("--files", type=int, default=1020, help="File count for synthetic benchmark when --repo is omitted (default: 1020).")
    parser.add_argument("--base-prompt-tokens", type=int, default=DEFAULT_BASE_PROMPT_TOKENS, help="Base system/conversation tokens per turn.")
    parser.add_argument("--json-out", help="Optional file path to write raw JSON benchmark report.")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown comparison table to stdout.")
    args = parser.parse_args(argv)

    if args.repo:
        repo_path = Path(args.repo).resolve()
        if not repo_path.is_dir():
            print(f"error: '{args.repo}' is not a directory", file=sys.stderr)
            return 1
        report = run_benchmark(repo_path, label=repo_path.name, base_prompt_tokens=args.base_prompt_tokens)
    else:
        from tests.synthetic_fixture import generate_synthetic_project

        with tempfile.TemporaryDirectory() as tmp_repo:
            syn_root = Path(tmp_repo) / "synthetic-1020"
            generate_synthetic_project(syn_root, file_count=max(60, args.files))
            report = run_benchmark(
                syn_root,
                label=f"synthetic-python-ts-{max(60, args.files)}",
                base_prompt_tokens=args.base_prompt_tokens,
            )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.markdown:
        print(format_markdown_table(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
