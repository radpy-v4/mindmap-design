# Relational Remediation Plan Contract (`depends_on`, `phase`, `--plan`)

Use this contract on **multi-finding or multi-module audits** (`>= 2` actionable `bug`/`risk` verdicts) to answer:
> *"In what exact order should we fix these findings so core contract hardening does not break upstream callers?"*

---

## 1. Backward-Compatible `reviews.json` Fields

Both fields are **optional**; existing `reviews.json` files without them remain 100% valid and are ordered automatically from `code_graph.json` layers and fan-in.

```json
[
  {
    "code": "AUTH-01",
    "target": "TokenVerifier.verify",
    "file": "src/core/auth.py",
    "line": 42,
    "verdict": "bug",
    "phase": "Phase 1: Core Auth & Session Invariants",
    "title": "Expired token accepted when exp claim is 0",
    "before": "if payload.get('exp'):",
    "after": "if payload.get('exp') is not None:"
  },
  {
    "code": "API-03",
    "target": "OrderController.create",
    "file": "src/api/orders.py",
    "line": 88,
    "verdict": "risk",
    "depends_on": ["AUTH-01"],
    "phase": "Phase 2: API Caller Alignment",
    "title": "Assumes verify() never raises ExpiredTokenError",
    "before": "claims = verifier.verify(token)",
    "after": "claims = verifier.verify(token)  # maps ExpiredTokenError -> HTTP 401"
  }
]
```

### Validation Rules (`--strict-reviews`)
- `depends_on` must be a JSON array of non-empty `code` strings defined in the same review set (`reviews.json` or merged `reviews/*.json` directory).
- Self-dependencies (`"AUTH-01"` depending on `"AUTH-01"`), unknown finding codes (`UNKNOWN_DEPENDS_ON`), and dependency cycles (`DEPENDENCY_CYCLE`) fail validation under `--strict-reviews`.
- When loading a `reviews/` directory where two module files share a short code (e.g. `F-01`), unqualified intra-file `depends_on` entries are automatically namespaced (`mod_a:F-01`) alongside `code`.

---

## 2. How Deterministic Topological Ordering Works

`mindmap-design` combines two signals in a Kahn topological sort:

1. **Explicit `depends_on` edges (highest precedence):**
   - If `B` lists `A` in `depends_on`, `A` is always scheduled before `B`.
   - **Caller-Preparation Pattern (`Phase 2A → Phase 2B`):** Normally, core/hub files are fixed *before* outer callers. However, when tightening a core hub signature or return type would break existing callers until callers are migrated first, add `"depends_on": ["CALLER-PREP-01"]` on the core hardening finding (`CORE-02`). Explicit `depends_on` overrides the default structural edge without creating a cycle.
2. **Structural `code_graph.json` edges & tie-breakers (default automatic order):**
   - Among unconstrained findings, depended-on callee files come before importing caller files (`core/persistence/domain` → `application/services` → `presentation/UI`).
   - Tie-breakers: explicit `phase` order → architectural layer (`persistence` / `domain` first) → severity (`bug` before `risk`) → highest `max(file_fan_in, symbol_fan_in)` → downstream impacted module count → `file:line`.
   - Verified intentional findings (`"verdict": "ok"`) and `info` notes are excluded from the active remediation queue.

---

## 3. Agent Workflow for Multi-Module Remediation Plans

1. **Check Hub Blast Radius First:**
   - Before writing fix suggestions for a high-fan-in hub (`🔴 HUB`, `file_fan_in >= 3` or `symbol_fan_in >= 5`), call `mindmap_query(kind="callers", target=...)` and `mindmap_query(kind="tests_for", target=...)`.
2. **Decide Direct Core Fix vs Two-Phase Migration (`2A → 2B`):**
   - **Backward-compatible core fix** (e.g. fixing internal null handling while preserving return contract): schedule the hub finding in **Wave 1** (no `depends_on` needed; structural graph puts it first automatically).
   - **Contract-breaking core hardening** (e.g. raising a new exception, adding a required tenant scope parameter, changing return shape): split into **Phase 2A** (prepare/adapt callers) and **Phase 2B** (enforce strict core invariant with `"depends_on": ["<2A-codes>"]`).
3. **Define Per-Wave Verification Gates:**
   - After each wave/phase, run the `tests_for` suite of every modified hub and caller module, then run `mindmap build --no-html --cache --reviews reviews/ --strict-reviews` (or MCP `mindmap_build(no_html=True, strict_reviews=True, ...)`) to verify 0 broken targets/lines and refresh `code_graph.json`.
