# Reference

## `mindmap.config.json`

Auto-detected in the project directory (also `.mindmap.json`) or passed with `-c`. Unknown keys are rejected.

| Key | Type | Default | Meaning |
| :-- | :-- | :-- | :-- |
| `name` | string | folder name | project name in the maps |
| `version`, `description` | string | – | shown in the architecture header / outline |
| `lang` | `"en"` \| `"tr"` | `en` | UI language of generated maps |
| `include` | string[] | whole project | only scan these project-relative folders/files |
| `exclude_dirs` | string[] | – | extra folder names to skip (added to `.git`, `node_modules`, `venv`, `dist`, `build`, …; dot-folders are always skipped) |
| `extensions` | string[] | all supported | e.g. `[".py", ".ts"]` |
| `modules` | object[] | auto | `{ "title", "desc", "include": [globs], "exclude": [globs], "rules": [strings] }` – `*` also matches `/`; a file may belong to several modules |
| `layers` | object[] | auto | `{ "name", "subtitle", "color", "match": [globs] }` – a module joins the layer matching most of its files |
| `schema_files` | string[] | auto (`*schema*.sql`) | SQL files with `CREATE TABLE` used to detect table usage and populate `schema.md` |
| `common_rules` | string[] | `[]` | project-wide rules appended to every module in `architecture.html` and `docs/` |
| `max_files_per_module` / `max_symbols_per_file` / `max_edges` / `max_file_kb` | int | 30 / 12 / 90 / 2048 | size limits |
| `max_hotspots` | int | 20 | functions shown in the Flow Map (CLI: `build --hotspots N`); `static_findings.md` always lists every flag |
| `outline_markdown` | string | – | use this hand-written outline instead of the generated one |
| `architecture_spec` | string | – | use this hand-written spec instead of the generated one |

All paths must be relative and stay inside the project.

## CLI extras

- `mindmap build [dir] --docs [--refresh-readmes] [--cache]`: generates per-module `README.md`, `files.md`, `graph.md`, and `schema.md`. Existing `README.md` files are preserved unless `--refresh-readmes` is passed.
- `mindmap query <callers|deps|file> <target> [-g code_graph.json] [-p project]`: instant lookup of symbol callers, file dependencies, or file summary.
- `mindmap install-skill [dir] [--agent agents|antigravity|claude|cursor] [--global]`: install the bundled `mindmap-design` AI agent skill (`SKILL.md` + `references/*.md`) into a workspace or global skills folder.
- `mindmap build ... [--hotspots N]`: also writes `static_findings.md` (Python projects) - every static flag as a compact, unverified-candidate table, bug-risk flags first (`UNREACHABLE_CODE`, `INFINITE_LOOP_RISK`, `SWALLOWED_EXCEPTION`, `INCONSISTENT_RETURN`), then at most 100 maintainability signals (`DEEP_NESTING`, `HIGH_COMPLEXITY`). With `--reviews`, rows in a function the AI already reviewed show that review's code.
- `mindmap flow <file.py> --json [--include-source]`: emits compact AST control-flow & static findings JSON (`source_lines` is omitted by default; pass `--include-source` to include it).

## MCP server

- Entry point: `python -m mindmap_design.mcp_server` (or `mindmap-mcp [--root <dir>]`).
- Workspace root confinement: `project`, `output`, and `file` arguments are confined to the current working directory by default, or to `--root` / `MINDMAP_MCP_ROOT` if set. Pass `--root *` or set `MINDMAP_MCP_ROOT=*` to disable confinement.
- Default build output: when `mindmap_build` omits `output` (or passes a relative path), it resolves relative to `<project>` (e.g. `<project>/mindmap-out`) rather than `MINDMAP_MCP_ROOT` / process CWD.
- `mindmap_build` parameters: `project`, `output`, `lang` (`"en"` | `"tr"`), `hotspots` (positive int), `reviews` (confined `reviews.json` path), and `refresh_readmes` (`boolean`, default `false`).
- Protocol version negotiation: supports `2024-11-05`, `2025-03-26`, and `2025-06-18` (falls back to `2024-11-05`).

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
