# Token Efficiency & Benchmarks (MCP + `--docs`)

In large agentic sessions, the biggest token cost isn't a single tool call — it's **multi-turn blind exploration** (`grep` → open full file → re-`grep` → open DB/infra helpers → find tests), where conversation history is re-sent on every turn ($O(T^2)$).

> **Methodology:** `~4 chars ≈ 1 token`, cumulative context assumes a `3,000`-token base prompt. Turn counts (`*t`) are a modeled fixed-step workflow per task; raw character and token volumes are measured directly on the repository and live MCP responses via [`benchmarks/token_bench.py`](../benchmarks/token_bench.py).

---

## 1. Real-World Codebase Benchmark (1,073 Files · 10,609 Symbols · 25 Modules)

Measured on an active **1,073-file, 10,609-symbol Python + TypeScript codebase**:

| Task | Full-File Baseline (Raw / Cum.) | Targeted-Slice Baseline (Raw / Cum.) | `mindmap-design` MCP (Raw / Cum.) | Savings vs Full (Raw / Cum.) | Savings vs Sliced (Raw / Cum.) |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Impact analysis** (hub callers) | 5t · `38,932` / `173,378` | 4t · `7,412` / `32,213` | 1t (`mindmap_query`) · **`938`** / **`3,938`** | **-98% / -98%** | **-87% / -88%** |
| **Deep code review** (1 complex symbol) | 4t · `31,654` / `132,805` | 4t · `1,285` / `16,050` | 1t (`mindmap_review_context`) · **`1,614`** / **`4,614`** | **-95% / -96%** | **+26% / -71%** |
| **Module bug triage** (15 files) | 3t · `16,367` / `42,146` | 3t · `2,264` / `13,698` | 1t (`mindmap_findings`) · **`1,751`** / **`4,751`** | **-89% / -89%** | **-23% / -65%** |
| **Repo onboarding + structural audit** | 5t · `24,813` / `96,378` | 3t · `6,462` / `22,409` | 1t (`overview` + `audit`) · **`567`** / **`3,567`** | **-98% / -96%** | **-91% / -84%** |
| **Target discovery + review** (unknown target) | 2t · `29,697` / `35,737` | 2t · `972` / `7,012` | 2t · **`1,669`** / **`7,724`** | **-94% / -78%** | **+72% / +10%** |

* **Full-repo audit proof (same codebase at 1,021 files):** All **23 modules** were audited end-to-end (**388 grounded verdicts**: 179 bugs, 116 risks, 93 verified intentional patterns) and embedded into a single **3.76 MB** offline `index.html` studio with 0 target/line validation errors.

---

## 2. Built-In Token Guardrails & Progressive-Disclosure Docs (`--docs`)

* **Output caps & budget splitting:** Both `content.text` and `structuredContent` are hard-capped at `16,000` chars (`~4k` tokens) per MCP call. Multi-symbol `mindmap_review_context` calls split the source line budget across symbols (`max(40, 240 // N)`).
* **Compact schema:** The 7-tool MCP schema is `~2.7k` tokens total (`~35` tokens at startup on lazy-loading hosts like Antigravity).
* **No-MCP progressive-disclosure docs (`--docs`):** `mindmap build --docs` writes 4 `@`-mentionable Markdown files per module under `docs/modules/<mod>/`:
  * `README.md` (`~450` tok) — entry points & module dependencies (hand-edited notes preserved on rebuild)
  * `files.md` (`~1.5k` tok) — file sizes + 1-line grounded summaries
  * `graph.md` — key symbols, `file:line` callers, SQL tables
  * `schema.md` — grounded `CREATE TABLE` definitions

---

## 3. Honest Caveats

* **Against targeted line-slice reading:** Cumulative savings on known-target tasks are **65–88%** (saving **2–4 turns**, latency, thinking tokens, and context rot), even when a single bundled `mindmap_review_context` payload is slightly larger in raw tokens (`+26%`) because it returns callers, `[HUB]` contracts, tests, and CFG together in one turn.
* **Unknown-target discovery on a single symbol:** Raw/cumulative tokens vs. targeted slicing can be slightly higher (`+72%` / `+10%`) because `search` + `review_context` preloads surrounding graph context.
* **When not to use it:** For a known 50-line file you already intend to edit, read/edit it directly. `mindmap-design` shines on **100–5,000+ file repos** for impact analysis, code review, triage, and onboarding. Prompt caching lowers repeated-turn input rates, though fewer turns still reduce billable calls.

---

## 4. Reproduce Locally

```bash
# Benchmark on this repository (58 files, 778 symbols)
python benchmarks/token_bench.py --repo . --markdown

# Benchmark on the synthetic 1,020-file Python + TS fixture
python benchmarks/token_bench.py --markdown

# Benchmark on any local project
python benchmarks/token_bench.py --repo /path/to/your/project --markdown
```

Checked-in raw outputs:
* [`benchmarks/results_self.json`](../benchmarks/results_self.json) (this repository)
* [`benchmarks/results_synthetic_1020.json`](../benchmarks/results_synthetic_1020.json) (1,019-file synthetic Python + TS repo)
