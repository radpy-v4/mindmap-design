# Curated Authoring Contract (Mind Map & Architecture Map)

**"The highest-quality move is usually deletion."** — Keep diagrams scannable (target density: 4/10).

---

## 1. Curated Mind Map (`mindmap render outline.md`)

### Syntax & Drill-Down Grounding
```markdown
# System or Topic Name
> Short 1-line scope summary.

## 1. Branch Name
> Optional branch note.
- Concept or Service #focal
  > path/to/file.py:42 — Grounded explanation shown in the NotebookLM side panel.
  [Related: 2. Another Branch]
  - helper_fn()
    > path/to/file.py:120 — What this helper does and who calls it.
```

Important: put `path/to/file.py:line` inside `> quotes` (or details) so the Mind Map panel automatically enables **📄 Copy Path**, **🏗️ Architecture**, and **🔀 View Flow** drill-down buttons.

### Complexity Budget (Mind Map)
- **Label length:** 2–6 words. Never put full sentences in headings or bullet labels.
- **Depth:** Maximum 4–5 levels deep (`#` → `##` → `-` → `  -`).
- **Focal accents:** Use `#focal` / `#critical` on **1–3 nodes max**; highlighting everything highlights nothing.
- **Cross-links:** Use `[Related: Exact Branch Name]` (or `[İlişki: ...]`) only for non-obvious dependencies.

---

## 2. Curated Architecture Spec (`mindmap archmap spec.json` / `mindmap merge`)

### Complexity Budget (Architecture Map)
- **Zones (layers):** 3–5 clear layers (`presentation`, `application`, `domain`, `persistence`, `tooling`).
- **Nodes:** Aim for **≤ 12 primary nodes** per map. Merge trivial helper files into one logical module node.
- **Scenarios:** 1–4 guided walkthrough scenarios, **3–6 steps each**, highlighting only the active nodes (`active_nodes`) and edges (`"from->to"`) per step.
- **Node fields:** Always ground `file`, `loc` (`"L42"`), `methods` (`"ClassName — file:line"`), and `rules` in actual code.

---

## 3. Anti-Patterns (Avoid)

| Anti-pattern | Fix |
|---|---|
| Dumping 50 raw functions into one branch | Keep top 6–10 key symbols; link the rest via `docs/` |
| Putting prose inside node labels | Move prose to `> citation` (Mind Map) or `summary` (Architecture Map) |
| Using `#focal` on >3 nodes | Reserve `#focal` for true architectural bottlenecks or entry points |
| Inventing `file:line` or caller counts | Verify every reference in `code_graph.json` or `mindmap query` |
| Unconnected ghost nodes or orphan edges | Validate with `mindmap archmap` / `validate_spec` |
