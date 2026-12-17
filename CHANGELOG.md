# Changelog

All notable changes to this project will be documented in this file.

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
