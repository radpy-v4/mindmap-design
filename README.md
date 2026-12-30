<div align="center">

# 🧠 MindMap Design

### Interactive architecture maps, control-flow charts & audit reports of **your** project

**One command. Self-contained HTML. No server, no cloud, no dependencies.**

[English](README.md) · [Türkçe](README.tr.md) · [Live Demo](https://radpy-v4.github.io/mindmap-design/) · [Open WebUI Demo (605 Files)](https://radpy-v4.github.io/mindmap-design/open-webui/) · [1,000+ File Live Demo](https://radpy-v4.github.io/mindmap-design/synthetic/)

[![PyPI](https://img.shields.io/pypi/v/mindmap-design)](https://pypi.org/project/mindmap-design/)
[![Python 3.9+](https://img.shields.io/pypi/pyversions/mindmap-design)](https://pypi.org/project/mindmap-design/)
[![CI](https://github.com/radpy-v4/mindmap-design/actions/workflows/python.yml/badge.svg)](https://github.com/radpy-v4/mindmap-design/actions/workflows/python.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/radpy-v4/mindmap-design/blob/master/LICENSE)
[![radpy-v4/mindmap-design MCP server](https://glama.ai/mcp/servers/radpy-v4/mindmap-design/badges/score.svg)](https://glama.ai/mcp/servers/radpy-v4/mindmap-design)

</div>

---

## Try in 5 seconds

```bash
git clone https://github.com/radpy-v4/mindmap-design.git && cd mindmap-design
python mindmap.py build . -o mindmap-out --reviews examples/self-demo/reviews.json --plan
```

Open `mindmap-out/index.html` in your browser (`1` Architecture Map · `2` Flow Map · `3` Audit Report — mapping `mindmap-design` itself!). Requires **Python 3.9+** and nothing else.

## 3 Core Workflows

> New to `mindmap-design`? See the [Step-by-Step Usage Guide (`docs/workflow.md`)](docs/workflow.md) for the exact run order (`build` → AI `reviews.json` → `--reviews --plan` → daily `query`/`diff` loop).

1. **Understand a codebase & its live business flows offline:** `mindmap build . -o mindmap-out --docs --cache` generates the unified 3-tab Studio (`index.html`: `1` Architecture Map with **`▶️ Flow:`** live execution chains · `2` 3-Pane Flow Map · `3` Interactive Audit Report), module-first Markdown docs, and `code_graph.json` (`--cache` enables incremental re-use via `scan_cache.json` + git-blob content hashing, and `--no-html` refreshes `code_graph.json` / `docs/` in sub-seconds).
2. **Check blast radius & 3-tier dead code before/after editing:** `mindmap query callers <Symbol>` / `tests_for` / `trace` / `dead_code` (or `mindmap_query` via MCP) maps caller impact and classifies zero-call symbols into **Truly Unreferenced**, **Test-Only**, and **Dynamic Callback / Hook (Live)** with AST `file:line` evidence; `mindmap diff` checks `--declared` scope drift, `orphaned_symbols`, and upstream exception-swallowing `side_effect_warnings`.
3. **Audit architecture & hunt bugs with full transparency (3-step flow):** `mindmap audit` detects SPOFs, bottlenecks, and blind spots; **(1)** `mindmap build . -o mindmap-out --docs --cache` surfaces zero-token **unverified bug-risk candidates** (`SWALLOWED_EXCEPTION` with `high/medium/low` risk tiers, `UNREACHABLE_CODE`, `INFINITE_LOOP_RISK`, `FINALLY_OVERRIDES_EXIT`, `INCONSISTENT_RETURN`, `MUTABLE_DEFAULT_ARG`) and the deduplicated **`CC × Depth × LOC` Pragmatic Refactor Matrix**; **(2)** the AI agent pages through `mindmap_findings` (`unreviewed_only=True`, zero sampling) + `mindmap_review_context` and records `bug`, `risk`, or `ok` verdicts in `reviews.json`; **(3)** *only after `reviews.json` exists*, run `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` to embed verified Before/After fixes, topological remediation waves, upstream side-effect shadows (`⚠️ Stale ok`), and the **Audit Transparency Coverage Ledger (`explained / total`)** into `index.html` and `audit_report.md` (or `.html`).

## What it does

Point it at any code base and get an offline **3-tab HTML studio** (`index.html`), plus standalone files:

| Output | What you see |
| :-- | :-- |
| `index.html` | Unified 3-tab studio (`1` 🏗️ Architecture Map · `2` 🔀 Flow Map · `3` 📋 Audit Report) with live `explained / total` coverage pill, `?` quick-guide, clickable `1–3` shortcuts, cross-view drill-down, and shared Dark/Light theme |
| `architecture.html` | Layered modules (`80+` module clustering, `Ctrl+K` module & secondary-file search), dependency & SQL/API bridge arrows, **`▶️ Flow:` live execution scenarios** (`Entry -> Service -> SQL Table`), *Fix Order* tour, and **Diagnostics Mode** gauges |
| `mindmap flow <file.py>` | 3-pane VS Code-style Flow Map (`Core→UI` File Queue with `HUB / SERVICE / LEAF` roles + `Flagged \| All` outline, Visustin CFG, plain-language consequence notes, `High Risk` / `✓ Explained` / `? Unexplained` tags, **`📊 CC×Depth×LOC` Refactor Matrix**, AI verdicts & synchronized code) + **Copy AI Bug-Hunt Prompt** |
| `audit_report.md` / `.html` | Generated via `--report` or `mindmap report` (and always embedded as Tab 3 of `index.html`): **Audit Transparency Coverage Ledger**, **`--plan` Topological Fix Waves & Upstream Side-Effect Shadows**, Before/After code fixes, verified intentional (`ok`) patterns, and the Pragmatic Refactor Matrix |
| `static_findings.md` / `.json` | Agent-readable ledger of **every** static bug-risk candidate, the deduplicated `CC × Depth × LOC` Refactor Matrix, import cycles, and architectural rule violations (`mindmap_findings` pages through `static_findings.json` with `offset`, `swallow_risk`, `min_loc`, `min_depth`, and `unreviewed_only`) |
| `mindmap.html` / `mindmap.md` | Opt-in NotebookLM-style concept & symbol tree — generated on codebase builds when `--mindmap` is passed, or from any Markdown outline via `mindmap render` / `mindmap merge` |

It also renders **any Markdown outline** (research notes, whitepapers, plans) as a mind map via `mindmap render`.

Supported code: **Python-first** (deep AST symbols/imports/routes, Visustin-style control-flow graphs, static bug-risk findings, and MCP flow analysis), JavaScript / TypeScript (regex-based symbols, imports, and routes), and Go, Java, Kotlin, C#, Rust, PHP, Ruby (lightweight directory & symbol mapping). SQL `CREATE TABLE` files are used to show which modules touch which tables.

### Demo & Screenshots (`mindmap-design` Mapping & Auditing Itself)

<div align="center">

![MindMap Design Self-Audit Walkthrough](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/demo.gif)

*Walkthrough of the offline 3-tab studio (`1` Architecture Map + Live Execution Flow & Diagnostics → `3` Interactive Audit Report → `2` 3-Pane Flow Map at exact cited line → Light Theme Sync) running on `mindmap-design` itself (58 files, 769 symbols, 4 layers).*

</div>

| 1 · Architecture Map (`▶️ Flow:` Tour & Layers) | 2 · 3-Pane Control-Flow Map (`Core→UI` Queue & CFG) | 3 · Interactive Audit Report (Fix Waves & Diffs) |
| :---: | :---: | :---: |
| ![Architecture Map](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/architecture.png) | ![Flow Map](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/flow.png) | ![Audit Report](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/report.png) |

## Quick start

```bash
python mindmap.py build /path/to/your/project -o mindmap-out --docs --cache
```

Or install the `mindmap` command:

```bash
pip install .            # inside the repository
mindmap build .          # `mindmap <dir>` is shorthand for `mindmap build <dir>`
```

## Use it from an IDE / AI coding agent

Works in any IDE terminal (VS Code, JetBrains, Cursor, Antigravity …) - no plugin needed:

```bash
pip install .                                   # or: pip install -e .   (inside the clone)
mindmap build . -o mindmap-out --docs --cache   # run in your project root
```

* Open `mindmap-out/index.html` in the IDE's browser preview.
* AI agents: [`AGENTS.md`](AGENTS.md) explains the repo and the commands. Install the bundled [`skills/mindmap-design/`](skills/mindmap-design/SKILL.md) skill with one command so your agent can run the 2-stage workflow itself:

  ```bash
  mindmap install-skill                              # -> ./.agents/skills/mindmap-design
  mindmap install-skill --agent antigravity --global # -> ~/.gemini/config/skills/mindmap-design (also: claude, cursor)
  # Or without cloning/installing globally:
  uvx --from mindmap-design mindmap install-skill --agent antigravity --global
  ```

* **MCP server** (any MCP-capable IDE/agent): `python -m mindmap_design.mcp_server` (or `uvx --from mindmap-design mindmap-mcp` once on PyPI) exposes 7 tools — `mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, and `mindmap_audit` — with `outputSchema` / `structuredContent` typed JSON output. For global IDE MCP configs (where the server does not start inside your project folder), set `MINDMAP_MCP_ROOT` or pass `--root /path/to/your/projects`:

  ```json
  {
    "mcpServers": {
      "mindmap-design": {
        "command": "uvx",
        "args": ["--from", "mindmap-design", "mindmap-mcp"],
        "env": { "MINDMAP_MCP_ROOT": "/path/to/your/projects" }
      }
    }
  }
  ```

  (You can also pass `"--root", "/path/to/your/projects"` in `args` instead of `env`.)
* Ground an agent before it edits code: `mindmap query callers <Symbol> -g mindmap-out/code_graph.json`.
* Copy-paste prompts for exploration, bug-hunts with HTML/reports, and impact checks: [`docs/prompts.md`](docs/prompts.md).
  * Quick examples: *"Before changing `X`, use `mindmap_query` (`callers`, `tests_for`) to show the blast radius."* · *"Review `src/pkg/` with mindmap-design, write `reviews.json`, and run `mindmap_build` with `report='mindmap-out/audit_report.md'`."*
* Add `mindmap-out/` to your project's `.gitignore`.

## Token Efficiency & Benchmarks (MCP)

In large agentic sessions, the biggest token cost isn't one tool call — it's **multi-turn blind exploration** (`grep` → open full file → re-`grep` → open DB/infra helpers → find tests), where conversation history is re-sent on every turn ($O(T^2)$).

Measured on an active **1,073-file, 10,609-symbol (25-module) Python + TypeScript codebase** (`~4 chars ≈ 1 token`; cumulative context assumes a `3,000`-token base prompt; *t* = turns):

| Task | Full-File Baseline (Raw / Cum.) | Targeted-Slice Baseline (Raw / Cum.) | `mindmap-design` MCP (Raw / Cum.) | Savings vs Full (Raw / Cum.) | Savings vs Sliced (Raw / Cum.) |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Impact analysis** (hub callers) | 5t · `38,932` / `173,378` | 4t · `7,412` / `32,213` | 1t (`mindmap_query`) · **`938`** / **`3,938`** | **-98% / -98%** | **-87% / -88%** |
| **Deep code review** (1 complex symbol) | 4t · `31,654` / `132,805` | 4t · `1,285` / `16,050` | 1t (`mindmap_review_context`) · **`1,614`** / **`4,614`** | **-95% / -96%** | **+26% / -71%** |
| **Module bug triage** (15 files) | 3t · `16,367` / `42,146` | 3t · `2,264` / `13,698` | 1t (`mindmap_findings`) · **`1,751`** / **`4,751`** | **-89% / -89%** | **-23% / -65%** |
| **Repo onboarding + structural audit** | 5t · `24,813` / `96,378` | 3t · `6,462` / `22,409` | 1t (`overview` + `audit`) · **`567`** / **`3,567`** | **-98% / -96%** | **-91% / -84%** |
| **Target discovery + review** (unknown target) | 2t · `29,697` / `35,737` | 2t · `972` / `7,012` | 2t · **`1,669`** / **`7,724`** | **-94% / -78%** | **+72% / +10%** |

* **Real-world full-repo audit proof (not synthetic):** On the same active, in-development codebase (at 1,021 files), all **23 modules** were audited end-to-end (**388 grounded verdicts**: 179 bugs, 116 risks, 93 verified intentional patterns) and embedded into a single **3.76 MB** offline `index.html` studio with 0 target/line validation errors.
* **Built-in token guardrails:** Both `content.text` and `structuredContent` are hard-capped at `16,000` chars (`~4k` tokens) per call; multi-symbol `mindmap_review_context` calls automatically split the source line budget across symbols (`max(40, 240 // N)`); and the 7-tool MCP schema is compact (`~2.7k` tokens total, or `~35` tokens at startup on lazy-loading hosts like Antigravity).
* **No-MCP progressive-disclosure docs (`--docs`):** Even without configuring MCP, `mindmap build --docs` generates 4 `@`-mentionable Markdown files per module under `docs/modules/<mod>/` — `README.md` (`~450` tok, entry points & module deps; hand-edited notes preserved on rebuild), `files.md` (`~1.5k` tok, file sizes + 1-line grounded summaries), `graph.md` (key symbols, `file:line` callers, SQL tables), and `schema.md` (grounded `CREATE TABLE` definitions) — so any IDE agent (Antigravity, Cursor, Copilot, Claude Code, Codex) can load only the exact context layer it needs.
* **Honest caveats:** Against an agent reading targeted line slices instead of full files, cumulative savings on known-target tasks are **65–88%** (saving **2–4 turns**, latency, thinking tokens, and context rot), even when a single bundled `mindmap_review_context` payload is slightly larger in raw tokens (`+26%`) because it returns callers, `[HUB]` contracts, tests, and CFG together in one turn. For unknown-target discovery on a single symbol (`Target discovery + review`), raw/cumulative tokens vs. targeted slicing can be slightly higher (`+72%` / `+10%`) because `search` + `review_context` preloads surrounding graph context. Prompt caching lowers repeated-turn input rates, though fewer turns still reduce billable calls. For a known 50-line file you already intend to edit, read/edit it directly — `mindmap-design` shines on **100–5,000+ file repos** for impact analysis, code review, triage, and onboarding.
* **Reproduce locally on any repo:** Run [`benchmarks/token_bench.py`](benchmarks/token_bench.py) against both **Full-File** and **Targeted-Slice** baselines (`python benchmarks/token_bench.py --repo . --markdown`, `python benchmarks/token_bench.py --markdown`, or `--repo /path/to/open-webui`); raw outputs are checked into [`benchmarks/results_self.json`](benchmarks/results_self.json) and [`benchmarks/results_synthetic_1020.json`](benchmarks/results_synthetic_1020.json) (e.g. on this repo at v2.7.1: **-42% to -86%** raw and **-74% to -85%** cumulative savings against targeted line-slice reading across impact analysis, deep review, module triage, and onboarding; unknown-target discovery + review: **-2%** raw / **-49%** cumulative; turn counts are a fixed modeled workflow per task while raw char/token volumes are measured directly on the repo and live MCP responses).

## Make it fit your project

Automatic grouping works from your folder structure (wrapper folders like `src/` are skipped). To take control:

```bash
mindmap init /path/to/project      # writes mindmap.config.json with the detected modules
# edit titles, descriptions, globs …
mindmap build /path/to/project
```

```json
{
  "name": "My Shop",
  "lang": "en",
  "modules": [
    { "title": "Checkout", "desc": "Cart, payment, order placement", "include": ["src/checkout/*", "web/src/cart/*"] },
    { "title": "Catalog",  "include": ["src/catalog/*"] }
  ]
}
```

Files that no module claims land in *Shared & Unassigned*. Test files (`tests/`, `test_*.py`, `*.test.ts`, …) are indexed in the graph but hidden from maps/findings by default unless `--include-tests` is passed. Sample and fixture folders below the scanned root (`examples`, `example`, `samples`, `fixtures`, `testdata`, `test_data`, `third_party`) are skipped by default and reported on stdout (`Skipped sample/fixture dirs: …`; standard build/dependency folders like `vendor`, `node_modules`, `dist`, `venv` are always skipped silently). Set `"respect_gitignore": true` or `"unexclude_dirs": ["examples", "env"]` in `mindmap.config.json` to re-include any default-excluded folder (unknown keys on older versions raise an `unknown key` error). Full reference (layers, excludes, hand-written outline and architecture spec): [`docs/reference.md`](docs/reference.md).

## Commands

| Command | Purpose |
| :-- | :-- |
| `mindmap build [dir] -o out [--docs] [--refresh-readmes] [--cache] [--no-html] [--mindmap] [--scope mod\|glob] [--reviews reviews.json\|reviews/] [--report out.md\|.html] [--plan] [--hotspots N] [--lang tr]` | scan → `code_graph.json` (always written) + `index.html` (`Architecture · Flow · Audit Report`) + `architecture.html` + `static_findings.{md,json}` (+ 4-file docs; `--mindmap` adds `mindmap.{html,md}`). `--cache` reuses unchanged files via `scan_cache.json` + content hash; `--no-html` refreshes `code_graph.json` (+ `docs/`) without HTML/flow; `--scope` writes slices under `scopes/`; `--reviews` merges a file or `reviews/` folder read-only (`--plan` adds topological waves & side-effect shadows) |
| `mindmap merge outline.md spec.json [--flow file.py] -o studio.html` | combine Mind Map + Architecture Map (+ optional Flow Map) into one unified HTML |
| `mindmap flow file.py [fn] -o flow.html [--json]` | Visustin-style control-flow flowchart + static bug flags + AI bug-hunt prompt |
| `mindmap report reviews.json -o report.md\|.html [-p dir] [--plan]` | structured Markdown or standalone interactive HTML audit report (coverage ledger + topological waves & side-effect shadows + Before/After fixes + refactor matrix) |
| `mindmap audit [dir] [--scope ...] [--preset quick_triage\|strict_audit] [--json]` | deterministic structural graph diagnostics (SPOF, bottlenecks, MST, blind spots) |
| `mindmap diff [dir] [--base HEAD] [--declared <targets>] [-g code_graph.json]` | git-diff impact & safety analysis: changed symbols, callers, affected tests, `orphaned_symbols`, upstream exception-swallowing `side_effect_warnings`, and `--declared` drift checks |
| `mindmap diff-arch <before> <after> [--json] [--fail-on-regression]` | compare two snapshots for Tarjan SCC import cycles, edge deltas, and complexity regressions |
| `mindmap query <callers\|callees\|deps\|file\|search\|overview\|trace\|tests_for\|subclasses\|dead_code> [target] [-g code_graph.json] [--depth 1..5] [--lang en\|tr]` | instant lookup of callers, callees, deps, file info, `fan_in`-ranked search (`sym:`/`doc:`/`route:`/`table:`/`path:`), repo overview with `graph_digest`, multi-hop trace, tests (incl. barrel re-exports), subclasses, or AST 3-tier `dead_code` (`unreferenced` / `test_only` / `dynamic_callbacks`; pages with `--offset`, review-aware with `--reviews` / `--unreviewed-only`), with `did_you_mean` suggestions |
| `mindmap install-skill [dir] [--agent agents\|antigravity\|claude\|cursor] [--global]` | install the bundled AI agent skill (`SKILL.md` + contracts) into a project or global skills folder |
| `mindmap init [dir]` | write a starter `mindmap.config.json` |
| `mindmap scan [dir] -o graph.json` | scan only |
| `mindmap render outline.md -o map.html` | Markdown outline → mind map |
| `mindmap archmap spec.json -o map.html` | hand-written architecture spec → architecture map |

## Markdown outline syntax

```markdown
# Central Topic
## Branch
- Leaf concept #focal
  > "Quote or explanation shown in the side panel."
  [Related: Another Branch]
  - Nested detail
```

`> quote` = grounded citation · `#focal` / `#critical` = accent colour · `[Related: X]` = clickable cross-link · plain indented text = details.

## Examples

| Path | Contents |
| :-- | :-- |
| `examples/self-demo/` | `mindmap-design` mapping and auditing **itself** (`index.html`, `architecture.html`, `audit_report.{html,md}`, `static_findings.{md,json}`, and grounded `reviews.json`; powers the root GitHub Pages Live Demo) |
| `examples/open-webui-demo/` | real-world 605-file live demo generated from `open-webui/open-webui` (`8f8ff29`) with non-security architectural & maintainability review cards |
| `examples/ai_systems_architecture.*` | hand-written Markdown mind map (`mindmap render`) |
| `examples/sample-shop/` | compact multi-stack (Python + TypeScript + SQL) fixture used by the automated test suite |

## Safety & privacy

* The scanner **only reads files as text**; it never imports or runs your code and never follows symlinks.
* Generated HTML is fully offline (no CDN, no web fonts, no network calls) and escapes every title, docstring and file name.
* `mindmap.config.json` paths must be relative to the project; unknown keys are rejected.
* The MCP server confines `project`, `output`, and `file` paths to the current working directory (or `--root` / `MINDMAP_MCP_ROOT`; pass `--root *` or set `MINDMAP_MCP_ROOT=*` to disable).
* Output contains file paths and docstrings of your project - review before publishing.

## Development

```bash
python -m unittest discover -s tests -v
```

Contributions are welcome — see [CONTRIBUTING.md](https://github.com/radpy-v4/mindmap-design/blob/master/CONTRIBUTING.md).

## License

MIT - see [LICENSE](LICENSE).

<!-- mcp-name: io.github.radpy-v4/mindmap-design -->
