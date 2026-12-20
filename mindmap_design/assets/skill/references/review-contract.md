# AI Code Review & Bug-Hunt Contract (`mindmap flow` + `--reviews`)

Use this workflow when the user asks you to inspect a file, module, or function for logic bugs, edge cases, or risk hotspots — and present your findings inside the interactive HTML as well as in chat.

---

## 5-Step Workflow

### Step 1–3 Fast Path (MCP): Single-Call Review Context
When using the MCP server, call `mindmap_review_context(symbols=[...], context_lines=5, lang="en"|"tr")` to bundle each symbol's source slice, callers, downstream `callees` and `[HUB]` infrastructure contracts, related tests (`tests_for`), and static CFG findings in one read-only call (preferring `static_findings.json` when available). Always check `[HUB]` callee contracts before flagging cross-layer transaction, session, or auth bugs. Otherwise follow the CLI steps below:

### Step 1: Extract Control-Flow & Static Flags
Run:
```bash
mindmap flow <file.py> --json
```
(or call MCP `mindmap_flow`). Functions are returned sorted by `(-len(findings), -complexity, line)` so the highest-risk functions appear first.

### Step 2: Check Blast Radius
For each risky or modified symbol, check who calls it:
```bash
mindmap query callers <Symbol> -p <project_root> --limit 40
```
Note any `[truncated: showing X of Y callers]` warning; never claim a symbol is unused if callers were truncated.

### Step 3: Read Project Rules & Actual Source Lines
**Never judge a static flag from the JSON summary alone.**
- First check the project's own rules in `mindmap.config.json` (`common_rules` / `modules[].rules`) or `AGENTS.md` so project-specific invariants (e.g. transaction boundaries, UI lifecycle, styling rules) are part of the audit.
- Read the source lines around every flagged line (`line - 15` to `line + 25`) and any high-complexity (`CC >= 10`) branch.

### Step 4: Classify Each Finding (`bug` | `risk` | `ok` | `info`)

| Static Flag | When it is `bug` | When it is `risk` | When it is `ok` (Intentional) |
|---|---|---|---|
| `UNREACHABLE_CODE` | Logic intended to run was placed after `return`/`raise`/`break` | Leftover dead branch that confuses readers | Never truly ok — suggest removing dead code |
| `SWALLOWED_EXCEPTION` | Critical DB/IO/auth failure silently ignored, causing corrupt state downstream | Broad `except Exception: pass` without logging | Explicitly documented best-effort cleanup (e.g. closing temp/UI resource) |
| `INCONSISTENT_RETURN` | Caller expects typed value/tuple; `None` fall-through causes `TypeError`/`AttributeError` | Missing explicit `return None` makes contract ambiguous | Lookup helper (`get_*`) intentionally returning value or falling through to `None` |
| `INFINITE_LOOP_RISK` | Loop genuinely cannot terminate under normal input | Exit relies on external exception/signal | Intentional daemon/event loop (document exit condition) |
| `DEEP_NESTING` / `HIGH_COMPLEXITY` | Deep branch hides missed edge case or wrong `else` binding | Hard to test/maintain; high regression risk | Generated/dispatch table that is clearer as-is |

### Step 5: Write `reviews.json` & Render HTML

When the user asks to investigate, audit, or review with `mindmap-design` (not just a quick single-symbol `callers`/`CC` lookup), always complete this step so the interactive HTML studio and Markdown audit report are produced alongside the chat summary.

Schema (JSON array of objects):
```json
[
  {
    "code": "PAY-01",
    "target": "OrderService.process_checkout",
    "file": "src/shop/services/orders.py",
    "line": 54,
    "verdict": "bug",
    "title": "Short finding title",
    "explanation": "Why this is a bug or intentional design.",
    "suggestion": "Concrete fix or verification step.",
    "before": "optional problematic snippet",
    "after": "optional recommended fix snippet"
  }
]
```

Rules for `reviews.json`:
- `code` (optional): finding ID such as `"F-01"` or `"LOCK-01"`; auto-numbered when omitted.
- `target`: exact function/class/node name so Mind Map, Architecture Map, and Flow Map can match and display the card.
- `file`: project-relative `/` path.
- `line`: 1-based integer line number (or `null` for module-level notes).
- `flag` / `occurrence` (optional): static flag code (e.g. `"SWALLOWED_EXCEPTION"`) and 1-based occurrence index inside the function. Use `flag` + `line` (or `occurrence`) when a single function contains multiple flags of the same type on different lines (e.g. L54 vs L60) so verdicts never collide.
- `verdict`: strictly one of `"bug"`, `"risk"`, `"ok"`, `"info"`.
- `before` / `after`: **every `"bug"` and `"risk"` entry must include a verbatim 1–3 line `"before"` source snippet** copied from the cited file; it is used as evidence in the Markdown audit report and to verify/auto-snap line numbers. Always verify with `--strict-reviews` (CLI) or `strict_reviews: true` (MCP).
- Keep `title` ≤ 80 chars, `explanation` 1–2 crisp sentences, `suggestion` concrete and actionable.

Render the interactive HTML and/or Markdown audit report:
```bash
mindmap flow <file.py> -o flow.html --reviews reviews.json --report audit_report.md --strict-reviews [--lang tr]
# or standalone Markdown report validated against project/code_graph:
mindmap report reviews.json -o audit_report.md -p <project> --strict-reviews --title "Module Name" [--lang tr]
# or 3-tab studio + report (or modular reviews/ folder + --scope slice):
mindmap build <project> -o mindmap-out --docs --cache --reviews reviews/ --strict-reviews --report audit_report.md [--scope <module|glob>] [--lang tr]
```

### Verified vs. candidate findings

`mindmap build` also writes `static_findings.md` and machine-readable `static_findings.json`: **every** static flag in the project (the Flow Map shows only the top 20 functions; `--hotspots N` / `max_hotspots` changes that). It is deterministic and costs no tokens to generate; use MCP `mindmap_findings` (`scope`, `flag`, `min_cc`, `unreviewed_only`, `reviews`) to filter `static_findings.json` without re-parsing AST.

- `audit_report.md` = AI-verified findings with evidence and fixes. `static_findings.md` = **unverified candidates**. Never present a static flag as a confirmed bug.
- The "Related AI review" column links a row to your `reviews.json` entry when it is in the same function (by `target`, or a `line` inside the function). That means the function was examined, not that this exact flag was confirmed.
- Triage loop: fix the verified findings → `mindmap build` again (fixed functions drop out) → verify the next candidates in priority order (`UNREACHABLE_CODE`, `INFINITE_LOOP_RISK` first, then `SWALLOWED_EXCEPTION`/`INCONSISTENT_RETURN`; `DEEP_NESTING`/`HIGH_COMPLEXITY` are maintainability signals, not bugs).
- Token budget: do not read the whole file by default. Read the summary table and the first rows, or only the rows for the file you are working on.
