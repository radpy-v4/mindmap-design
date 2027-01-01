<div align="center">

# 🧠 MindMap Design

### AST code graph, architecture maps & MCP server for **your** project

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

Open `mindmap-out/index.html` in your browser (`1` Architecture Map · `2` Flow Map · `3` Audit Report — mapping `mindmap-design` itself). Requires **Python 3.9+** and nothing else. Zero-install MCP/CLI option: `uvx --from mindmap-design mindmap-mcp`.

## Why teams use it

* **Offline 3-tab HTML studio (`index.html`):** Layered modules, live execution chains (`▶️ Flow:`), 3-pane control-flow map, and interactive audit reports.
* **Impact & 3-tier dead-code checks:** `mindmap query` and `mindmap diff` map callers, tests, `orphaned_symbols`, and exception-swallowing side effects.
* **MCP & `--docs` token savings:** Up to **-98% raw / -98% cumulative** tokens vs. full-file reads on impact analysis (1,073-file Python + TS benchmark). See [`docs/benchmarks.md`](docs/benchmarks.md) for full tables and caveats.

> Full run order: [`docs/workflow.md`](docs/workflow.md) (`build` → AI `reviews.json` → `--reviews --plan` → daily `query`/`diff`).

## Audit Workflow (3 Steps)

1. **Build & surface candidates:** `mindmap build . -o mindmap-out --docs --cache` generates `code_graph.json`, module docs, `static_findings.{md,json}`, and the `CC × Depth × LOC` Refactor Matrix.
2. **Review with an AI agent:** Page through `mindmap_findings` (`unreviewed_only=True`) + `mindmap_review_context` and record `bug`, `risk`, or `ok` verdicts in `reviews.json`.
3. **Embed verified fixes:** Run `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` to write topological fix waves, side-effect shadows (`⚠️ Stale ok`), and the `explained / total` coverage ledger into `index.html` and `audit_report.md`.

## What it does

| Output | What you see |
| :-- | :-- |
| `index.html` | 3-tab offline studio (`1` Architecture · `2` Flow · `3` Audit Report) with `explained / total` pill, `Ctrl+K`/shortcuts, and shared Dark/Light theme |
| `architecture.html` | Layered modules (`80+` clustering), SQL/API bridges, `▶️ Flow:` scenarios, *Fix Order* tour, and Diagnostics Mode |
| `mindmap flow <file.py>` | 3-pane Flow Map (`Core→UI` queue, Visustin CFG, `ONE_ITERATION_LOOP` & `QUADRATIC_LOOP_RISK` loop checks, `CC×Depth×LOC` matrix, AI verdicts, synced code & bug-hunt prompt) |
| `audit_report.md` / `.html` | Coverage ledger, `--plan` fix waves, side-effect shadows, Before/After diffs, and refactor matrix |
| `static_findings.md` / `.json` | Full static risk & loop-bottleneck ledger (with ready-to-use fix `hint`s), import cycles, and rule violations for paged MCP review |
| `mindmap.html` / `mindmap.md` | Opt-in concept & symbol tree (`--mindmap`, `mindmap render`, `mindmap merge`) |

Supported code: **Python-first** (AST, CFG, MCP flow), JavaScript/TypeScript (regex symbols/routes), Go, Java, Kotlin, C#, Rust, PHP, Ruby (lightweight mapping), and SQL `CREATE TABLE` links.

### Demo & Screenshots (`mindmap-design` Mapping & Auditing Itself)

<div align="center">

![MindMap Design Self-Audit Walkthrough](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/demo.gif)

*Offline 3-tab studio walkthrough on `mindmap-design` itself (58 files, 769 symbols, 4 layers).*

</div>

| 1 · Architecture Map | 2 · 3-Pane Flow Map | 3 · Audit Report |
| :---: | :---: | :---: |
| ![Architecture Map](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/architecture.png) | ![Flow Map](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/flow.png) | ![Audit Report](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/report.png) |

## Quick start

```bash
python mindmap.py build /path/to/your/project -o mindmap-out --docs --cache
pip install -e . && mindmap build .   # shorthand for `mindmap build .`
```

## IDE & AI Agent Integration

* **Skill install:**
  ```bash
  mindmap install-skill                              # -> ./.agents/skills/mindmap-design
  mindmap install-skill --agent antigravity --global # -> ~/.gemini/config/skills/mindmap-design (also: claude, cursor)
  uvx --from mindmap-design mindmap install-skill --agent antigravity --global
  ```
* **MCP server** (`mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, `mindmap_audit`):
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
* **No-MCP docs (`--docs`):** Generates `README.md`, `files.md`, `graph.md`, and `schema.md` under `docs/modules/<mod>/` for `@`-mentions.
* **Prompts & contracts:** [`AGENTS.md`](AGENTS.md) and [`docs/prompts.md`](docs/prompts.md). Add `mindmap-out/` to `.gitignore`.

## Benchmarks Snapshot

On a 1,073-file, 10,609-symbol (25-module) Python + TS codebase (`~4 chars ≈ 1 token`, `3,000`-token base prompt):

| Task | Full-File (Raw / Cum.) | MCP (Raw / Cum.) | Savings vs Full |
| :-- | :-- | :-- | :-- |
| Impact analysis | 5t · `38,932` / `173,378` | 1t · `938` / `3,938` | **-98% / -98%** |
| Deep review | 4t · `31,654` / `132,805` | 1t · `1,614` / `4,614` | **-95% / -96%** |
| Module triage | 3t · `16,367` / `42,146` | 1t · `1,751` / `4,751` | **-89% / -89%** |
| Onboarding + audit | 5t · `24,813` / `96,378` | 1t · `567` / `3,567` | **-98% / -96%** |

* MCP responses cap output at 16,000 chars (`~4k` tokens) and split multi-symbol review budgets.
* Against targeted line slices, cumulative savings are **65–88%** on known targets; small single-file edits are still faster to read directly.
* Reproduce with `python benchmarks/token_bench.py --repo . --markdown` (results: [`benchmarks/results_self.json`](benchmarks/results_self.json)).

## Make it fit your project

```bash
mindmap init /path/to/project && mindmap build /path/to/project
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

Unclaimed files go to *Shared & Unassigned*. Tests are indexed but hidden unless `--include-tests`. Sample/fixture dirs (`examples`, `fixtures`, `testdata`, `third_party`, …) are skipped and logged; `vendor`, `node_modules`, `dist`, `venv` are skipped silently. Use `"respect_gitignore": true` or `"unexclude_dirs"` in `mindmap.config.json` to override. Details: [`docs/reference.md`](docs/reference.md).

## Commands

| Command | Summary |
| :-- | :-- |
| `mindmap build` | Scan → `code_graph.json`, `index.html`, `architecture.html`, `static_findings.{md,json}` (`--docs`, `--cache`, `--no-html`, `--mindmap`, `--scope`, `--reviews`, `--report`, `--plan`, `--hotspots`, `--lang`) |
| `mindmap merge` | Combine outline + arch spec (+ optional flow) into one HTML |
| `mindmap flow` | Visustin-style CFG + static flags + AI prompt |
| `mindmap report` | Standalone Markdown or HTML audit report (`--plan`) |
| `mindmap audit` | Structural graph diagnostics (SPOF, bottlenecks, MST, blind spots) |
| `mindmap diff` | Git-diff impact, `orphaned_symbols`, `side_effect_warnings`, `--declared` |
| `mindmap diff-arch` | Snapshot diff for Tarjan SCC cycles, edges, complexity |
| `mindmap query` | `callers`, `callees`, `deps`, `file`, `search`, `overview`, `trace`, `tests_for`, `subclasses`, `dead_code` |
| `mindmap install-skill` | Install skill for `agents`, `antigravity`, `claude`, or `cursor` |
| `mindmap init / scan / render / archmap` | Config starter, scan-only, Markdown mind map, manual arch spec |

## Markdown outline syntax

```markdown
# Central Topic
## Branch
- Leaf concept #focal
  > "Quote or explanation shown in the side panel."
  [Related: Another Branch]
  - Nested detail
```

## Examples

* `examples/self-demo/` — Self-audit showcase powering GitHub Pages.
* `examples/open-webui-demo/` — 605-file `open-webui` architectural review demo.
* `examples/ai_systems_architecture.*` — Hand-written Markdown mind map.
* `examples/sample-shop/` — Multi-stack test fixture.

## Safety & privacy

* The static scanner reads files as text only; it never executes code or follows symlinks.
* Generated HTML is offline, escapes output, and confines MCP paths to `MINDMAP_MCP_ROOT` / `--root` (use `*` to disable).
* Review generated paths and docstrings before publishing.

## Development

```bash
python -m unittest discover -s tests -v
```

Contributions are welcome — see [CONTRIBUTING.md](https://github.com/radpy-v4/mindmap-design/blob/master/CONTRIBUTING.md).

## License

MIT - see [LICENSE](LICENSE).

<!-- mcp-name: io.github.radpy-v4/mindmap-design -->