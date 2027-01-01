# MindMap Design — Priority Findings & Fix Plan

## Summary Table

| Code | Severity | Module / Target | Summary |
| :--- | :--- | :--- | :--- |
| SCAN-01 | 🟡 Medium | `CodeGraph._resolve_edges` | JS barrel re-export BFS uses list.pop(0) at nesting depth 8 |
| DEAD-01 | 🟡 Medium | `_collect_ast_evidence` | Single combined alternation regex & high branching in AST evidence pass (CC=71, D=8) |
| CLI-01 | 🟡 Medium | `cmd_report` | Auto-discover sibling static_findings.json next to custom reviews.json paths |
| MCP-INFO-01 | 🟢 Low | `handle` | In-band MCP isError wrapping preserves stdio server liveness |

---

## Audit Transparency & Coverage Ledger

> 🔍 **Partial Audit (0.0% explained):** 0 of 1 static bug-risk candidate(s) have been explained; **1 candidate(s) have not been opened/explained by AI yet**.
> ⚠️ Includes **1 high-risk broad `SWALLOWED_EXCEPTION`** block(s) still unexplained.

| Flag | Total | 🔴/🟡 Bug & Risk | ✅ Intentional (ok) | ❓ Unexplained |
| :-- | --: | --: | --: | --: |
| `SWALLOWED_EXCEPTION` | 1 | 0 | 0 | **1** |

---

## Deterministic Remediation Plan

> Ordered topologically so core/high-fan-in contracts are stabilized before downstream callers (explicit `depends_on` overrides structural edges for caller-prep migrations).

### Remediation Dependency Flow

```mermaid
flowchart TD
  F_1_SCAN_01["1. SCAN-01 (🔴 HUB)\nCodeGraph._resolve_edges"]
  F_2_DEAD_01["2. DEAD-01 (🔴 HUB)\n_collect_ast_evidence"]
  F_3_CLI_01["3. CLI-01 (🔴 HUB)\ncmd_report"]
  F_1_SCAN_01 --> F_3_CLI_01
  F_2_DEAD_01 --> F_3_CLI_01
  F_1_SCAN_01 -.-> F_2_DEAD_01
```

### Cross-Module Impact Matrix

| Code | Node Role | Module | Fan-In (File / Sym) | Impacted Modules | Downstream Findings |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `SCAN-01` | 🔴 HUB | Core Engine | `30 / 1` | `interfaces`, `query`, `tooling` | `CLI-01`, `DEAD-01` |
| `DEAD-01` | 🔴 HUB | Query & Diagnostics | `5 / 1` | `interfaces`, `tooling` | `CLI-01` |
| `CLI-01` | 🔴 HUB | CLI & MCP Server | `20 / 0` | `tooling` | — |

### Phase & Topological Fix Order

| # | Phase / Wave | Code | Severity | Node Role | Module | Location / Target | Prerequisites |
| --: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Phase 1: Core Scanner Simplification | `SCAN-01` | 🟡 Medium | 🔴 HUB | Core Engine | `mindmap_design/scanner.py:1082 (CodeGraph._resolve_edges)` | — |
| 2 | Phase 2: Large-Repo AST Evidence Decomposition | `DEAD-01` | 🟡 Medium | 🔴 HUB | Query & Diagnostics | `mindmap_design/query/dead_code.py:295 (_collect_ast_evidence)` | `SCAN-01 (graph)` |
| 3 | Phase 3: Standalone Report Auto-Discovery | `CLI-01` | 🟡 Medium | 🔴 HUB | CLI & MCP Server | `mindmap_design/cli.py:798 (cmd_report)` | `SCAN-01`, `DEAD-01` |

---

## Detailed Findings & Solutions

### 1. SCAN-01 — JS barrel re-export BFS uses list.pop(0) at nesting depth 8
* **Severity:** 🟡 Medium
* **Location:** `mindmap_design/scanner.py:1082` (`CodeGraph._resolve_edges`)
* **Explanation:** CodeGraph._resolve_edges walks JS/TS barrel re-exports in an 8-level nested loop using list.pop(0) (CC=21, Depth=8). Extracting a deque helper flattens the edge resolver and makes barrel cycles unit-testable in isolation.
* **Concrete Solution:** Extract barrel traversal into _follow_js_barrels() backed by collections.deque, dropping nesting depth from 8 to 4.
  ```python
  # Before / Problematic:
                          while queue:
                              cur_barrel, depth = queue.pop(0)

  # After / Recommended:
                          self._follow_js_barrels(rel, t, imp, imp_lines, targets, record_line)
  ```

### 2. DEAD-01 — Single combined alternation regex & high branching in AST evidence pass (CC=71, D=8)
* **Severity:** 🟡 Medium
* **Location:** `mindmap_design/query/dead_code.py:295` (`_collect_ast_evidence`)
* **Explanation:** _collect_ast_evidence is the densest function in the repository (267 LOC, CC=71, Depth=8, CCxD=568) and compiles all zero-call candidate names into one alternation regex, which can slow pre-filtering on monorepos with thousands of candidates.
* **Concrete Solution:** Pre-filter files via identifier token-set intersection and extract the Python AST visitor into _collect_python_file_evidence().
  ```python
  # Before / Problematic:
      token_re = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in sorted(cand_names)) + r"|getattr|__all__)\b")

  # After / Recommended:
      watch_tokens = cand_names | {'getattr', '__all__'}
  ```

### 3. CLI-01 — Auto-discover sibling static_findings.json next to custom reviews.json paths
* **Severity:** 🟡 Medium
* **Location:** `mindmap_design/cli.py:798` (`cmd_report`)
* **Explanation:** When mindmap report is invoked with a custom folder's reviews.json (e.g. custom-out/reviews.json) without -g, cmd_report only probes mindmap-out/ under the project root.
* **Concrete Solution:** Prepend Path(args.reviews).resolve().parent to cand_dirs so coverage ledgers load automatically for custom output directories.
  ```python
  # Before / Problematic:
      if eff_root is not None and eff_root.is_dir():
          default_out = eff_root / "mindmap-out"

  # After / Recommended:
      rev_parent = Path(args.reviews).resolve().parent
      if rev_parent.is_dir() and rev_parent not in cand_dirs:
          cand_dirs.insert(0, rev_parent)
  ```

### 4. MCP-INFO-01 — In-band MCP isError wrapping preserves stdio server liveness
* **Severity:** 🟢 Low
* **Location:** `mindmap_design/mcp_server.py:1128` (`handle`)
* **Explanation:** JSON-RPC tools/call converts tool exceptions into structured isError: True responses per MCP specification instead of terminating the stdio process.

---

## Verified Intentional / False Positives

> Static analysis flagged these lines as candidates, and source inspection confirmed the current behavior is intentional/safe. Re-verify if a called downstream function changes its error contract.

- ✅ Intentional **`iter_source_file_stats`** `mindmap_design/scanner.py:178` — Intentional OSError skip on unreadable directories Catching OSError around os.scandir prevents transient or permission-restricted OS folders from aborting full-repository discovery.
- ✅ Intentional **`_collect_ast_evidence`** `mindmap_design/query/dead_code.py:334` — Intentional syntax-error isolation during workspace AST scan Catching SyntaxError/ValueError/RecursionError per file ensures a single malformed Python file in a workspace never crashes dead-code classification.

---

## Pragmatic Refactor Matrix (`CC × Depth × LOC`)

> Deduplicated per function (**80** function(s)). **⚪ 0 flat long flow function(s) (`170–349` LOC, depth `<= 3`)** are kept out of the active refactor queue to avoid unnecessary churn on working flat code.

- 🔴 **Structural Refactor Targets (Deep Monoliths, `350+` LOC):** `1` function(s)
- 🟡 **Compact Dense Logic (`<350` LOC, guard-clause & unit-test candidates):** `79` function(s)
- ⚪ **Flat Long Flows (`170–349` LOC, excluded from refactor queue):** `0` function(s)

### `CC × Depth` Cross-Tab

| CC \ Depth | `<= 3` (Flat) | `4–5` (Nested) | `6+` (Deep) |
| :-- | --: | --: | --: |
| `<10` | 0 | 4 | 0 |
| `10-19` | 25 | 30 | 3 |
| `20-39` | 3 | 8 | 5 |
| `40+` | 0 | 0 | 2 |

### 🔴 Active Structural Refactor Targets (1)

| # | Location | Function | LOC | CC | Depth | CC×Depth |
| --: | :-- | :-- | --: | --: | --: | --: |
| 1 | `mindmap_design/query/dead_code.py:255` | `_collect_ast_evidence` | 389 | 91 | 8 | **728** |
