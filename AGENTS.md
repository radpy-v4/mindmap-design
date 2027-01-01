# AGENTS.md — guide for AI coding agents / IDE assistants

This file is read by Antigravity, Cursor, Codex, Claude Code, Copilot and similar tools.

## What this repo is
`mindmap-design`: a zero-dependency Python (3.9+) CLI & MCP server that turns a code base or a Markdown
outline into offline interactive HTML (architecture map, control-flow chart, audit report, plus opt-in mind map) and Markdown docs.
Package: `mindmap_design/`, entry point `mindmap` (or `python mindmap.py`, or `python -m mindmap_design`).

## Use it on a project (most common task)
```bash
pip install .                                   # once, from this checkout (or: pip install -e .)
mindmap build <project_dir> -o mindmap-out --docs --cache
mindmap query callers <Symbol> -g mindmap-out/code_graph.json   # impact before editing
mindmap query deps <file>      -g mindmap-out/code_graph.json
mindmap query file <file>      -g mindmap-out/code_graph.json
mindmap query dead_code        -p <project_dir>                 # 3-tier dead-code check
```
Open `mindmap-out/index.html` (unified 3-tab Studio: Architecture · Flow · Audit Report) or `architecture.html` in a browser (pass `--mindmap` to also generate standalone `mindmap.html`).
Full workflow and outline syntax: [`skills/mindmap-design/SKILL.md`](skills/mindmap-design/SKILL.md).
Config reference: [`docs/reference.md`](docs/reference.md).

## Navigation Rule (Docs & Graph First — No Blind Reads)
Before answering a codebase question, searching randomly, or editing code, **do not** run blind `grep`/full-file reads across the repo:
1. Read `mindmap-out/docs/README.md` first (if `mindmap-out/docs/` is missing or stale, refresh it first with `python mindmap.py build . -o mindmap-out --docs --cache --no-html`).
2. Match the task to the primary module and read `mindmap-out/docs/modules/<id>/README.md`, then `files.md`, `graph.md`, or `schema.md` in that folder as needed.
3. Run `mindmap query callers <Symbol>` / `deps <file>` / `file <file>` / `search <query>` (with `-g mindmap-out/code_graph.json`, or MCP `mindmap_query` / `mindmap_review_context`) to pin exact files and line ranges.
4. Read source files only at the targeted line ranges identified by steps 1–3.

## Develop this repo
```bash
python -m unittest discover -s tests -v     # must stay green (CI: Py 3.9-3.13, Windows)
python -m compileall -q .
```

## Rules
- Keep it dependency-free (stdlib only) and Python 3.9 compatible (`from __future__ import annotations`).
- Never import or execute scanned code; scanner reads files as text only. Never follow symlinks.
- Escape every title/docstring/file name embedded in generated HTML. No CDN or network calls in templates.
- HTML templates live in `mindmap_design/assets/` and are packaged via `pyproject.toml` package-data.
- Do not commit generated output (`mindmap-out/`, `code_graph.json`, `*_cache.json`).
- Never invent symbols or `file:line` citations in maps; ground them in `code_graph.json`.

## Layout
`scanner.py` (file/symbol graph) · `modules.py` (grouping) · `diagnostics.py` (SPOF/MST/audit) · `remediation.py` (fix waves & side-effect shadows) ·
`outline.py`/`parser.py` (Markdown outline) · `render.py`/`autospec.py` (HTML) · `flow.py`/`complexity.py` (control-flow, loop bottlenecks & refactor matrix) ·
`docs.py` (Markdown docs & audit coverage) · `query/` (`callers`/`trace`/`diff`/`dead_code`/`review`) · `mcp_server.py` · `cli.py` · `config.py`.
