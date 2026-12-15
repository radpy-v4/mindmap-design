---
name: mindmap-design
description: Build interactive, offline NotebookLM-style mind maps, architecture maps, module-first docs, and instant code-graph queries for any code base (Python, TypeScript/JavaScript, Go, Java, C#, Rust, ...) or Markdown outline.
license: MIT
metadata:
  version: "2.0.0"
---

# MindMap Design

Offline AI coding assistant companion: turns any code base into grounded, navigable knowledge without a server, cloud, or external dependencies.

1. **Mind map (`mindmap.html`)** — NotebookLM-style hierarchy with grounded citations (`> quotes`), foldable branches, Ctrl+K search, and one-click **Copy AI Context**.
2. **Architecture map (`architecture.html`)** — layered module diagram with dependency arrows, detail drawer, **Copy AI Context**, and step-by-step flow scenarios.
3. **Module-first docs (`docs/`)** — `README.md` (hub + per-module), `files.md`, `graph.md` (symbol callers), and `schema.md` (SQL DDL).
4. **Instant graph queries (`mindmap query`)** — `callers`, `deps`, and `file` lookups without scanning the whole repo.
5. **Control-flow flowchart (`mindmap flow`)** — Visustin-style split-view flowchart + synchronized source code + static bug flags (`UNREACHABLE_CODE`, `SWALLOWED_EXCEPTION`, `INCONSISTENT_RETURN`, `INFINITE_LOOP_RISK`, `DEEP_NESTING`, `HIGH_COMPLEXITY`) + one-click **Copy AI Bug-Hunt Prompt**.

## Install (once)

```bash
pip install mindmap-design          # or, from a checkout:  pip install -e path/to/mindmap-design
```

No third-party dependencies. Python 3.9+.

## 2-Stage AI Assistant Workflow (Recommended)

### Stage 1: Mechanical ground-truth scan

```bash
mindmap build path/to/project -o mindmap-out --docs --cache
```

This writes `mindmap.html`, `architecture.html`, `code_graph.json`, and `docs/modules/<no>_<id>/{README,files,graph,schema}.md`. Hand-edited module `README.md` files are preserved on rebuild unless `--refresh-readmes` is passed.

Query exact impact before editing code:

```bash
mindmap query callers MyService -g mindmap-out/code_graph.json
mindmap query deps src/api/routes.py -g mindmap-out/code_graph.json
mindmap query file src/db/repository.py -g mindmap-out/code_graph.json
```

### Stage 2: Curated NotebookLM conceptual map & flows (optional)

When the user wants a high-level conceptual mind map (architectural decisions, business rules, data flows) or custom walkthrough scenarios:

1. Read `mindmap-out/docs/README.md`, relevant `modules/*/README.md` + `graph.md`, and `mindmap-out/code_graph.json` so every claim is grounded in real `file:line` references.
2. Write a curated Markdown outline and render it:

```markdown
# Central Topic

## Branch
- Leaf concept #focal
  > "Grounded explanation or file:line citation shown in the side panel."
  [Related: Another Branch]
  - Nested detail
```

```bash
mindmap render outline.md -o outline.html --title "My Topic"
```

3. For custom walkthrough scenarios, write an architecture spec JSON and render it:

```bash
mindmap archmap spec.json -o architecture.html
```

4. **Embed AI Review Verdicts (`--reviews reviews.json`):** When the user asks you to inspect code for bugs, inspect `mindmap flow <file> --json` + actual source lines, write a JSON array of grounded verdicts, and pass `--reviews reviews.json` to `build`, `merge`, `flow`, `render`, or `archmap`:

```json
[
  {
    "target": "OrderService.create_order",
    "file": "src/shop/services/orders.py",
    "line": 24,
    "verdict": "bug | risk | ok | info",
    "title": "Short finding title",
    "explanation": "Why this is a bug or intentional design.",
    "suggestion": "Concrete fix or verification step."
  }
]
```

## Customize module grouping

```bash
mindmap init path/to/project          # writes mindmap.config.json with detected modules
# edit titles, descriptions, include/exclude globs, rules, common_rules, then:
mindmap build path/to/project --docs --cache
```

Full config reference: `docs/reference.md`.

## Design rules (keep maps readable)

- Labels are 2–6 words; put prose and `file:line` citations in `> quotes`, not in labels.
- At most 4–5 levels deep. Use `#focal` (or `#critical`) on only 1–3 nodes.
- Never invent symbols or file paths — ground every citation in `code_graph.json` or actual source files.

## Safety

The scanner only reads files as text; it never imports or executes scanned code and never follows symlinks. All text embedded in generated HTML is escaped.
