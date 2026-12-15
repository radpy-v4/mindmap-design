# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- **Standalone SVG Export (`⬇ SVG`):** One-click `.svg` download in Mind Map, Architecture Map, and Flow Map with resolved theme colors.
- **`mindmap-mcp` Script Entry Point & PyPI Publish Workflow:** Added `mindmap-mcp` console script, PyPI metadata in `pyproject.toml`, `.github/workflows/publish.yml`, and `uvx` / `pipx` usage examples.
- **CI Lint & Edge-Case Tests:** Added `ruff` lint job to CI and unit tests for Unicode (Turkish/emoji/CJK), invalid UTF-8 bytes, corrupt config JSON, syntax errors in `mindmap flow`, and empty Markdown outlines.

## [2.0.0] - 2026-12-15

### Added
- **Unified 3-Tab Offline Studio (`index.html` / `mindmap merge`):** Combines Mind Map, Architecture Map, and Flow Map in a single self-contained HTML file with keyboard shortcuts (`1`/`2`/`3`), shared theme sync, and cross-view drill-down (`postMessage`).
- **Visustin-style Control-Flow Flowchart (`mindmap flow`):** Python AST control-flow graph (`if`/`elif`/`else`, `for`/`while`, `try`/`except`/`finally`, `match`, `with`, `return`/`raise`/`break`/`continue`), split-view synchronized source code, project hotspot extraction, and 6 static bug-risk flags (`UNREACHABLE_CODE`, `SWALLOWED_EXCEPTION`, `INCONSISTENT_RETURN`, `INFINITE_LOOP_RISK`, `DEEP_NESTING`, `HIGH_COMPLEXITY`).
- **4-File Module Documentation (`mindmap build --docs`):** Generates `README.md`, `files.md`, `graph.md` (symbol callers), and `schema.md` (SQL DDL) per module (`en` and `tr`), preserving hand-edited `README.md` files unless `--refresh-readmes` is passed.
- **Instant Graph Queries (`mindmap query`):** CLI lookup for `callers`, `deps`, and `file` over `code_graph.json` or live scan, with explicit truncation notices when limits are exceeded.
- **Zero-Dependency MCP Server (`python -m mindmap_design.mcp_server`):** Exposes `mindmap_build`, `mindmap_query`, and `mindmap_flow` over stdio JSON-RPC 2.0 with output size capping.
- **AI Context Actions:** One-click "Copy AI Context", "Copy Path", and "Copy AI Bug-Hunt Prompt" buttons in generated HTML views.
- **Config Enhancements:** `common_rules`, `modules[].exclude`, unmatched glob warnings, and cross-platform relative path validation.
