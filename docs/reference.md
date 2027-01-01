# Reference

## `mindmap.config.json`

Auto-detected in the project directory (also `.mindmap.json`) or passed with `-c`. Unknown keys are rejected.

| Key | Type | Default | Meaning |
| :-- | :-- | :-- | :-- |
| `name` | string | folder name | project name in the maps |
| `version`, `description` | string | – | shown in the architecture header / outline |
| `lang` | `"en"` \| `"tr"` | `en` | UI language of generated maps |
| `include` | string[] | whole project | only scan these project-relative folders/files |
| `exclude_dirs` | string[] | – | extra folder names to skip (prefix `!name` to unexclude a default such as `!build`; added to `.git`, `node_modules`, `venv`, `dist`, `build`, …; dot-folders are always skipped). Sample / fixture trees (`examples`, `example`, `samples`, `fixtures`, `testdata`, `test_data`, `third_party`) are also skipped by default *below* the scanned root (the root itself is never skipped) and listed by `build` as `Skipped sample/fixture dirs: …` |
| `unexclude_dirs` | string[] | `[]` | *(v2.3.0+)* default `exclude_dirs` entries to re-include (e.g. `["env", "build"]`) |
| `respect_gitignore` | bool | `false` | *(v2.3.0+)* honour project `.gitignore` rules during file discovery |
| `extensions` | string[] | all supported | e.g. `[".py", ".ts"]` |
| `modules` | object[] | auto | `{ "id"?, "title", "desc", "include": [globs], "exclude": [globs], "rules": [strings] }` – `*` also matches `/`; a file may belong to several modules |
| `layers` | object[] | auto | `{ "name", "subtitle", "color", "match": [globs] }` – a module joins the layer matching most of its files |
| `schema_files` | string[] | auto (`*schema*.sql`) | SQL files with `CREATE TABLE` used to detect table usage and populate `schema.md` |
| `common_rules` | string[] | `[]` | project-wide rules appended to every module in `architecture.html` and `docs/` |
| `max_files_per_module` / `max_symbols_per_file` / `max_edges` / `max_file_kb` | int | 30 / 12 / 90 / 2048 | size limits |
| `max_hotspots` | int | 20 | unique Python files queued in the Flow Map (up to 8 prioritized functions per file; CLI: `build --hotspots N`); `static_findings.md` always lists every flag |
| `max_auto_module_files` | int | 40 | *(v2.3.0+)* recursive auto-split threshold for subdirectories when `modules` is omitted |
| `include_tests` | bool | `false` | *(v2.3.0+)* include test files (`role: "test"`) in maps and `static_findings.md` (CLI: `--include-tests`) |
| `test_patterns` | string[] | `[]` | *(v2.3.0+)* extra glob patterns treated as `role: "test"` |
| `outline_markdown` | string | – | use this hand-written outline instead of the generated one |
| `architecture_spec` | string | – | use this hand-written spec instead of the generated one |
| `forbid_deps` | object | `{}` | *(v2.4.0+)* map module/layer ID to forbidden target module/layer IDs (validated against configured modules/layers) |
| `allowed_deps` | object | `{}` | *(v2.4.0+)* map module/layer ID to the only allowed target module/layer IDs |
| `api_prefixes` | string[] | `[]` | *(v2.4.0+)* extra literal URL prefixes (e.g. `["/api"]`) matched as observational client `api_calls` |

All paths must be relative and stay inside the project.

## CLI extras

- `mindmap build [dir] --docs [--refresh-readmes] [--cache] [--no-html] [--mindmap] [--include-tests] [--scope <module|glob>] [--reviews <file|dir>] [--strict-reviews] [--report <report.md|.html> [--plan]]`: builds the unified 3-tab `index.html` Studio (`1` Architecture Map · `2` Flow Map · `3` Interactive Audit Report), `architecture.html`, `static_findings.{md,json}`, `code_graph.json`, and (with `--docs`) per-module `README.md`, `files.md`, `graph.md`, and `schema.md`. Passing `--mindmap` (or configuring `outline_markdown`) also writes standalone `mindmap.html` + `mindmap.md` from the lossless `MindMapNode` code IR (`file`, `line`, `end_line`, `symbol_id`, `module_id`). Existing `README.md` files are preserved unless `--refresh-readmes` is passed. `code_graph.json` is always written compactly to `<output>/code_graph.json`; `--cache` enables incremental re-use of unchanged files via `scan_cache.json` (mtime/size fast path + git-blob content hash; a build without `--cache` removes any older `scan_cache.json`), and cold scans with `>= 2,000` uncached files use `ProcessPoolExecutor` automatically. The unified `index.html` studio embeds one shared `studioData` JSON payload and initializes child iframes via `postMessage`, while `architecture.html` groups `> 80` modules into collapsible top-directory clusters and auto-traces `▶️ Flow:` execution scenarios (`Entry -> Service -> Table`). `--no-html` is a fast refresh mode that writes only `code_graph.json` (plus docs/report) and skips HTML rendering and flow analysis. With `--scope`, sliced HTML, docs, and `static_findings` are written into `<output>/scopes/<slug>/` (or `glob_<slug>_<sha1[:8]>/`) without overwriting other scopes, while keeping the full root `code_graph.json`. `--reviews` accepts either a single JSON file or a read-only `reviews/` directory of `*.json` files (colliding `code` IDs are namespaced `<stem>:<code>`, with optional `depends_on` / `phase` ordering and collision-free `flag` / `occurrence` matching). `--strict-reviews` validates file/line/target and verbatim `before` snippets (exiting `1` on grounding or dependency-cycle errors); `--plan` appends a deterministic topological remediation plan (Mermaid `flowchart TD`, Cross-Module Impact Matrix, Phase/Wave Priority Tables, and Post-Fix Side-Effect Shadows) to `--report` (`.md` or `.html`) and adds the Guided Remediation Tour in `architecture.html`.
- `mindmap query <callers|callees|deps|file|search|overview|trace|tests_for|subclasses|dead_code> [target] [-g code_graph.json] [-p project] [--depth 1..5] [--limit N] [--lang en|tr]` (`dead_code` only: `[--offset N] [--reviews reviews.json|dir] [--unreviewed-only]`): instant code-graph queries. `overview` accepts an optional scope prefix and reports the deterministic `graph_digest`; `search` supports `sym:`, `doc:`, `route:`, `table:`, `path:` (and `path:line`) with `fan_in` ranking on symbol matches; `callers`, `callees`, `trace`, and `tests_for` require exact/qualified/id matches and return `did_you_mean` suggestions instead of silent substring fallbacks; `callees` (default depth 1) and `trace` (default depth 3) support `--depth 1..5` with cycle guards; `tests_for` matches tests by exact call, import, 1-hop barrel `re-export`, name-only, or filename convention; `subclasses` walks direct/indirect Python inheritance; `dead_code` (optional module/path `target`) scans workspace ASTs to classify zero-call symbols into `unreferenced`, `test_only`, and `dynamic_callbacks` with `file:line` evidence (polymorphic `obj.method()` calls, Qt/PySide6 virtual hooks, and `@register` decorators count as live); it pages with `--offset` / `next_offset`, and with `--reviews` it reports `verified` / `dismissed_ok` / `unreviewed` counts (`--unreviewed-only` skips already-reviewed candidates). When `-g` is paired with `-p`, staleness against disk sources is checked and reported.
- `mindmap install-skill [dir] [--agent agents|antigravity|claude|cursor] [--global]`: install the bundled `mindmap-design` AI agent skill (`SKILL.md` + `references/*.md`) into a workspace or global skills folder.
- `mindmap build ... [--hotspots N]`: queues the top-`N` unique Python files in the 3-pane Flow Map (prioritizing open reviews and bug-risk candidates, up to 8 functions per file; functions verified `"ok"` in `--reviews` auto-dequeue) and writes `static_findings.md` + `static_findings.json` — every static flag as a compact, unverified-candidate table/index (including `SWALLOWED_EXCEPTION` `risk_tier`, `wrapped_calls`, plain-language `human_impact`, and the deduplicated `CC × Depth × LOC` Pragmatic Refactor Matrix).
- `mindmap report <reviews.json|reviews/> -o <audit_report.md|.html> [-p project] [-g code_graph.json] [--lang en|tr] [--strict-reviews] [--plan]`: generates a standalone Markdown (`.md`) or interactive offline HTML (`.html`/`.htm`) audit report (including the Audit Transparency Coverage Ledger, topological remediation plan + side-effect shadows with `--plan`, Before/After fixes, `ok` items, and Refactor Matrix) directly from `reviews.json` or a `reviews/` directory.
- `mindmap flow <file.py> [Class.method] [--json [--include-source]] [--reviews ...] [--strict-reviews] [--report ...]`: renders Visustin-style control-flow HTML or emits compact AST control-flow & static findings JSON (`source_lines` is omitted by default; pass `--include-source` to include it).
- `mindmap diff-arch <before> <after> [--json] [--lang en|tr] [--fail-on-regression]`: compares two `mindmap-out` directories or `code_graph.json` snapshots for file/module edge deltas, Tarjan SCC import cycles, and static finding / high-CC deltas (exits `1` when `--fail-on-regression` is set and cycles or risk/CC counts increase). `mindmap build` also reports detected Tarjan SCC file and module cycles in stdout, `docs/README.md`, and `static_findings.md`.
- `mindmap build ... [--fail-on-arch-violations]`: checks `forbid_deps` / `allowed_deps` rules with `file:line` evidence, writes violations to `static_findings.md` / `static_findings.json`, and exits `1` when violations exist.
- `mindmap diff [dir] [--base HEAD] [--declared <targets>] [--json] [--lang en|tr] [--dead-code-candidates]`: maps read-only `git diff` hunks to impacted symbols, callers, modules, `tests_for` tests, `orphaned_symbols` in changed files, and 1–2 hop upstream exception-swallowing `side_effect_warnings` (flagging `[STALE OK — re-verify]` when applicable); `--declared` checks changed symbols/files against comma-separated declared targets (`in_scope`, `out_of_scope`, `out_of_scope_hub_callers`, `undeclared_files`, `unknown_declared`).
- `mindmap audit [dir] [--scope ...] [--preset quick_triage|strict_audit] [--no-mst] [--reviews ...] [--json]`: runs deterministic structural graph diagnostics (SPOF, bottlenecks, MST backbone, tree balance, blind spots, and AI ghost separation).

## JS/TS parser limits

Python is parsed with `ast` (exact). JavaScript / TypeScript use a line-oriented regex parser (zero dependencies), which is good for imports, top-level functions, classes, class methods, routes and literal `fetch`/`axios` URLs, but has known blind spots. Each row below is pinned by a `test_known_limit_*` test in [`tests/test_js_limits_a9.py`](../tests/test_js_limits_a9.py); fix one → update the test and this table.

| Construct | Current behaviour | Effect |
| :-- | :-- | :-- |
| Calls to names shorter than 3 chars (`go()`, `f(1)`) | not recorded | missing callers for very short names |
| Code-like text inside template literals (`` `function x() {}` ``) | parsed as real code | possible phantom symbols |
| Object-literal shorthand methods (`const api = { load() {} }`) | not symbols; calls attributed to the enclosing scope | missing symbols |
| Anonymous default export (`export default function () {}`) | not a symbol | its calls belong to `<module>` |
| Generic arrow functions (`const f = <T,>(x: T) => …`) | not a symbol | missing symbol |
| Class field arrows (`load = async () => {}`) | not a method; calls attributed to the class | method-level callers collapse to the class |
| TS `interface` / `type` / `enum` | not symbols | type-only declarations not searchable via `sym:` |
| Third nesting level (`outer → mid → inner`) | folded into the 2nd level | calls of `inner` appear under `outer.mid` |
| Template-literal URLs (`` fetch(`/api/${id}`) ``) | skipped on purpose | no API bridge for dynamic URLs |

Supported and tested (`test_supported_*`): multi-line parameter lists, decorated class methods, braces inside strings / regex literals, `import` / `require` / dynamic `import()` / `export * from`, multi-line Express routes, JSX components, and the `obj.fn(` vs `fn(` distinction used by the ambiguous-call filter.

## MCP server

- Entry point: `python -m mindmap_design.mcp_server` (or `mindmap-mcp [--root <dir>]`).
- Workspace root confinement: `project`, `output`, and `file` arguments are confined to the current working directory by default, or to `--root` / `MINDMAP_MCP_ROOT` if set. Pass `--root *` or set `MINDMAP_MCP_ROOT=*` to disable confinement.
- Default build output: when `mindmap_build` omits `output` (or passes a relative path), it resolves relative to `<project>` (e.g. `<project>/mindmap-out`) rather than `MINDMAP_MCP_ROOT` / process CWD.
- `mindmap_build` parameters: `project`, `output`, `lang` (`"en"` | `"tr"`), `hotspots` (positive int), `reviews` (confined `reviews.json` or `reviews/` directory path), `report` (confined `.md` or `.html` audit report output path, requires `reviews`), `scope` (module slug or file glob slice), `refresh_readmes` (`boolean`, default `false`), `include_tests` (`boolean`, default `false`), `strict_reviews` (`boolean`, default `false`), `no_html` (`boolean`, default `false`), and `plan` (`boolean`, default `false`, includes topological remediation plan & side-effect shadows in `report`).
- `mindmap_query` tool (read-only): supports `kind` in `callers`, `callees`, `deps`, `file`, `search`, `overview` (`target` optional), `trace`, `tests_for`, `subclasses`, and `dead_code` (`target` optional scope, returning 3-tier AST evidence: `unreferenced`, `test_only`, `dynamic_callbacks`; also accepts `offset`, `reviews`, `unreviewed_only`, and `lang`, and returns `next_offset` plus `summary.verified` / `dismissed_ok` / `unreviewed`), plus optional `depth` (1..5 for `trace` and `callees`) and `limit` (1..200).
- `mindmap_findings` tool (read-only): filters and pages through precomputed `static_findings.json` by `scope` (module slug/prefix/glob), `flag` (any of the 7 bug-risk or 3 maintainability codes, including `ONE_ITERATION_LOOP` and `QUADRATIC_LOOP_RISK`), `swallow_risk` (`"high"` | `"medium"` | `"low"`), `min_cc`, `min_loc`, `min_depth`, `unreviewed_only` (with optional `reviews`), `offset` (`>= 0`, returning `next_offset`), `limit` (1..200), and `lang` (`"en"` | `"tr"`) without re-parsing AST, returning per-file freshness stamps and the live `coverage` ledger (`explained / bug_risk_total`).
- `mindmap_review_context` tool (read-only): bundles decorator/JSDoc-aware source code slices (`context_lines`, `max_source_lines` `40..500`, default `200`, auto-split across multi-symbol calls), `parent_contract` (when the enclosing class header is outside the slice), callers, downstream 1-hop `callees` + 2-hop `[HUB]` infrastructure contracts, `tests_for`, and static CFG findings (`risk_tier`, `wrapped_calls`, `trap_kind`, `hint`, `fn_loc`) for 1–10 symbols in a single call (`limit`, `lang`).
- `mindmap_diff` tool (read-only): maps read-only `git diff` hunks (`base`, `limit`, `declared`, `lang`) against `code_graph.json` symbols, returning risk-ranked changed symbols, callers, affected modules, `tests_for` tests, `orphaned_symbols` in changed files, 1–2 hop upstream exception-swallowing `side_effect_warnings`, and optional `declared_check` drift results.
- `mindmap_audit` tool (read-only): runs deterministic structural graph diagnostics (`scope`, `preset`, `include_mst`, `reviews`, `lang`) and returns `verified` findings separately from `ai_hypothesis` ghost nodes.
- Protocol version negotiation: supports `2024-11-05`, `2025-03-26`, `2025-06-18`, and `2025-11-25` (falls back to `2024-11-05`). Every tool defines `outputSchema` and returns `structuredContent` alongside `content`.

## Architecture spec (`mindmap archmap spec.json`)

```json
{
  "system_name": "My System", "version": "1.0", "lang": "en",
  "layout": { "columns": 6 },
  "zones":  [{ "id": "ui", "name": "Presentation", "subtitle": "…", "color": "#3B82F6" }],
  "nodes":  [{ "id": "n1", "zone_id": "ui", "title": "LoginController", "type": "Controller",
               "file": "ui/login.py", "loc": "Line 12", "summary": "…",
               "methods": ["submit(): …"], "rules": ["No SQL in controllers"], "x": null, "y": null }],
  "edges":  [{ "from": "n1", "to": "n2" }],
  "scenarios": [{ "id": "s1", "name": "Login", "badge": "Login", "color": "#10B981", "description": "…",
                  "steps": [{ "step": 1, "title": "…", "text": "…",
                              "active_nodes": ["n1"], "active_edges": ["n1->n2"] }] }]
}
```

Nodes are auto-laid-out inside their zone; set numeric `x`/`y` to pin one. Invalid references (unknown zone, edge to a missing node) are repaired or dropped.
