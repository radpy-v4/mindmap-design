# Contributing to MindMap Design

Thank you for your interest in contributing!

## Development Setup

```bash
git clone https://github.com/radpy-v4/mindmap-design.git
cd mindmap-design
pip install -e .
```

Requires **Python 3.9+** and no third-party dependencies.

## Running Checks

All changes must pass compilation and the full unit test suite:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

## Core Rules

1. **Zero external dependencies:** Use Python 3.9+ standard library only (`from __future__ import annotations`).
2. **Never execute scanned code:** The scanner reads source files as text only and never follows symlinks.
3. **HTML safety & offline guarantee:** Escape every title, docstring, file path, and code snippet embedded in generated HTML (`safe_json` / `html.escape` / DOM `textContent`). Never add CDN or external network calls to templates under `mindmap_design/assets/`.
4. **Keep repo clean:** Do not commit generated outputs (`mindmap-out/`, `code_graph.json`, `*_cache.json`).
