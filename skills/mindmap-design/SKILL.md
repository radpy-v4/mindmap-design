---
name: mindmap-design
description: Turn any code base or Markdown notes into an offline 3-tab HTML studio (Archify-style layered architecture map with live execution flows, Visustin-style control-flow flowchart, and interactive Audit & Transparency Report, plus opt-in NotebookLM mind map), module-first Markdown docs, instant code-graph & 3-tier dead-code queries, and grounded AI code-review verdicts. Use when the user asks to map a codebase, visualize architecture or execution flows, find bugs or dead code, inspect complex functions, analyze impact before/after editing, or turn notes into a mind map.
license: MIT
metadata:
  version: "2.7.2"
---

# MindMap Design

Zero-dependency offline programmer & AI-assistant companion across **3 default Studio views** (plus opt-in NotebookLM Mind Map):

1. **🏗️ Architecture Map (Meso — Archify):** Layered modules, dependency arrows, actual current execution-flow tours (entry point -> logic -> tables), and step-by-step remediation walkthroughs.
2. **🔀 Flow Map (Micro — Visustin + AI Bug-Hunt):** Python AST control-flow graph, synchronized source code, plain-language static risk consequences, and AI review verdicts.
3. **📋 Audit Report (Transparency & Remediation Dashboard):** Interactive coverage ledger (`explained / total`), Before/After verified fixes, topological fix waves, upstream side-effect shadows, and `CC × Depth × LOC` refactor matrix (with click-to-drill into Flow & Architecture).
*(Opt-in `--mindmap` / `mindmap render` / `mindmap merge`: **🧠 Mind Map** — NotebookLM-style concept & symbol tree.)*

All three default views share one offline HTML studio (`index.html`), support cross-tab drill-down navigation, one-click SVG export, and AI context copy.

---

## 1. Mode Router (Pick One Primary Mode)

| User intent | Mode | Load reference & primary command |
|---|---|---|
| *"Find bugs", "review this file/module", "investigate bottlenecks/side effects with mindmap-design"* | **🐞 Code Review & Bug-Hunt** | Read [`references/review-contract.md`](references/review-contract.md) (and [`references/remediation-plan-contract.md`](references/remediation-plan-contract.md) for multi-module fix ordering) → `mindmap_review_context` (or `mindmap flow` + `query callers`) → write `reviews.json` (with verbatim `before` on every `bug`/`risk`, optional `depends_on` / `phase`) → `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` (or MCP `strict_reviews: true, plan: true`) |
| *"Map this repo", "onboard me", "generate docs"* | **🗺️ Codebase Exploration** | `mindmap build <dir> -o mindmap-out --docs --cache` (add `--lang tr` for Turkish) |
| *"Design/curate architecture & walkthrough flows"* | **🏗️ Curated Architecture** | Read [`references/authoring-contract.md`](references/authoring-contract.md) → `mindmap build --cache` → hand-curate `mindmap.md` + `spec.json` → `mindmap merge` |
| *"Turn these notes / paper / plan into a mind map"* | **🧠 Concept Mind Map** | Read [`references/authoring-contract.md`](references/authoring-contract.md) → `mindmap render outline.md -o map.html` |
| *"Why is X failing?", "where is Y handled?"* | **🔍 Target Discovery** | Check `mindmap-out/docs/README.md` → `modules/<id>/{README,files,graph,schema}.md` (or `query overview` / `audit`) → `query search` (`sym:`/`doc:`/`route:`/`table:`/`path:`) → declare target → `mindmap_review_context` / `query callers` |
| *"Verify these changes", "check for drift"* | **✅ Independent Verify** | Read **only** declaration(s), git diff, and `mindmap_diff` (never worker transcript); re-run `query callers` / `mindmap_diff` / `mindmap_review_context` yourself (rebuild with `mindmap build --cache` if `stale: true`); verdict: `PASS` / `FAIL` / `DRIFT` |

**Declare the target before the first tool call:** In 1–5 short lines state: (1) target symbol(s)/files (or `"unknown — discovering"`), (2) the question you are answering, (3) what `"done"` looks like, (4) expected blast radius from `query callers <target>`, and (5) falsifier (`"I was wrong if test T fails or anything outside (4) changes"`). On re-declaration append a new declaration (never edit or delete the old one); do not drift silently.

**Confirm before building:** When scope or target is ambiguous, state the chosen mode, target path/files, and outputs in 1–2 short lines before running heavy scans. Skip pausing when the user already pinned the exact file/command.

---

## 2. Non-Negotiable Invariants

1. **Ground every claim in tool output or read source:** Never invent symbols, callers, tables, or `file:line` citations. Read `code_graph.json`, `flow --json`, or the actual source lines first.
2. **Never label a static flag a bug without reading the code:** `SWALLOWED_EXCEPTION` or `INCONSISTENT_RETURN` may be intentional (e.g., optional fallback). Verify the surrounding lines before writing a `bug` verdict.
3. **Keep maps readable (4/10 density):** Do not dump raw 40-line prose into node labels; put explanations and `file:line` citations in `> quotes` or `reviews.json`.
4. **Honest delivery:** Follow [`references/delivery-contract.md`](references/delivery-contract.md) before reporting completion.

---

## 3. Quick CLI & MCP Reference

```bash
# 1. Full or scoped project scan (3-tab index.html [Architecture · Flow · Report] + architecture.html + 4-file module docs + code_graph.json + static_findings.md; add --mindmap for mindmap.html/md)
mindmap build <project> -o mindmap-out --docs --cache [--scope <module|glob>] [--lang tr] [--mindmap]
# 1b. Embed AI verdicts & remediation plan (run ONLY after AI generates reviews.json)
mindmap build <project> -o mindmap-out --docs --cache --reviews reviews.json --strict-reviews --report mindmap-out/audit_report.md --plan

# 2. Instant impact, search, overview & relationship queries
mindmap query overview [-p <project>] [--lang en|tr]
mindmap query search <sym:|doc:|route:|table:|path:query> -g mindmap-out/code_graph.json [--lang en|tr]
mindmap query callers <Symbol> -g mindmap-out/code_graph.json [--limit 40]
mindmap query callees <Symbol|File> -g mindmap-out/code_graph.json [--depth 1..5]
mindmap query trace <Symbol> -g mindmap-out/code_graph.json [--depth 1..5]
mindmap query tests_for <Symbol|File> -g mindmap-out/code_graph.json
mindmap query subclasses <Class> -g mindmap-out/code_graph.json
mindmap query dead_code [scope] [-p <project>] [--reviews reviews.json] [--unreviewed-only] [--offset N] [--limit N] [--lang en|tr]
mindmap query deps <file>      -g mindmap-out/code_graph.json
mindmap query file <file>      -g mindmap-out/code_graph.json

# 3. Visustin-style control-flow analysis
mindmap flow <file.py> [Class.method] [--json] [-o flow.html] [--lang tr] [--reviews reviews.json]

# 4. Architectural health diff, git diff impact & structural audit
mindmap diff-arch <before_out_or_graph> <after_out_or_graph> [--json] [--lang tr] [--fail-on-regression]
mindmap diff <project> [--base HEAD] [--declared <targets>] [--json] [--lang tr]
mindmap audit <project> [--scope <module|glob>] [--preset quick_triage|strict_audit] [--json] [--lang tr]

# 5. Curated outputs
mindmap render <outline.md> -o mindmap.html [--title "..."] [--lang tr] [--reviews reviews.json]
mindmap archmap <spec.json> -o architecture.html [--title "..."] [--reviews reviews.json]
mindmap merge <outline.md> <spec.json> [--flow <file.py>] -o studio.html [--lang tr] [--reviews reviews.json]
```

**MCP server:** `python -m mindmap_design.mcp_server` (or `mindmap-mcp`) exposes `mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, and `mindmap_audit` with `outputSchema` + `structuredContent` and bounded output.

## Safety

The scanner reads files as text only; it never imports or executes scanned code and never follows symlinks. All text embedded in generated HTML is escaped.
