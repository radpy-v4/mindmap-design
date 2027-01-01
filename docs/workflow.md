# MindMap Design — End-to-End Guide (From Installation to Final Outputs)

[English](workflow.md) · [Türkçe](workflow.tr.md) · [Prompts](prompts.md) · [Reference](reference.md)

`mindmap-design` turns any codebase or Markdown outline into **fully offline interactive HTML maps**, **module-first Markdown documentation**, and **evidence-grounded AI audit reports** using **zero external dependencies** (Python `3.9+` standard library only).

> [!IMPORTANT]
> **Three Core Safety & Transparency Principles**
> 1. **Never executes scanned code:** The scanner reads source files strictly as plain text (never `import` or `exec`) and never follows symbolic links (`symlink`).
> 2. **100% offline HTML:** Generated HTML files make zero CDN, web-font, or network requests, and escape every embedded title, filename, docstring, and code snippet.
> 3. **Zero dark spots & no invented intent:** The tool never guesses stale historical intent — it translates **what the current code actually does today** into plain language and transparently reports the exact count of any static bug-risk candidates not yet inspected by AI.

---

## 0. Quick Router (Where Should You Start?)

| What you want to do | Recommended path |
| :--- | :--- |
| **Understand a project & trace execution flows (0 AI tokens)** | **Stage 1** (Install) → `mindmap build . -o mindmap-out --docs --cache` → **Stage 6** (`index.html` & `docs/README.md`) |
| **Check blast radius & find dead code before/after edits** | Build once → **Stage 4** (`query callers`, `tests_for`, `dead_code`, `diff`) |
| **Run a zero-dark-spot AI bug audit & topological fix plan** | **Stage 3** (Initial scan) → **Stage 5** (`reviews.json` + `--reviews --strict-reviews --plan`) → **Stage 6** |

```mermaid
flowchart TD
    A["1. Install & Connect (CLI / Agent Skill / MCP Server)"] --> B["2. Configure (Auto-Detect or mindmap.config.json)"]
    B --> C["3. Static Graph Scanner (scanner.py -> code_graph.json + scan_cache.json)"]
    C --> D["4. Module & Layer Grouping (modules.py + diagnostics.py)"]
    C --> E["5. Python AST Flow & Loop Engine (flow.py + complexity.py -> static_findings.json)"]
    C --> F["6. Instant Graph Queries & 3-Tier Dead-Code Classifier (query/ + dead_code.py)"]
    E --> G["7. Initial Output: 3-Tab index.html + static_findings.md + docs/"]
    G --> H["8. AI Review Loop (mindmap_findings + mindmap_review_context -> reviews.json)"]
    H --> I["9. Grounding & Planning (--strict-reviews --plan -> Side-Effect Shadows & Waves)"]
    I --> J["10. Final Output: Verdict-Embedded index.html + audit_report.md + diff Guard"]
```

---

## Stage 1: Installation & AI Agent Integration

Because `mindmap-design` has zero third-party dependencies (`dependencies = []` in [`pyproject.toml`](../pyproject.toml)), **Python 3.9+** is the only prerequisite.

### 1.1. CLI Installation Modes

| Scenario | Command | Description |
| :--- | :--- | :--- |
| **Zero-install (run directly from clone)** | `python mindmap.py build <project_path> -o mindmap-out` | Runs directly via [`mindmap.py`](../mindmap.py) without installing anything. |
| **Standard CLI install** | `pip install .` | Installs the `mindmap` and `mindmap-mcp` entry points into your active virtualenv. |
| **Editable developer install** | `pip install -e .` | Reflects local source edits immediately without reinstalling. |
| **One-shot run via PyPI / `uvx`** | `uvx --from mindmap-design mindmap build .` | Runs in an isolated ephemeral environment without permanent installation. |

### 1.2. AI Coding Agent Skill (`SKILL.md`) Installation

To teach agents (Antigravity, Cursor, Claude Code, Codex) the grounded `mindmap-design` workflow (blast-radius check first, zero-sampling audit transparency, verbatim `before` evidence in `reviews.json`), install the bundled skill ([`skills/mindmap-design/SKILL.md`](../skills/mindmap-design/SKILL.md)) with one command:

```bash
# Install into the current workspace (./.agents/skills/mindmap-design)
mindmap install-skill

# Install into Antigravity global skills (~/.gemini/config/skills/mindmap-design)
mindmap install-skill --agent antigravity --global

# Other supported agent conventions: claude, cursor, agents
mindmap install-skill --agent cursor --global
```

### 1.3. MCP Server (`mindmap-mcp`) Configuration

For MCP-capable IDEs, [`mindmap_design/mcp_server.py`](../mindmap_design/mcp_server.py) exposes 7 typed tools (`outputSchema` + bounded `structuredContent`) over stdio:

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

*(For a local virtualenv install, use `"command": "mindmap-mcp"` and `"args": ["--root", "/path/to/your/projects"]`.)*

> [!NOTE]
> **Workspace Confinement (`--root` / `MINDMAP_MCP_ROOT`):** By default, the MCP server confines all `project`, `output`, and `file` paths to its working directory or the directory specified via `--root` / `MINDMAP_MCP_ROOT`. Pass `--root *` to disable path confinement.

---

## Stage 2: Project Configuration (`mindmap init` & `mindmap.config.json`)

You can run `mindmap build <project>` **without any configuration file**. The tool inspects your folder layout (skipping wrapper roots such as `src/`) and detects modules and architectural layers automatically.

When you want explicit control, generate a starter config:

```bash
mindmap init <project_dir>
```

This creates `mindmap.config.json` (or `.mindmap.json`) in the project root ([`mindmap_design/config.py`](../mindmap_design/config.py)). Unknown keys raise an immediate error so typos never fail silently.

| Config Key | Default | Purpose |
| :--- | :--- | :--- |
| `name`, `version`, `description` | Folder name | Project metadata displayed in HTML headers and docs. |
| `lang` | `"en"` | Output language (`"en"` or `"tr"` for full Turkish UI, impact descriptions, and reports). |
| `include` / `extensions` | Whole project | Project-relative folders and extensions to scan (`.py`, `.ts`, `.js`, `.sql`, `.go`, `.java`, `.kt`, `.cs`, `.rs`, `.php`, `.rb`). |
| `exclude_dirs` / `unexclude_dirs` | Standard excludes | Skips `.git`, `node_modules`, `venv`, `dist`, `build`, plus sample/fixture subtrees (`examples`, `fixtures`, `testdata`). Re-include any default with `"unexclude_dirs": ["examples"]`. |
| `respect_gitignore` | `false` | When `true`, honours `.gitignore` rules during file discovery. |
| `modules` | Auto | `{ "id", "title", "desc", "include": [...], "exclude": [...], "rules": [...] }`. In auto mode, subdirectories exceeding `40` files (`max_auto_module_files`) split recursively. |
| `layers` | Auto | Maps modules into `Presentation`, `Application`, `Domain`, `Persistence`, and `Tooling` zones. |
| `forbid_deps` / `allowed_deps` | `{}` | Architectural boundary rules (e.g., `"ui": ["persistence"]`). Pair with `--fail-on-arch-violations` in CI. |
| `schema_files` / `api_prefixes` | `*schema*.sql` | Links SQL `CREATE TABLE` schemas and client-to-server HTTP API bridges. |
| `max_hotspots` | `20` | Unique prioritized Python files embedded in the Flow Map (up to `8` functions per file; `static_findings.md` always lists **every** flag without truncation). |
| `include_tests` / `test_patterns` | `false` | Test files are always indexed in the graph for `tests_for` queries, and hidden from maps/static findings unless `--include-tests` is passed. |

*(Full schema reference: [`docs/reference.md`](reference.md).)*

---

## Stage 3: What Runs Under the Hood? (Scanning & Analysis Engines)

Running `mindmap build` executes five deterministic static engines in sequence:

### 3.1. Multi-Language Static Code-Graph Scanner ([`scanner.py`](../mindmap_design/scanner.py))
- **Python (`.py`, `.pyw`):** Uses stdlib `ast` to extract classes, methods, functions, decorators, `self.attr` type inference, FastAPI/Flask/Django routes (`@app.post(...)`), imports, and call sites with exact line spans.
- **JavaScript / TypeScript (`.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`):** Tracks brace/paren scope depth to extract classes, functions, Express routes, `tsconfig.json` path aliases, and literal `fetch`/`axios` API calls.
- **Other Languages & SQL:** Maps symbols and imports for Go, Java, Kotlin, C#, Rust, PHP, and Ruby, and extracts SQL `CREATE TABLE` DDL blocks plus cross-module `shared_table` bridges.
- **Incremental Caching (`--cache`):** Every build writes `code_graph.json`. With `--cache`, `scan_cache.json` reuses unchanged files in milliseconds via `mtime_ns + size` and `git-blob` content hashes; cold scans with `2,000+` uncached files automatically scale across CPU cores via `ProcessPoolExecutor`.

### 3.2. Call-Resolution Precision (`callers_by_id`)
Every symbol receives a unique `<file>::<Class.method>` ID so methods sharing a common name (`OrderRepo.save` vs `Cache.save`) stay isolated across three confidence levels:
- **`exact`:** Target proven via import binding, local/attribute type inference, or `self`/`cls`.
- **`name-only`:** Receiver type unknown statically, matched to a non-ambiguous project symbol name.
- **`ambiguous`:** Unknown receiver calling a name shared with Python built-in container/file types (`x.get()`, `x.update()`), hidden from callers to prevent false-positive noise.

### 3.3. Python Control-Flow (CFG), Loop & Bottleneck Engine ([`flow.py`](../mindmap_design/flow.py), [`complexity.py`](../mindmap_design/complexity.py))
Builds Visustin-style control-flow graphs for Python functions and separates signals into **two distinct categories**:

#### A) Bug-Risk Candidates (`bug_risk` — 7 Flags)
Every flag carries both its technical code and a plain-language **process consequence (`human_impact`)**:

| Flag Code | Plain-Language Consequence | AST Triage Detail |
| :--- | :--- | :--- |
| `UNREACHABLE_CODE` | This step sits after an exit (`return`/`raise`/`break`) and never executes in actual runs. | Confirmed dead branch (`error` severity). |
| `INFINITE_LOOP_RISK` | Loop has no visible exit condition and may freeze the process. | Recognizes exits inside `except` / `match` and `yield` generators. |
| `ONE_ITERATION_LOOP` | This loop exits on its very first item and never checks the remaining items. | Verifies zero `loop_back` CFG edges (including `continue`); exempts `yield` generators, `while False:`, and 1-statement `for k, v in d.items(): return k, v` peeks. |
| `FINALLY_OVERRIDES_EXIT` | Cleanup (`finally`) block overrides the outcome and silently discards active errors. | Records exact `try_line..try_end_line` span. |
| `SWALLOWED_EXCEPTION` | If an error occurs here, execution does not stop — it hides the failure and continues. | Classified via AST body inspection into **`high`** (broad `Exception` + DB/I/O write or state mutation), **`medium`**, or **`low`** (narrow cleanup like `close()`/`int()`); isolates nested `try` blocks. |
| `INCONSISTENT_RETURN` | Some conditions return data while others silently fall through empty (`None`). | Compares explicit value returns against implicit fallthroughs. |
| `MUTABLE_DEFAULT_ARG` | Default collection (`[]`, `{}`) is shared across calls and may leak state between operations. | Checks positional and keyword-only defaults. |

#### B) Maintainability Signals, Quadratic Loop Bottlenecks & Pragmatic Refactor Matrix (`CC × Depth × LOC`)
- **`QUADRATIC_LOOP_RISK` (`complexity.py` + 1-hop `code_graph.json` propagation):** Tracks 4-tier collection evidence (`dyn_list`, `const_seq`, `fast_lookup`, `unknown`) and amortized two-pointer `while` loops so sets, dicts, deques, fixed literal lists, and sliding windows produce zero noise. Flags proven linear-in-loop traps (`x in dyn_list`, `list.pop(0)` / `insert(0, ...)`, `list.remove/index`, `sorted()` / `.sort()`, and 1-hop cross-file linear helper calls over invariant outer collections) with ready-to-use `trap_kind` and `hint` fields (`deque.popleft()`, companion `set`) without inflating `bug_risk` audit coverage or the structural refactor matrix.
- **`HIGH_COMPLEXITY` (`CC >= 10`) and `DEEP_NESTING` (`Depth >= 4`):** Maintainability signals deduplicated per function and grouped into **3 pragmatic tiers** so working flat code is never drowned in refactor noise:
1. 🔴 **Deep Monoliths (`monolith` — `350+` LOC with high `CC × Depth`):** Active structural refactor targets.
2. 🟡 **Compact Dense Logic (`dense` — `< 350` LOC, `CC >= 10` or `Depth >= 4`):** Guard-clause and unit-test candidates.
3. ⚪ **Flat Long Flows (`flat_long` — `170–349` LOC, `Depth <= 3`):** Working sequential validation/form flows intentionally excluded from the active refactor queue.

### 3.4. Structural Graph Diagnostics ([`diagnostics.py`](../mindmap_design/diagnostics.py))
- **Circular Dependencies:** Tarjan SCC detection for both file-level and module-level import cycles.
- **SPOFs & Bridges:** Articulation-point modules and bridge edges whose removal disconnects the architecture.
- **Bottlenecks & Backbone:** Brandes betweenness centrality and Maximum Spanning Tree (`MST`) dependency backbone.
- **Blind Spots:** High-fan-in `hub` files with zero associated tests, plus isolated files.

### 3.5. AST Evidence-Backed 3-Tier Dead-Code Classifier ([`dead_code.py`](../mindmap_design/query/dead_code.py))
Instead of dumping every zero-call symbol into one noisy list, `dead_code` scans workspace ASTs to classify symbols into three proven tiers:
1. **Truly Unreferenced (`unreferenced`):** `0` production calls, `0` callback/dict/`@property` references, and `0` test calls (catches self-recursive dead helpers, dead methods sharing names with live methods on other classes, unused `@property` methods, and dead symbols merely re-exported in `__init__.py`).
2. **Uncalled in Production — Test-Only (`test_only`):** `0` production references, kept alive solely by test files (cites the exact `test_file:line` callers).
3. **Dynamic Reference / Callback / Hook — Live (`dynamic_callbacks`):** Dispatch tables (`HANDLERS = {"x": fn}`), callback arguments (`connect(self.on_save)`, `Depends(fn)`, `set_defaults(func=...)`), accessed `@property` descriptors, framework hooks (`@field_validator`, `@abstractmethod`, `@fixture`, `@pyqtSlot`), called base-class overrides, polymorphic/duck-typed `obj.method()` calls across class hierarchies and mixin hosts, Qt/PySide6 virtual hooks (`paint`, `sizeHint`, `eventFilter`, `rowCount`, `data` …) on classes deriving from external `Q*` bases, registry decorators (`@DatasetRegistry.register(...)`), `getattr` literal/prefix (`f"cmd_{x}"`) dispatches, and `pyproject.toml` `[project.scripts]` entry points — each proven with `file:line` evidence.

**Zero-sampling dead-code review:** page through every candidate with `mindmap_query(kind="dead_code", reviews="reviews.json", unreviewed_only=True, offset=0, limit=100)` (follow `next_offset`), and record verdicts as `DEAD-UNREF-*` / `DEAD-TEST-*` (confirmed) or `DEAD-OK-*` with `verdict: "ok"` (live via `.ui`/config/external import). The Audit Report's Dead Code card then shows **verified (+N unreviewed candidates)** instead of the raw AST total.

---

## Stage 4: Daily Querying, Impact Analysis & the 7 MCP Tools

### 4.1. MCP Tool Routing ([`mcp_server.py`](../mindmap_design/mcp_server.py))

| MCP Tool | Read-Only? | When to Use |
| :--- | :---: | :--- |
| `mindmap_review_context` | Yes | Before reviewing `1..10` symbols: bundles source slice, enclosing class contract (`__init__`), callers, downstream `[HUB]` contracts, `tests_for`, and AST flags (`risk_tier`, `try -> ...`, `trap`, `hint`, `LOC`) in **one call**. |
| `mindmap_query` | Yes | Instant single lookups: `overview`, `callers`, `callees`, `trace` (`1..5` hops), `deps`, `file`, `search` (`sym:`, `doc:`, `route:`, `table:`, `path:`), `tests_for`, `subclasses`, and **`dead_code`**. |
| `mindmap_findings` | Yes | Filter and page through `static_findings.json` without re-parsing AST (`scope`, `flag`, `swallow_risk`, `min_cc`, `min_loc`, `min_depth`, `unreviewed_only`, `offset`, `limit`) + live **audit `coverage` ledger**. |
| `mindmap_flow` | Yes | Single-file Python CFG and static flag summary without running a project build first. |
| `mindmap_diff` | Yes | Maps `git diff` hunks to changed symbols, callers, affected tests, `--declared` scope drift, **orphaned symbols in changed files (`orphaned_symbols`)**, and **1–2 hop upstream exception-swallowing hazards (`side_effect_warnings`)**. |
| `mindmap_audit` | Yes | Structural graph health audit (SPOFs, bridges, bottlenecks, cycles, untested hubs, and `reviews.json` ghost nodes). |
| `mindmap_build` | No (Writes output) | Generates/refreshes the HTML Studio, `docs/`, `static_findings.{md,json}`, `code_graph.json`, and `audit_report.md` (`no_html=true` for sub-second headless graph refresh). |

### 4.2. Essential CLI Commands

```bash
# 1. Full build (HTML Studio + 4-file module docs + incremental cache; add --lang tr for Turkish)
mindmap build . -o mindmap-out --docs --cache

# 2. Scoped slice for one module or glob on large repositories
mindmap build . -o mindmap-out --scope services --cache

# 3. Pre-edit blast radius, tests, and 3-tier dead-code classification
mindmap query callers OrderService.save -g mindmap-out/code_graph.json
mindmap query tests_for OrderService.save -g mindmap-out/code_graph.json
mindmap query dead_code [dir_or_module] -p .
mindmap query dead_code -p . --reviews mindmap-out/reviews --unreviewed-only --offset 0 --limit 100

# 4. Standalone Visustin control-flow HTML for one Python file
mindmap flow services/assign.py -o assign_flow.html

# 5. Post-edit fast headless refresh + side-effect shadow & orphan check
mindmap build . -o mindmap-out --cache --no-html
mindmap diff . --base HEAD --declared "OrderService.save"

# 6. Snapshot regression gate for cycles and complexity in CI
mindmap diff-arch before-out mindmap-out --fail-on-regression
```

---

## Stage 5: Living AI Review Loop (`reviews.json`, Transparency & `--plan`)

`mindmap-design` strictly separates unverified **static candidates** from code-verified **review verdicts**. *(Copy-paste prompts: [`docs/prompts.md`](prompts.md); verdict contract: [`skills/mindmap-design/references/review-contract.md`](../skills/mindmap-design/references/review-contract.md).)*

1. **Step 1 — Zero-Token Scan:** `mindmap build` writes every static candidate into `static_findings.json`. *(This step does not create `reviews.json`.)*
2. **Step 2 — Zero-Sampling Inspection & Translation:** Your AI agent pages through `mindmap_findings(unreviewed_only=True, offset=0, limit=50)` (starting with `swallow_risk="high"`), reads actual lines via `mindmap_review_context`, and records current code behavior in `reviews.json` (or `reviews/*.json`):
   - `"bug"` (🔴 Critical) and `"risk"` (🟡 Medium): Require a verbatim `"before"` snippet matching real source lines.
   - `"ok"` (✅ Verified Intentional / Safe): Static analysis flagged the line, and reading the source confirmed current behavior is intentional and safe today.
   - `"info"` (🟢 Low / Note) or `"kind": "gap"` (Missing scenario / ghost node).
   - When one function has multiple flags, pin `"flag": "SWALLOWED_EXCEPTION"` and `"line"` (or `"occurrence": 1`) for collision-free matching.
3. **Step 3 — Strict Grounding, Coverage Ledger & Topological Plan:**

```bash
mindmap build . -o mindmap-out --docs --cache \
  --reviews reviews.json --strict-reviews \
  --report mindmap-out/audit_report.md --plan
```

- **`--strict-reviews`:** Verifies every entry's file, line, symbol target, and verbatim `before` block against live source code, exiting `1` on ungrounded citations or `depends_on` cycles.
- **Audit Transparency & Coverage Ledger:** If `40` of `300` bug-risk candidates were inspected, the system never claims a clean bill of health — both the HTML topbar and `audit_report.md` report **`40 of 300 (13.3%) explained — 260 candidate(s) not yet opened/explained by AI`** broken down per flag.
- **`--plan` Topological Remediation & Side-Effect Shadows ([`remediation.py`](../mindmap_design/remediation.py)):**
  - Orders fixes topologically across **Wave 1: Core `HUB`s -> Wave 2: `SERVICE`s -> Wave 3: `LEAF` / UI** so core contracts stabilize before callers.
  - **Post-Fix Side-Effect Shadow Check:** Cross-checks planned targets (and `mindmap diff` changed symbols) against upstream callers containing `SWALLOWED_EXCEPTION` or `FINALLY_OVERRIDES_EXIT` — flagging **`[STALE OK — re-verify]`** even on previously `"ok"` callers so newly raised errors are never silently swallowed upstream.

---

## Stage 6: Final Outputs (`mindmap-out/` Contents & Reading Guide)

| Output File | Format | Contents & Role |
| :--- | :--- | :--- |
| **`index.html`** | Interactive HTML Studio | **Primary output.** Unifies `1 · 🏗️ Architecture Map`, `2 · 🔀 Flow Map`, and `3 · 📋 Audit Report` into a single offline file (`STUDIO_DATA` + `postMessage`). |
| `architecture.html` | Standalone HTML | Standalone `1 · 🏗️ Architecture Map` view. |
| `mindmap.html` / `mindmap.md` | Opt-in HTML & Outline | Background `🧠 Mind Map` HTML and editable Markdown outline, generated on codebase builds only when `--mindmap` is passed (or via `mindmap render` / `mindmap merge`). |
| `code_graph.json` | Machine Graph | Files, symbols, `callers_by_id`, SQL tables, routes, and dependency edges read by `query`, `diff`, and `audit`. |
| `scan_cache.json` | Incremental Cache | Written with `--cache` for sub-second incremental rebuilds. |
| `static_findings.md` | Markdown Table | Agent-readable table of **every** unverified bug-risk candidate, the `CC × Depth × LOC` Refactor Matrix, import cycles, and architectural rule violations. |
| `static_findings.json` | Machine Index | Freshness-stamped (`file_stamps`) finding index powering `mindmap_findings`. |
| **`audit_report.md` / `.html`** | Audit Report | Written with `--report` or `mindmap report` (`.md` for AI agents/git, `.html` for standalone interactive viewing): Summary + **Audit Transparency Ledger** + **`--plan` Topological Fix Plan & Side-Effect Shadows** + Before/After Fixes + Verified Intentional (`ok`) + Pragmatic Refactor Matrix. |
| `docs/README.md` & `docs/modules/<id>/` | Module Docs | Written with `--docs`: 4 files per module — `README.md` (**hand-edited notes preserved across rebuilds**), `files.md`, `graph.md` (callers), and `schema.md` (`CREATE TABLE` DDL). |
| `scopes/<slug>/` | Scoped Slice | Written with `--scope`: scoped HTML and reports without overwriting the root `code_graph.json`. |

### Inside the `index.html` 3-Tab Visual Studio

1. **Studio Topbar:**
   - `1` Architecture Map · `2` Flow Map · `3` Audit Report tabs (press keys `1`, `2`, `3` to switch views; non-Python projects show `1` Architecture Map · `2` Audit Report).
   - **`🔍 Explained / Total (X%)` Coverage Pill:** Appears when `--reviews` is embedded; highlights partial audits in amber and clicks straight through to `3 · 📋 Audit Report` filtered to unexplained candidates. (When `--reviews` is not embedded yet, a 3-step review workflow banner is shown.)
   - `🌓` synchronized Dark/Light theme toggle and `?` Quick Studio Guide.

2. **Tab 1 — `🏗️ Architecture Map` (Meso / Process-Flow View):**
   - Layered module cards (collapsible top-folder clusters above `80` modules, `Ctrl+K` search across modules and secondary files), dependency arrows, and cross-stack bridges (shared SQL tables and HTTP API calls).
   - **`▶️ Flow:` Current Execution Scenarios:** Traces real end-to-end execution chains (`Entry Route/CLI -> Service -> Repository / SQL Table`) directly from current code. Each step explains what happens, which tables are touched, any exception-swallowing or monolith signals, clickable `❓` unexplained badges, and an **`🔀 Open Step in Flow`** button that jumps straight to that function's flowchart.
   - **`🐞 Fix Order` Tour (with `--plan`):** Walks open findings in topological remediation order.
   - **`Diagnostics Mode` & `Overlays`:** Highlights SPOFs (`!`), bottlenecks (`⚡`), MST backbone edges, and untested hubs directly on the canvas.

3. **Tab 2 — `🔀 Flow Map` (Micro View — 3-Pane Explorer):**
   - **Left Pane (`E` key):** `Core -> UI` (`HUB / SERVICE / LEAF`) prioritized file queue and `Flagged | All` function outline (functions verified `"ok"` dequeue automatically).
   - **Center Pane:** Visustin control-flow flowchart (`START`, `True/False` decision diamonds, loops, `try/except`, red `DEAD` blocks), topped by a **`📌 Triggered by` callers banner** and metric pills (`CC`, `Depth`, `LOC`, `AI` verdicts).
   - **Right Pane (`P` key):** Synchronized source code (click any CFG node to highlight its lines, or click any line/flag to focus its CFG node), AI review cards, and per-flag **`High Risk`**, **`✓ Explained` / `? Unexplained`** tags plus **plain-language consequence descriptions**.
   - **`📊 CC×Depth Matrix` Modal:** Quick-access scatter plot and audit coverage ledger modal.

4. **Tab 3 — `📋 Audit Report` (Human-Centric Transparency & Remediation Dashboard):**
   - **Two-Stage Smart View:** Even before `reviews.json` exists, displays initial static triage (`0 / N` explained), the interactive `CC × Depth × LOC` SVG scatter plot, cycles/rule violations, and a one-click **Copy AI Review Prompt** button; once `--reviews` is embedded, renders the complete verified audit dashboard.
   - **KPI Cards, Section Filters & `Ctrl+K` Search:** Click `🔴 Critical Bugs`, `🟡 Medium Risks`, `✅ Verified Safe (ok)`, `❓ Unexplained Candidates`, or `🧱 Deep Monoliths (350+ LOC)` to filter sections instantaneously.
   - **One-Click Cross-Tab Drill-Down:** Click any finding card, upstream side-effect shadow (`⚠️ Stale ok`), topological remediation step, or refactor row to jump directly into **`2 · Flow Map`** on that exact function or **`1 · Architecture Map`** on that module drawer.

> [!TIP]
> **How Different Roles Use the Output**
> - **Domain / field experts (non-coders):** Open `index.html` → **`1 · Architecture Map`** → click **`▶️ Flow:`** to compare live execution chains and touched tables against real-world business operations, then open **`3 · Audit Report`** to inspect verified risks, remaining unexplained blind spots, and plain-language business consequences without reading raw Markdown files.
> - **Developers & AI agents:** Run `mindmap_query(callers / tests_for)` before editing, `mindmap_findings` + `mindmap_review_context` → `reviews.json` → `mindmap build --strict-reviews --plan` during audits, and `mindmap_diff` (upstream side-effect shadows + orphaned symbols) + `mindmap_query(dead_code)` after edits.

---

## 3 Common Pitfalls

1. **Passing `--reviews reviews.json` on the very first run:**
   `error: Reviews path not found: reviews.json` means AI review verdicts haven't been written yet. Run `mindmap build` without `--reviews` first, have your AI agent inspect candidates and write `reviews.json`, then rebuild with `--reviews`.
2. **Treating `static_findings.md` rows as confirmed bugs:**
   `SWALLOWED_EXCEPTION` or `INCONSISTENT_RETURN` can be intentional fallbacks. Inspect real lines via `mindmap_review_context` and record intentional patterns as `"ok"` so the unexplained counter drops to zero honestly.
3. **Skipping `--cache`, `--no-html`, or `--scope` on large repositories:**
   Use `--cache` for incremental rebuilds, `--no-html` for sub-second `code_graph.json` / `docs/` refreshes, and `--scope <module>` when focusing on a single subsystem.
