# Grounding & Delivery Contract

Follow these rules before reporting results to the user.

---

## 1. Grounding & Truthfulness
- Only cite file paths, symbol names, line numbers, caller counts, and static findings directly observed in `code_graph.json`, `mindmap query`, `mindmap flow --json`, or source files read in this session.
- A non-zero CLI exit code can never be reported as success.
- Do not claim visual browser inspection unless you actually opened/screenshotted the rendered HTML.

## 2. Verification Checklist
Before handing off generated artifacts:
1. Command exited with `0`.
2. Target output file(s) exist and are non-empty (`index.html` / `mindmap.html` / `architecture.html` / `flow.html`).
3. If `reviews.json` was used, validate with `--strict-reviews` (or verify zero review grounding warnings) so every `file`, `line`, `target`, and `before` snippet matches real code.
4. Keep generated outputs (`mindmap-out/`, `code_graph.json`, temporary `reviews.json`) out of git commits unless the user explicitly asks to commit them.

## 3. Handoff Format to the User
Keep your final response concise and actionable:
1. **Clickable link(s)** to the generated HTML file(s) (prefer `index.html` 3-tab studio when available).
2. **If Code Review / Bug-Hunt mode:** Present a short structured summary separating **🔴 Confirmed Bugs**, **🟡 Risks**, and **🟢 Intentional / Verified Safe (`ok`)** (explaining in plain language what `ok` means), **plus the exact Audit Coverage count (`explained / total` bug-risk candidates and how many remain `unexplained`)** — never claim full system stability while uninspected bug-risk candidates or `mindmap_diff` `side_effect_warnings` remain.
3. **If Codebase Exploration / Architecture mode:** State scanned counts (files, symbols, modules) and highlight the top 1–2 complexity/dependency hotspots.
