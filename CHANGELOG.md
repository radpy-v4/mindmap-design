# Changelog

All notable changes to this project will be documented in this file.

## [2.7.3] - 2027-01-01

### Added

- **Premature one-iteration loop bug detection (`ONE_ITERATION_LOOP` in `flow.py`):** `_CFGBuilder` flags `for` / `async for` / `while` loops whose body has zero `loop_back` edges (including `continue`), excluding `yield` generators, `while False:`, and idiomatic single-statement first-item extractors (`for k, v in d.items(): return k, v`), with plain-language EN/TR `human_impact` labels.
- **Conservative quadratic-loop & 1-hop cross-file bottleneck analyzer (`QUADRATIC_LOOP_RISK` in `complexity.py`, `flow.py`, `query/review.py`):** Tracks 4-tier collection evidence (`dyn_list`, `const_seq`, `fast_lookup`, `unknown`) and amortized two-pointer `while` loops to detect proven linear-in-loop operations (`x in dyn_list`, `list.pop(0)` / `insert(0, ...)`, `list.remove/index`, `sorted()` / `.sort()`) plus 1-hop `code_graph.json` cross-file linear helper calls on invariant outer collections. Classified under `maintainability` so audit `bug_risk` coverage and the `CC × Depth × LOC` refactor matrix are never inflated, while `mindmap_review_context` and `mindmap_findings` deliver ready-to-use `[trap=..., hint=...]` fix guidance with zero extra agent commands.

### Changed

- **Static findings cache schema (`docs.py`, `mcp_server.py`, HTML templates, `review-contract.md`):** Bumped `FINDINGS_SCHEMA_VERSION` to `2` so cached `static_findings.json` files auto-refresh once, extended `mindmap_findings` `flag` enum, wired plain-language EN/TR consequences in `flow_template.html` / `report_template.html`, and updated review triage contracts.

## [2.7.2] - 2026-12-30

### Added

- **Docs-first navigation rule (`AGENTS.md`, `skills/mindmap-design/SKILL.md`):** Instructs AI agents to read `mindmap-out/docs/README.md` → `modules/<id>/{README,files,graph,schema}.md` and run `mindmap query` before reading targeted source slices instead of blind repo-wide `grep`/full-file reads.
- **Freshness snapshot stamp in generated docs (`docs.py`):** Prepends UTC timestamp, short git commit SHA, file count, and symbol count to `docs/README.md` with the incremental refresh command.
- **Auto-refreshing cached graph & docs (`query/_base.py`):** When `code_graph.json` is stale relative to source files on disk and `scan_cache.json` exists, `load_graph_data` incrementally re-scans, updates `code_graph.json` / `scan_cache.json`, and refreshes `docs/` (preserving existing Turkish docs language when no config overrides it); uncached graphs continue returning `_stale: True`.

### Changed

- **Refreshed real-world MCP benchmarks (`README.md`, `README.tr.md`):** Updated the benchmark table with measured full-file and targeted-slice baselines on an active 1,073-file, 10,609-symbol (25-module) Python + TypeScript codebase.

## [2.7.1] - 2026-12-29

### Added

- **Paged & review-aware dead-code queries (`query/dead_code.py`, `query/dispatch.py`, `cli.py`, `mcp_server.py`):** `mindmap query dead_code` / `mindmap_query(kind="dead_code")` accept `offset`, `reviews`, `unreviewed_only` (and `lang` on MCP), return `next_offset`, and add `summary.verified` / `dismissed_ok` / `unreviewed` so agents can audit every candidate instead of the first page only. Dead-code reviews are recognised by `DEAD-UNREF-*` / `DEAD-TEST-*` / `DEAD-OK-*` codes, `kind: "dead_code_*"`, or `flag: DEAD_CODE|UNREFERENCED|TEST_ONLY`; `verdict: "ok"` dismisses a candidate. The CLI rejects these flags on other query kinds.

### Fixed

- **Polymorphic / duck-typed calls no longer reported as dead (`query/dead_code.py`):** unresolved `obj.method(...)` calls now keep same-named methods alive across multi-class interfaces (class hierarchies, mixin hosts, typed locals via `scanner._extract_type_name` / `_infer_value_type`); JS/TS call sites only credit JS/TS methods. Known limit (documented `shortcut:`): an untyped receiver keeps every same-named project method alive.
- **Qt / PySide6 virtual hooks and registry decorators (`query/dead_code.py`):** methods such as `paint`, `sizeHint`, `eventFilter`, `closeEvent`, `rowCount`, `data` on classes deriving (directly or transitively) from external `Q*` bases, and classes/functions decorated with `@register` / `@*.register(...)`, are classified as `dynamic_callbacks`. Project classes named like Qt (`QRCodeService`) do not grant this immunity.
- **Misleading Dead Code KPI (`assets/report_template.html`, `cli.py`):** the Audit Report card now shows **verified dead code (+N unreviewed candidates)** instead of the raw AST total, adds an `Unreviewed` filter pill, ignores non-dead-code `ok` reviews when matching candidates, and the HTML report embeds the full uncapped `unreferenced` / `test_only` lists. `mindmap report x.html` auto-discovers a sibling `code_graph.json` so standalone and Studio reports agree, and omits raw candidates when the project root cannot be resolved.
- **Token benchmark review target (`benchmarks/token_bench.py`, `benchmarks/results_*.json`, `README.{md,tr.md}`):** the deep-review task now skips nested closures (e.g. `Cls.method.visit`) that are not graph symbols and made `mindmap_review_context` return "not found" (12 tokens); benchmarks were re-run on v2.7.1 and README savings figures refreshed against targeted line-slice reading.

## [2.7.0] - 2026-12-29

### Added

- **Interactive offline HTML Audit & Transparency Report (`assets/report_template.html`, `render.py`, `docs.py`, `cli.py`):** replaced the default Mind Map tab in `index.html` with **`3 · 📋 Audit Report` (`📋 Denetim Raporu`)** — a two-stage interactive dashboard showing initial static triage (`0/N` coverage), high-risk unexplained candidates, the `CC × Depth × LOC` SVG scatter plot, and one-click AI review prompt copy even before `reviews.json` exists, and rendering KPI cards, section filters, `Ctrl+K` search, Before/After verified fixes, topological fix waves, upstream side-effect shadows (`⚠️ Stale ok`), and one-click drill-down into Flow Map & Architecture Map once `--reviews` is provided. `mindmap report -o report.html` and `mindmap build --report report.html` also emit standalone offline HTML reports while `.md` reports remain intact for AI agents.
- **Audit Transparency Coverage Ledger & plain-language consequences (`docs.py`, `flow.py`, `remediation.py`, `mcp_server.py`):** added `compute_audit_coverage` (`explained / bug_risk_total`, per-flag breakdown, topbar coverage pill), AST-derived `SWALLOWED_EXCEPTION` `risk_tier` (`high` / `medium` / `low`) + `wrapped_calls`, plain-language `human_impact` descriptions (EN/TR), collision-free multi-flag review matching via optional `flag` and `occurrence` fields, and `mindmap_findings` pagination/filters (`offset`, `next_offset`, `swallow_risk`, `min_loc`, `min_depth`, live `coverage`).
- **Live code execution-flow tours & pragmatic `CC × Depth × LOC` Refactor Matrix (`autospec.py`, `archmap_template.html`, `flow.py`, `flow_template.html`):** Architecture Map automatically traces current execution scenarios (`▶️ Flow:` / `▶️ Mevcut Akış`: `Entry Route/CLI -> Service -> Repository / SQL Table`) with touched tables, risk badges, and one-click Flow drill-down; static maintainability analysis deduplicates per-function metrics into three tiers (`monolith` `350+` LOC, `dense` `< 350` LOC, and `flat_long` `170–349` LOC with `depth <= 3` excluded from active refactor churn) with an interactive SVG scatter plot.
- **Post-fix upstream side-effect shadow detection (`remediation.py`, `query/diff.py`):** `build_remediation_plan` (`side_effect_shadows`) and `mindmap diff` / `mindmap_diff` (`side_effect_warnings`) detect 1–2 hop upstream callers wrapping modified or planned symbols inside `SWALLOWED_EXCEPTION` or `FINALLY_OVERRIDES_EXIT` blocks — flagging `[STALE OK — re-verify]` even when the upstream caller was previously marked `"ok"`.
- **AST evidence-backed 3-tier dead-code classifier (`query/dead_code.py`, `mindmap query dead_code`, `mindmap_query`, `mindmap diff`):** classifies zero-call symbols across workspace Python ASTs into `unreferenced` (0 prod calls, 0 dynamic/callback refs, 0 test calls — catching self-recursive dead functions, unused `@property` methods, and `__init__.py`-only re-exports), `test_only` (citing exact `test_file:line` callers), and `dynamic_callbacks` (dispatch tables, callback args, accessed `@property` descriptors, framework decorators, called base overrides, `getattr` literal/prefix patterns, and `pyproject.toml` `[project.scripts]` entry points with `file:line` proof). `mindmap diff` / `mindmap_diff` also surfaces `orphaned_symbols` in changed files.

### Changed

- **Default 3-tab Studio, full 3-way navigation & opt-in `--mindmap` (`cli.py`, `unified_template.html`, `archmap_template.html`, `flow_template.html`, `report_template.html`, `modules.py`):** `mindmap build` now opens on `1 · 🏗️ Architecture Map`, followed by `2 · 🔀 Flow Map` and `3 · 📋 Audit Report`, with bidirectional contextual drill-downs across all 3 tabs (module-scoped report filtering from Architecture, exact line/CFG node focus from Report & Architecture into Flow, clickable upstream callers & Report jumps from Flow, and a topbar `↩ Back` / `Alt+Left` history button), and skips generating `mindmap.html` / `mindmap.md` unless `--mindmap` is passed (or `outline_markdown` is configured). Honored explicit `modules[].layer` assignments in `detect_layer()` and enhanced Architecture Map `Ctrl+K` search to match and auto-focus secondary module files (`node.files`).
- **Self-hosted live demo & refreshed visuals (`examples/self-demo/`, `.github/workflows/pages.yml`, `docs/images/*`, `README.{md,tr.md}`):** replaced the toy `examples/sample-shop-out/` showcase and GitHub Pages root demo with `mindmap-design` mapping and auditing itself (`examples/self-demo/`), and refreshed `architecture.png`, `flow.png`, `report.png`, and `demo.gif`.
- **End-to-end bilingual workflow guides (`docs/workflow.md`, `docs/workflow.tr.md`):** rewritten from installation through architecture internals, MCP routing, zero-sampling review loop, 3-tier dead-code auditing, and Studio output reading guide.

### Removed

- **Legacy test-only helper wrappers (`flow.py`, `query/relations.py`, `query/__init__.py`):** removed unused `analyze_project_hotspots`, `format_callers`, and `format_deps` wrappers identified by `mindmap query dead_code`.

## [2.6.2] - 2026-12-28

### Added

- **Studio `postMessage` data bootstrap (`render.py`, `unified_template.html`, `*_template.html`):** `index.html` now embeds a single `<script type="application/json" id="studioData">` payload and initializes child view iframes lazily via `studio:init` `postMessage`, eliminating double-JSON-escaping and 3x `reviews` duplication (`<= 2.0 MB` on 1,020 synthetic files).
- **Large-repo visual clustering & parallel cold scan (`archmap_template.html`, `scanner.py`):** Architecture Map automatically collapses top-directory module groups (`>= 2` nodes) when a project has `> 80` modules (expanding on click or node selection), and `CodeGraph.scan()` uses `ProcessPoolExecutor` for cold parsing when `>= 2,000` uncached files are scanned (with sequential fallback on restricted environments).
- **CI coverage gate (`.github/workflows/python.yml`):** added a CI-only `coverage` job (`--fail-under=70`) while preserving zero runtime dependencies.
- **Studio empty-state banner & clean test `stdout` (`tests/`):** added `test_browser_smoke.py` coverage for `#studioReviewBanner` when `--reviews` is omitted and captured CLI/benchmark `stdout` across test suites with `redirect_stdout`.

### Changed

- **Leaner `code_graph.json` (`scanner.py`):** bumped `CACHE_VERSION` to `12` and moved query-unused `import_lines` and `called` maps from `code_graph.json` into `scan_cache.json`.

## [2.6.1] - 2026-12-28

### Fixed

- **Scope-drift & diff path completeness (`query/diff.py`):** `mindmap diff` and `mindmap_diff` now collect all changed paths from `git diff --name-status` and `git ls-files --others --exclude-standard` before symbol mapping, capturing deleted in-graph files (`deleted_files` / `undeclared_files`), untracked new files, and non-graph files such as workflow YAMLs and configs in separate `non_graph_files` and `undeclared_non_graph_files` buckets.

## [2.6.0] - 2026-12-27

### Added

- **Target declaration & drift check (`SKILL.md`, `query/diff.py`, `benchmarks/token_bench.py`):** added target declaration/discovery/verify guidance, `mindmap diff --declared` / `mindmap_diff(declared=...)` scope drift check with hub-caller guard, and unknown-target discovery + drift-detection benchmarks.
- **Query intelligence & review context (`scanner.py`, `query/`):** added `did_you_mean` suggestions without silent substring fallback (`callers`/`callees`/`trace`/`tests_for`), `fan_in` ranking in `query search`, decorator/JSDoc-aware source slicing + `parent_contract` in `mindmap_review_context`, deterministic `graph_digest`, 1-hop barrel `tests_for` tracking, and `mindmap query --lang`.
- **Self-architecture & resilience (`mindmap.config.json`, `cli.py`, `mcp_server.py`, `modules.py`):** aligned `diff-arch` subpackage module cycle detection with `build`/`audit`, extracted `BuildResult` removing CLI regex parsing from MCP, suppressed `SyntaxWarning` during Python AST parsing, printed `unparsed` file names, capped `flat_mega_warnings` (skipping `migrations`/`icons`), added sub-repository detection note, and compacted embedded HTML JSON.

## [2.5.4] - 2026-12-25

### Added

- **MCP `initialize.instructions` & `2025-11-25` protocol negotiation (`mcp_server.py`):** published `SERVER_INSTRUCTIONS` describing inter-tool routing across all 7 MCP tools and added `"2025-11-25"` to `SUPPORTED_PROTOCOL_VERSIONS`.
- **Complete `outputSchema` property descriptions (`mcp_server.py`):** documented all 49 `outputSchema.properties` fields across the 7 MCP tools while keeping the serialized `TOOLS` payload within the 12,000-character (`< 3k`-token) budget and every `inputSchema` flat and `< 5KB`.
- **CodeQL & Dependabot pip security automation (`.github/workflows/codeql.yml`, `.github/dependabot.yml`):** added automated Python + GitHub Actions CodeQL code scanning and `pip` Dependabot ecosystem updates.

### Changed

- **MCP tool routing descriptions & `mindmap_findings.lang` default (`mcp_server.py`):** added explicit sibling-tool routing guidance and `mindmap_build` artifact overwrite / `README.md` preservation disclosure, removed redundant `"Read-only"` prose prefixes, and added `"default": "en"` to `mindmap_findings`'s `lang` input property.

## [2.5.3] - 2026-12-24

### Added

- **Studio quick-help & clickable view shortcuts (`unified_template.html`):** added localized tab tooltips, a `?` quick-guide/legend popover (`#btnStudioHelp`), clickable `1` / `2` / `3` shortcut pills, cold-start cross-tab `studio:drill` buffering, and an explanatory banner when opening files outside Flow Map's embedded Top-20 Python queue.
- **Mind Map semantic review rollup & legend (`mindmap_template.html`, `outline.py`):** replaced red/coral collapsed-node styling with neutral `+N files` / `+N` pills and `★` hub highlights, added bottom-up deduplicated `🔴` / `🟡` AI `bug`/`risk` indicators on nodes and ancestors with a collapsible `#mindmapLegend`, prioritized `reviews.json`-targeted symbols so `max_symbols_per_file` never drops them (`… (+N more)` indicator), added `"No matches"` search feedback, and auto-expanded `AI Review Verdicts` in the drawer.
- **Architecture Map compact overlays, card tour controls & module disambiguation (`archmap_template.html`, `autospec.py`, `modules.py`):** added plain-language jargon tooltips, toggleable edge/badge Color Legend, `Depends on` vs `Used by` grouping, bridge hover tooltips/labels, an `Overlays ▾` menu preventing `1366x768` toolbar overflow, inline `Prev/Next/Play/Close` + clickable finding titles on Guided Tour cards, dynamic zoom percentage readout, higher Light-Mode edge contrast, and automatic parent-path disambiguation for duplicate `auto_modules()` titles (e.g. `Open Webui / Utils` vs `Src / Lib / Utils`).
- **Flow Map adaptive breadcrumb, `Flagged | All` outline filter & smooth CFG focus-on-click (`flow_template.html`, `flow.py`, `remediation.py`):** replaced the redundant top `<select>` dropdown with a `file › function Lline` breadcrumb while Explorer is open (auto-revealing the dropdown when Explorer is collapsed or in single-file mode), added a `Flagged | All` (`Uyarılı | Tümü`) function outline toggle, and added smooth zoom/pan camera focus + pulse highlight onto the target CFG node when clicking static signal cards, AI review cards, `Flags`, or source code lines.

### Fixed

- **Flow Map & Diagnostics layout clipping (`flow_template.html`, `archmap_template.html`):** moved Flow metric cards into a dedicated header bar above `#flowStage` so `START` is unobstructed, auto-fitted CFGs to the center pane width (`refitFlow()`), omitted unreachable `END` nodes on all-return functions, routed `if`-without-`else` `False` bypass lines laterally around `True` blocks, refitted Architecture Map between Diagnostics side panels with 1 default overlay, and routed file-level Diagnostics clicks (`Untested Hub`) directly to the target file.
- **Role badge calibration, queue layout & `--lang tr` localization:** calibrated `classify_file_role` (`HUB / SERVICE / LEAF`) with entry-point (`in_deg == 0` → `leaf`) and relative `p80` thresholds, prioritized flagged/buggy files within `Core→UI` fix order, separated `#aiReviewsStrip` from static signals, pinned `⚠` / `🐞` counts against path truncation, removed CSS `text-transform: uppercase` Turkish dotted-`İ` traps (`TOOLİNG` / `VERİFİED`), translated remaining English UI strings in `--lang tr`, and refreshed `examples/sample-shop-out/`, `examples/open-webui-demo/`, and `docs/images/*`.

## [2.5.2] - 2026-12-23

### Fixed

- **Python 3.9 compatibility:** the `_AddMatchFn` runtime type alias in `mindmap_design/query/search.py` used PEP 604 `X | None`, which is evaluated at import time (not covered by `from __future__ import annotations`) and made `import mindmap_design` fail on Python 3.9 with `TypeError: unsupported operand type(s) for |`. Replaced with `Optional[...]`. 2.5.1 was tagged but not published to PyPI; 2.5.2 is the first published release containing the 2.5.1 changes below.

## [2.5.1] - 2026-12-22

### Fixed

- **Caller precision (roadmap A1):** unresolved Python calls are no longer blindly attributed as `name-only` callers. Calls to builtins (`open`, `len` …) and to non-project modules/types (`json.dumps`, `from os.path import join`, `p = Path(); p.exists()`) are classified as `external`; calls on an unknown receiver whose method name is shared with built-in `dict`/`list`/`str`/`set`/file types (`x.get`, `x.update` …) are counted as `ambiguous` and hidden from caller lists (shown as `+N ambiguous call(s) hidden`, also in MCP `ambiguous_hidden`). On this repository, resolved-call precision rose from **57% → 99% exact** (867 → 14 `name-only`), and `query callers get` no longer reports `dict.get` calls.
- **Better exact resolution:** `ClassName(...).method()` chains and closures that use an outer typed local (`app = App()` + nested `@app.get(...)`) now resolve to `[exact]`.
- **JS/TS bare calls:** the ambiguous-method filter now applies only to qualified calls (`obj.format(`/`obj?.format(`); a project-level `function format()` called as `format(x)` stays a caller.
- **`query callers` grouping:** an empty `callers_by_id` index no longer collapses same-named methods (`A.foo`, `B.foo`) into one bare-name group.
- **Caller truncation priority:** when a symbol's 40-entry caller bucket is full, an `exact` caller now evicts a `name-only` one instead of being dropped.
- **JS/TS calls:** the `async` and `default` keywords (`async (x) =>`, `export default (...)`) are no longer recorded as calls.
- **Refactor (roadmap A8-a):** the regex JS/TS parser moved from the 230-line `CodeGraph._parse_js` (CC 47) into a `_JsFileParser` class (max CC 8) with byte-identical output (verified on a 185-file corpus and 3,000 differential fuzz cases); `CodeGraph.scan` split into `_load_cache` / `_reuse_cached` / `_parse_file` (CC 22 → 5).
- **JS/TS parser limits documented (roadmap A9):** `docs/reference.md` lists 9 known blind spots, each pinned by a `test_known_limit_*` test in `tests/test_js_limits_a9.py`.
- **Custom `layers` declaration order (roadmap A7):** `build_arch_spec` now renders custom `layers` in the exact order declared in `mindmap.config.json` (with unmatched `"other"` last) instead of first-encountered module order or built-in ID precedence.

### Changed

- **Content-hash incremental cache (roadmap A5):** `scan_cache.json` now stores a git-blob SHA-1 per file (`file_blobs`, pure-Python `hashlib`, identical to `git hash-object`). Files whose timestamp changed but whose size and content are identical (git checkout, branch switch, fresh CI clone) are reused instead of re-parsed; `build` reports `(cached: N, M via content hash)`. Older caches without `file_blobs` keep working.
- **`code_graph.json` is always written (roadmap A2):** `mindmap build` writes `code_graph.json` on every run, so `mindmap query` works right after a plain build. `--cache` now only enables incremental re-use via `scan_cache.json`; a build without `--cache` removes any older `scan_cache.json`.
- **Sample / fixture dirs skipped by default (roadmap A3):** `examples`, `example`, `samples`, `fixtures`, `testdata`, `test_data`, `third_party` are excluded below the scanned root (never the root itself) and reported as `Skipped sample/fixture dirs: …`; re-include with `"unexclude_dirs"`. On this repository `audit` drops from 6 SPOFs (5 from `examples/sample-shop`) to 1.
- **MCP mode-specific `allowed_keys` & flat 5KB schema guard (roadmap A6):** MCP validation errors now report `allowed_keys` tailored to each tool and `mindmap_query` `kind` mode (e.g. rejecting `depth` on `kind='callers'` with a `kind='trace'` hint); unit tests enforce `< 5KB` flat `inputSchema` budgets without `oneOf`/`allOf`/`anyOf`.
- **Static signal positioning & hotspot ranking (roadmap A10):** `analyze_python_source` and `analyze_project` now tag findings with `"category"` (`"bug_risk"` vs `"maintainability"`), rank genuine bug-risk candidates ahead of pure `HIGH_COMPLEXITY` / `DEEP_NESTING` functions in Flow Map's top-N selector, and clarify across Flow Map and `README.{md,tr.md}` that static flags are unverified candidates while actual bug confirmation belongs to the AI review layer.
- **`validate_reviews` complexity refactor (roadmap A8-b):** split `validate_reviews` in `render.py` into focused file, snippet, and symbol/route target helpers (cyclomatic complexity reduced below 20 with zero behavioral change).
- **`query/` sub-package & `query_search` prefix handlers (roadmap A8-c):** split the 1,860-line `query.py` into `mindmap_design/query/` (`_base`, `basic`, `diff`, `dispatch`, `overview`, `relations`, `review`, `search`, `traverse`, `__init__` preserving 100% of external imports) and refactored `query_search` (CC 37 → < 10) into a per-prefix handler table.

### Added

- **`mindmap build --no-html` (roadmap A4):** fast refresh that writes only `code_graph.json` (+ docs with `--docs`) and skips HTML rendering and flow analysis.
- `code_graph.json` gains `ambiguous_callers` and `stats.ambiguous_calls` / `stats.external_calls`; `query overview` reports them. Bumped `CACHE_VERSION` to `10` (call encoding changed).
- **New Python AST bug-risk rules (roadmap A10):** `MUTABLE_DEFAULT_ARG` (`[]`, `{}`, `set()`, `list()`, `dict()`, `bytearray()` default parameters) and `FINALLY_OVERRIDES_EXIT` (`return`/`break`/`continue` escaping a `finally` block and silently discarding active exceptions), exposed in `flow`, `static_findings.{md,json}`, and `mindmap_findings`.
- **Reproducible MCP token benchmark (roadmap A11):** added `benchmarks/token_bench.py` comparing full-file discovery, targeted line-slice reading, and live MCP tool calls on any repository (`--repo`) or the deterministic 1,020-file synthetic project, with checked-in raw reports (`benchmarks/results_self.json`, `benchmarks/results_synthetic_1020.json`).
- **Single-branch release hygiene checker (roadmap A12):** added `scripts/release_check.py` verifying `pyproject.toml`/`__init__.py`/`CHANGELOG.md` version parity, clean linear branch state against `<remote>/<branch>`, and duplicate `Release vX.Y.Z` commit protection.
- **Topological remediation planner core & review dependency validation (roadmap B1a core):** added backward-compatible `depends_on` and `phase` fields in `render.py` (`SELF_DEPENDENCY`, `UNKNOWN_DEPENDS_ON`, `DEPENDENCY_CYCLE` checks + directory namespace rewriting), `mindmap_design/remediation.py` (`build_remediation_plan`, `build_remediation_tour`, `format_remediation_plan_markdown`), and `remediation-plan-contract.md`.
- **Relational Remediation Plan CLI/MCP & 3-pane Flow Map (roadmap B1):** wired `mindmap report --plan`, `mindmap build --plan`, and MCP `mindmap_build(plan=True)` to emit deterministic Mermaid `flowchart TD`, Cross-Module Impact Matrix, and Phase/Wave Priority Tables; added optional `"🐞 Remediation Tour"` (`scenario_remediation`) in `architecture.html`; upgraded `flow.py` + `flow_template.html` to a unique file-based Top-N remediation queue (`verdict: "ok"` auto-dequeuing) with a VS Code-style 3-column layout (collapsible File Explorer with `🔴 HUB / 🟡 SERVICE / 🟢 LEAF` badges & `Core→UI` vs `Flags` sort toggle, Flagged Function Outline, CFG canvas, and Hub blast-radius / 1-click upstream Core Dependency jump banner).

## [2.5.0] - 2026-12-21

### Added

- **Review grounding validator (`validate_reviews`, `--strict-reviews`, MCP `strict_reviews`):** verifies `FILE_NOT_FOUND`, `TARGET_NOT_FOUND`, `LINE_OUT_OF_RANGE`, `LINE_OUTSIDE_TARGET`, `BEFORE_NOT_FOUND`, `BEFORE_LINE_MISMATCH`, and `MISSING_BEFORE_SNIPPET`, with `±20`-line auto-snapping via verbatim `"before"` snippets (`LINE_SNAPPED`).
- **Downstream `callees` & `[HUB]` infrastructure contracts in `mindmap_review_context`:** bundles 1-hop callees and up to 5 2-hop `[HUB]` callees (extracting multi-line docstrings and invariants, default `max_source_lines=200`, configurable `40..500`).
- **Open WebUI 605-file live demo:** added `examples/open-webui-demo/` (`open-webui/open-webui@8f8ff29`) with non-security architectural & maintainability review cards, wired into GitHub Pages (`/open-webui/`).
- **Token Efficiency & Benchmarks:** added real-world 1,021-file / 10,473-symbol benchmark tables (MCP + zero-MCP 4-file progressive-disclosure `--docs`) to `README.md` and `README.tr.md`.

### Changed

- **MCP token optimizations (`mcp_server.py`):** tightened the 7-tool `TOOLS` schema (~42% smaller), hard-capped `structuredContent` to `MAX_OUTPUT_CHARS` (`16,000` chars) via `_bound_structured`, and auto-split `max_source_lines` across multi-symbol `mindmap_review_context` calls (`max(40, 240 // N)`).
- **Cache & skill contracts:** bumped `CACHE_VERSION` to `9` and updated `skills/mindmap-design/` + `mindmap_design/assets/skill/` review and delivery contracts.

### Fixed

- **JS/TS scanner (`scanner.py`):** accurate `end_line` tracking with `class_stack`/`func_stack`/`paren_depth`, React inner `useCallback`/`memo`/`forwardRef` indexing, balanced-paren lookahead (up to 45 lines) for large destructured `React.FC` components, and Prettier multi-line Express route indexing (`_JS_ROUTE_OPEN`).
- **HTML review rendering:** added `files` to module nodes (`autospec.py` / `archmap_template.html`) for multi-file drawer matching and enforced strict explicit-target matching in `mindmap_template.html` and `flow_template.html`.
- **MCP & validator guards:** added `_resolve_project` guard rejecting relative `project="."` when `MINDMAP_MCP_ROOT=*` resolves to `Path.home()` or filesystem root, and normalized `str` `project_root` in `validate_reviews`.

## [2.4.2] - 2026-12-19

### Added

- **Official MCP Registry metadata:** added `server.json` manifest (`registry.modelcontextprotocol.io`) and PyPI `mcp-name` ownership marker in `README.md`.

## [2.4.1] - 2026-12-19

### Added

- **Diagnostics Mode dashboard (`architecture.html`):** collapsible left Analysis Modules panel and right Audit Report panel with SVG health gauges (`Acyclic Modules`, `Tested Hub Files`, `Structural Counts`) and clickable verified vs AI hypothesis findings.
- **Architecture Map Node Focus Mode & dense-edge decluttering:** selecting a node highlights 1-hop neighbors plus outgoing (blue) and incoming (green) edges while dimming unrelated nodes/edges (cleared via `Escape`, background click, drawer close, or scenario start); graphs with `>= 40` edges automatically enable `body.dense-edges` decluttering.
- **Cross-file Express `app.use(...)` route prefix propagation:** propagates router mount prefixes across JS/TS modules so cross-stack `api_call` bridges resolve mounted Express sub-routers accurately.
- **Headless Chromium browser smoke tests & CI job:** added `tests/test_browser_smoke.py` and the `browser-smoke` GitHub Actions job in `.github/workflows/python.yml` (keeping `pyproject.toml` zero-dependency).
- **Zero-config multi-archetype tests & Django `tests.py` detection:** added `"tests.py"` to `_TEST_FILE_PATTERNS` in `scanner.py` and added `tests/test_archetypes_zero_config.py` covering FastAPI+React, Django, Flask Blueprint, and data-science/CLI layouts.

### Changed

- **Unified Studio chrome:** consolidated to a single 44px sub-toolbar across Mind Map, Architecture Map, and Flow Map, hid inner `.app-header` bars inside Studio iframes, and unified zoom HUD controls.
- **Refreshed docs, live demos & visuals:** added `3 Core Workflows` / `3 Temel Kullanım Senaryosu` and all 7 MCP tools (`outputSchema`/`structuredContent`) to `README.md` / `README.tr.md`, enriched the 1,000+ file GitHub Pages synthetic demo (`tests/synthetic_fixture.py` + `pages.yml`) with cross-stack bridges and grounded AI reviews, and updated `examples/sample-shop-out/` plus `docs/images/` screenshots and `demo.gif`.

### Fixed

- Fixed `architecture.html` JS runtime errors that broke node rendering and zoom controls.
- Guarded `cfg.include_tests` in `resolve_scope` when `cfg` is `None`.
- Loaded scoped `static_findings.json` in `mindmap audit` and stopped `sym:` search from matching file paths.

## [2.4.0] - 2026-12-19

### Added

- **Change impact analysis (`mindmap diff` & `mindmap_diff`):** maps read-only `git diff --unified=0 <base>` hunks onto `code_graph.json` `[line, end_line]` symbol ranges, returning risk-ranked changed symbols, callers with confidence, affected modules, and `tests_for` test files (`--json`, `--lang en|tr`, experimental `--dead-code-candidates`).
- **MCP `2025-06-18` `outputSchema` & `structuredContent`:** all 7 MCP tools (`mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, `mindmap_audit`) define machine-readable `outputSchema` and return `structuredContent` alongside `content`.
- **Architectural rule checks (`forbid_deps` / `allowed_deps`) & import line numbers:** tracks `import_lines` and `edge_lines` (`CACHE_VERSION` bumped from `4` to `5`, triggering an automatic one-time cache refresh), validates rule target names in `mindmap.config.json`, reports `file:line` violations in `static_findings.md`/`static_findings.json`, and adds `--fail-on-arch-violations` to `mindmap build`.
- **JS/TS `tsconfig.json` alias & barrel re-exports:** parses JSONC `tsconfig.json` / `jsconfig.json` `compilerOptions.baseUrl` and `paths` (ignoring corrupt files safely), and follows `export ... from` barrel re-exports with cycle guards.
- **Cross-stack bridges (`shared_table` & observational `api_call`):** normalizes `APIRouter(prefix=...)` / `Blueprint(url_prefix=...)` / `app.use(...)` routes, matches literal client `fetch`/`axios` calls (and `api_prefixes` config) without emitting false 404 alarms, balances `search table:` results across modules/stacks, attaches matched clients to `search route:`, and adds toggleable dashed bridge layers in `architecture.html`.
- **Structural graph diagnostics (`diagnostics.py`, `mindmap audit` & `mindmap_audit`):** pure-Python iterative Tarjan SPOF (articulation points & bridges), Brandes betweenness centrality (with deterministic module-level fallback above 300 files), Kruskal maximum-weight spanning forest MST backbone, module tree balance, blind spots (`untested_hubs`, `isolated_files`, `swallowed_exception_hotspots`), `verified` vs `ai_hypothesis` evidence separation, and toggleable diagnostic overlays in `architecture.html`.

## [2.3.5] - 2026-12-17

### Changed

- **Direct `MindMapNode` intermediate representation for code mode:** `mindmap build` now constructs the Mind Map tree directly from `CodeGraph` + `modules` via `build_mindmap_tree` instead of round-tripping through Markdown text (`outline` -> `parser`). Nodes carry structural `file`, `line`, `end_line`, `symbol_id`, and `module_id` fields, preserve exact `file:line` even when docstrings exist, and keep `#` / `[` / `]` verbatim in citations. Human-readable `mindmap.md` export and `mindmap render` remain intact.
- **Structural Mind Map -> Architecture/Flow drill-down & review matching:** `mindmap_template.html`, `unified_template.html`, `archmap_template.html`, and `flow_template.html` route drill-downs and symbol review cards using `module_id`, `symbol_id`, `file`, and `[line, end_line]` before falling back to text matching.

## [2.3.4] - 2026-12-17

### Added

- **Circular dependency detection (iterative Tarjan SCC):** `mindmap build` detects deterministic file-level and module-level import cycles across all supported languages and reports them in build output, `docs/README.md`, `static_findings.md`, and `static_findings.json`.
- **Architectural health diff (`mindmap diff-arch`):** compares two `mindmap-out` directories or `code_graph.json` snapshots for file/module edge deltas, newly introduced or resolved SCC cycles, and static bug-risk / `CC >= 10` regressions (`--json`, `--lang en|tr`, `--fail-on-regression`).

## [2.3.3] - 2026-12-17

### Added

- **Modular `--scope <module|glob>` slicing (`mindmap build` & `mindmap_build`):** keeps the full project `code_graph.json` at `<output>/code_graph.json` while writing sliced HTML, docs (with cross-module dependencies preserved), and Flow/static findings into non-overwriting `<output>/scopes/<slug>/` or `<output>/scopes/glob_<slug>_<sha1[:8]>/` folders.
- **Read-only `reviews/` directory merging:** `--reviews` / `load_reviews` now accepts a directory of `*.json` review files, merging entries read-only and namespacing colliding finding codes as `<stem>:<code>`.
- **Collision-free review matching (`flag` & `occurrence`):** `reviews.json` entries support optional `flag` and 1-based `occurrence` fields plus line-level disambiguation so multiple flags of the same type inside one function (e.g. `L54` vs `L60`) match independently.

## [2.3.2] - 2026-12-17

### Added

- **Dict-first query layer & 6 new `mindmap query` / `mindmap_query` kinds:**
  - `search`: searches symbols (`sym:`), docstrings (`doc:`), HTTP routes (`route:`), SQL tables (`table:`), and file paths (`path:`, including `path:line` enclosing symbol resolution).
  - `overview`: compact repository summary (languages, top modules, hub fan-in symbols, entry points, external dependencies excluding Python stdlib, and call-precision `stats`) with optional scope `target`.
  - `callees` (`--depth 1..5`): downstream call traversal inverted from `callers_by_id` and `callers` with cycle guards.
  - `trace` (`--depth 1..5`): cycle-safe upstream caller impact chain reporting `exact` vs `name-only` ratio and capped/truncated nodes.
  - `tests_for`: discovers related test files ranked by `exact` call, `import` edge, `name-only` call, or `naming` fallback.
  - `subclasses`: direct and indirect Python subclass traversal from class `bases`.
- **`mindmap_review_context` MCP tool:** read-only single-call bundler returning source slice (`context_lines`), `callers`, `tests_for`, and static CFG findings (`static_findings.json` when present, else single-file AST flow) for 1–10 symbols.

## [2.3.1] - 2026-12-17

### Added

- **Machine-readable `static_findings.json` & `mindmap_findings` MCP tool:** `mindmap build` now writes `static_findings.json` with `module` slug, `role`, `symbol_id`, and per-file `mtime_ns`/`size` freshness stamps; the new read-only `mindmap_findings` MCP tool filters findings by `scope`, `flag`, `min_cc`, `unreviewed_only`, and `reviews` without re-parsing AST and warns on stale files.
- **MCP `mindmap_build.report` parameter:** exposes `--report` directly on `mindmap_build` (workspace-root confined, requires `reviews`).

### Changed

- **Complexity-prioritized `static_findings.md`:** bug-risk candidates of equal severity are now ordered by descending cyclomatic complexity (`CC`), so high-complexity risks surface before trivial functions.

### Fixed

- **Sibling-module README migration guard:** `write_docs` no longer emits false legacy-README migration notices when numbered sibling modules (e.g. `src_app_services_2`) share a base slug with an active module.

## [2.3.0] - 2026-12-17

### Breaking / Behavior Changes

- **One-time module ID transition (recursive splitting + Unicode/TR slugs):** auto-grouping now recursively splits subdirectories exceeding `max_auto_module_files` (default `40`), merges excess small modules back into common parent directories before falling back to `Miscellaneous`, and normalizes Unicode/Turkish characters (`ç, ğ, ö, ş, ü, İ, ß, æ, œ, ø, ł, đ, þ`) via NFKD transliteration. Hand-edited `docs/modules/<legacy_slug>/README.md` files are automatically migrated with a stderr notice; pin `"id"` in `mindmap.config.json` to keep custom slugs.
- **Test files hidden from maps & static findings by default:** files matching test directories/patterns are tagged `role: "test"` in `code_graph.json` and excluded from default HTML maps and `static_findings.md` unless `--include-tests` / `include_tests: true` is passed.
- **Compact `code_graph.json` & `CACHE_VERSION = 4`:** raw incremental parse state (`file_calls`, `file_idents`, `file_py_meta`) moved to sibling `scan_cache.json`, and `code_graph.json` is written compactly (`separators=(",", ":")`).

### Added

- **Qualified symbol IDs, `end_line` & Python call precision:** symbols carry `<file>::Class.method` IDs and `end_line`; Python AST resolves `self.method()`, `cls.method()`, `from x import y as z` / `import m as alias`, and `__init__` `self.attr` type/instantiation bindings with `confidence: "exact" | "name-only"` in `callers_by_id` and `callers`; `code_graph.json` includes a `stats` reliability block (`exact_calls`, `name_only_calls`, `unresolved_calls`, `unparsed_files`, `truncated_*`).
- **Single-pass `os.scandir` discovery & MCP in-memory graph cache:** eliminates double `stat()` calls per file and avoids re-parsing unchanged `code_graph.json` across consecutive MCP `mindmap_query` calls; explicit `query -g` checks staleness when `-p` is provided.
- **Flexible exclusions:** `unexclude_dirs`, `!dir` syntax in `exclude_dirs`, and opt-in `respect_gitignore: true` in `mindmap.config.json`.
- **Lazy `srcdoc` tab loading in `unified_template.html`:** inactive `Architecture Map` and `Flow Map` iframes load on first tab activation or drill-down.
- **Synthetic 1,000+ file CI scale fixture & tests** (`tests/synthetic_fixture.py`, `tests/test_scale_v230.py`).

### Fixed

- **`flow.py` CFG accuracy (4 fixes):** `finally` blocks are rendered and analyzed even when `try`/`except` branches `return`/`raise`; nested functions/closures are collected as `outer.inner`; `_has_loop_exit` ignores unreachable `if False: break` and statements after `continue`; `sys.exit()` / `os._exit()` are treated as terminal exits rather than `INFINITE_LOOP_RISK` or `INCONSISTENT_RETURN`.

## [2.2.3] - 2026-12-17

### Fixed

- **MCP `mindmap_flow` truncation on real files:** omitted raw `source_lines` from `mindmap_flow` and `mindmap flow --json` (opt-in via `--include-source`), and added progressive CFG compaction in `mindmap_flow` so files larger than 300 lines always return valid JSON with `functions` and `findings` within the 16,000-char MCP cap.
- **Interactive HTML/JS runtime bugs:** fixed `⬇ SVG` `TypeError` in `architecture.html` (`archSvg` -> `mapSvg`), embedded CSS `<style>` rules into standalone SVG exports across all three templates, clipped long card titles in `architecture.html` with hover tooltips and arched non-adjacent same-row edges, fixed `Ctrl+K` `NaN` camera jump on collapsed nodes in `mindmap.html`, preserved pan/zoom when toggling mind map nodes, forwarded `1`/`2`/`3` studio tab shortcuts from focused iframes to `index.html`, and scoped `flow.html` AI review cards to matching functions/lines.
- **Static analyzer false positives (`flow.py`):** stopped flagging explicit `return None` as `INCONSISTENT_RETURN`, kept `if / elif / elif` chains at the same nesting depth (`DEEP_NESTING`), and stopped flagging `except <SpecificError>: continue` as `SWALLOWED_EXCEPTION` (broad `except:` / `except Exception: continue` and `pass` remain flagged).

### Changed

- **Python-first + MCP positioning & general-purpose cleanup:** clarified Python-first AST depth vs. lightweight multi-language mapping in `README.md` / `README.tr.md`, removed trial-project-specific acronyms/examples from `modules.py` and `review-contract.md`, added `.cjs` / `index.jsx` / `index.mjs` resolution and `fnmatchcase` glob matching in `scanner.py`, documented `refresh_readmes` and `--include-source` in `docs/reference.md`, and excluded `examples/` from `ruff check .`.

## [2.2.2] - 2026-12-16

### Added

- **MCP `mindmap_build` `refresh_readmes` option:** exposes `--refresh-readmes` as a boolean parameter (`default: false`) so MCP clients can explicitly regenerate module `README.md` files when desired.

### Changed

- **Sharper `mindmap_build` vs. `mindmap_query` descriptions:** clarified up front that `mindmap_query` runs standalone without requiring a prior `mindmap_build`, while `mindmap_build` is for generating or refreshing HTML/docs artifacts and persisting `code_graph.json`.

## [2.2.1] - 2026-12-16

### Changed

- **MCP Tool Descriptions, Schemas & Annotations:** expanded `mindmap_build`, `mindmap_query`, and `mindmap_flow` descriptions with usage guidelines, read-only vs. file-write behavior, workspace-root confinement, and output truncation details; added a description to `mindmap_query.kind`, explicit JSON Schema `default`/`minimum`/`maximum` metadata across optional parameters, and MCP `annotations` (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) with schema-quality test coverage.

## [2.2.0] - 2026-12-16

### Added

- **`static_findings.md` (unverified candidates):** `mindmap build` now writes every static flag in the project as a compact table (bug-risk first, maintainability capped at 100 rows with an explicit notice), so nothing beyond the Flow Map's top-N is lost. Rows are linked to the matching `--reviews` entry (same function, by `target` or `line`). Flow Map shows "Top N of M functions · K flagged · full list: static_findings.md".
- **`--hotspots N` / `max_hotspots`:** configurable Flow Map size (default 20).
- **`mindmap install-skill` & Packaged Skill Assets:** bundles `SKILL.md` and `references/*.md` into package data and installs them into `.agents/skills`, `~/.gemini/config/skills`, `.claude/skills`, or `.cursor/skills` with one command.
- **`mindmap-mcp --root <dir>`:** CLI option to set workspace root confinement alongside `MINDMAP_MCP_ROOT`.
- **MCP `mindmap_build` options:** exposes `lang` (`"en"` | `"tr"`), `hotspots`, and confined `reviews` parameters directly on `mindmap_build`.

### Fixed

- **MCP `mindmap_build` default `output` path:** omitting `output` (or passing a relative path) now resolves under `<project>/mindmap-out` instead of `MINDMAP_MCP_ROOT` / process CWD, keeping `code_graph.json` cache hits working across subprojects.
- **`INFINITE_LOOP_RISK` on generators:** `while True` loops that `yield` / `yield from` (consumer-paced generators) are no longer flagged; a yield inside a nested function does not hide a real hang.

## [2.1.0] - 2026-12-15

### Added

- **Incremental `--cache` & Query Freshness:** `mindmap build --cache` reuses unchanged file parse results by `mtime_ns` and `size` while preserving truncation metadata; `mindmap query` automatically detects stale, added, or removed files in `mindmap-out/code_graph.json`.
- **MCP Workspace Root Confinement & Protocol Negotiation:** `mindmap-mcp` confines `project`, `output`, and `file` paths to CWD (or `MINDMAP_MCP_ROOT`; `*` to opt out) and negotiates MCP protocol versions (`2024-11-05`, `2025-03-26`, `2025-06-18`).
- **JS/TS Method & Comment-Aware Parsing:** Extracts class methods with parent/brace scope tracking and ignores calls inside comments and string literals.
- **Standalone SVG Export (`⬇ SVG`):** One-click `.svg` download in Mind Map, Architecture Map, and Flow Map with resolved theme colors.
- **`mindmap-mcp` Script Entry Point & PyPI Publish Workflow:** Added `mindmap-mcp` console script, PyPI metadata in `pyproject.toml`, `.github/workflows/publish.yml`, and `uvx` / `pipx` usage examples.
- **CI Lint & Edge-Case Tests:** Added `ruff` lint job to CI and unit tests for Unicode (Turkish/emoji/CJK), invalid UTF-8 bytes, corrupt config JSON, syntax errors in `mindmap flow`, and empty Markdown outlines.

### Fixed

- **`INFINITE_LOOP_RISK` & Hotspot Ranking:** `_has_loop_exit` and `_has_non_break_exit` now inspect `ExceptHandler` and `match_case` bodies; `analyze_project_hotspots` streams files with bounded memory without dropping `UNREACHABLE_CODE` or other findings.

## [2.0.0] - 2026-12-15

### Added

- **Unified 3-Tab Offline Studio (`index.html` / `mindmap merge`):** Combines Mind Map, Architecture Map, and Flow Map in a single self-contained HTML file with keyboard shortcuts (`1`/`2`/`3`), shared theme sync, and cross-view drill-down (`postMessage`).
- **Visustin-style Control-Flow Flowchart (`mindmap flow`):** Python AST control-flow graph (`if`/`elif`/`else`, `for`/`while`, `try`/`except`/`finally`, `match`, `with`, `return`/`raise`/`break`/`continue`), split-view synchronized source code, project hotspot extraction, and 6 static bug-risk flags (`UNREACHABLE_CODE`, `SWALLOWED_EXCEPTION`, `INCONSISTENT_RETURN`, `INFINITE_LOOP_RISK`, `DEEP_NESTING`, `HIGH_COMPLEXITY`).
- **4-File Module Documentation (`mindmap build --docs`):** Generates `README.md`, `files.md`, `graph.md` (symbol callers), and `schema.md` (SQL DDL) per module (`en` and `tr`), preserving hand-edited `README.md` files unless `--refresh-readmes` is passed.
- **Instant Graph Queries (`mindmap query`):** CLI lookup for `callers`, `deps`, and `file` over `code_graph.json` or live scan, with explicit truncation notices when limits are exceeded.
- **Zero-Dependency MCP Server (`python -m mindmap_design.mcp_server`):** Exposes `mindmap_build`, `mindmap_query`, and `mindmap_flow` over stdio JSON-RPC 2.0 with output size capping.
- **AI Context Actions:** One-click "Copy AI Context", "Copy Path", and "Copy AI Bug-Hunt Prompt" buttons in generated HTML views.
- **Config Enhancements:** `common_rules`, `modules[].exclude`, unmatched glob warnings, and cross-platform relative path validation.
