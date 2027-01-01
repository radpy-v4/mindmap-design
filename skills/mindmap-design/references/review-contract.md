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
| `ONE_ITERATION_LOOP` | Misindented `return`/`break`/`raise` aborts multi-item processing after item 1 | Loop used as ad-hoc single-attempt block that obscures intent | Intentional first-match/peek extraction over non-empty iterator |
| `QUADRATIC_LOOP_RISK` | Repeated linear scan/shift (`in list`, `pop(0)`, cross-fn scan) over unbounded input (`files`, `rows`, `events`) | Medium-sized list that could grow under large projects/batches | Bounded small list (`<= ~20` items) where `list` is simpler and fast |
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
- `target`: exact function/class/node name so Architecture Map, Flow Map, and Audit Report (plus opt-in Mind Map) can match and display the card.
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

`mindmap build` also writes `static_findings.md` and machine-readable `static_findings.json`: **every** static flag in the project (the Flow Map shows only the top 20 functions; `--hotspots N` / `max_hotspots` changes that). It is deterministic and costs no tokens to generate; use MCP `mindmap_findings` (`scope`, `flag`, `swallow_risk`, `min_cc`, `min_loc`, `min_depth`, `unreviewed_only`, `reviews`, `offset`, `limit`) to filter and page through `static_findings.json` without re-parsing AST.

- `audit_report.md` = AI-verified findings with evidence, coverage ledger, and fixes. `static_findings.md` = **unverified candidates** plus the deduplicated **`CC × Depth × LOC` Pragmatic Refactor Matrix**. Never present a static flag as a confirmed bug.
- **Translate current code reality (never guess stale user intent):** Describe what the code *currently does* in plain process/field language (e.g., *"if DB save fails at L142, execution hides the error and still sends the notification"*), and explain `"ok"` verdicts clearly (*inspected and confirmed intentional/safe today, subject to re-check if downstream contracts change*).
- **Zero-sampling transparency on bug-risk flags:** Do not inspect only the top 15–20 `SWALLOWED_EXCEPTION` flags and claim full repo stability. For thorough audits, page through `mindmap_findings(unreviewed_only=True, reviews="reviews.json", offset=0, limit=50)` (starting with `swallow_risk="high"`) until `unexplained == 0`; for partial/scoped passes, always report the exact `coverage.unexplained` count honestly.
- **Zero-sampling dead-code audits:** page through every candidate with `mindmap_query(kind="dead_code", reviews="reviews.json", unreviewed_only=True, offset=0, limit=100)` (follow `next_offset`) until `summary.unreviewed == 0`. Record confirmed dead code as `DEAD-UNREF-*` / `DEAD-TEST-*` (`kind: "dead_code_unreferenced"|"dead_code_test_only"`) and live symbols (`.ui` signal, config string, external import) as `DEAD-OK-*` with `verdict: "ok"`. Never delete anything in `dynamic_callbacks`.
- **Living `reviews.json` & post-fix side-effect shadows:** After fixing a `bug` or `risk`, update `reviews.json`, check `mindmap_diff` `side_effect_warnings` (1–2 hop upstream callers wrapping the modified symbol in a `SWALLOWED_EXCEPTION` or `FINALLY_OVERRIDES_EXIT` — even if previously marked `"ok"`!), and rebuild so reports and HTML stay in sync.
- **Pragmatic refactor filtering (`CC × Depth × LOC`):** `DEEP_NESTING` and `HIGH_COMPLEXITY` are maintainability signals, not bugs. Focus active structural refactor roadmaps on **Tier 1 deep monoliths** (`LOC >= 350` with deep nesting / high `CC × Depth`, `min_loc=350`); keep working flat `170–349` LOC functions (`max_depth <= 3`) out of refactor bloat.
