# MindMap Design — Prompt Examples (EN / TR)

Copy-paste prompts that reliably produce the **exact output you want** (including interactive HTML + `audit_report.md`, not just a chat summary).

---

## Common Mistake vs. Better Prompt

| Weak prompt (chat text only) | Reliable prompt (analysis + HTML + report) |
| :--- | :--- |
| *"Investigate bottlenecks in my changes with mindmap-design."* | *"Investigate bottlenecks and side effects in today's changes with mindmap-design; write verified findings (with verbatim `before` snippets) to `reviews.json` and run `mindmap_build` with `reviews`, `strict_reviews=true`, `plan=true`, and `report='mindmap-out/audit_report.md'` to generate the interactive HTML studio."* |
| *"Bugün yaptığımız güncellemelerin darboğazlarını mindmap-design ile araştır."* | *"Bugün yaptığımız güncellemelerin olası darboğaz ve yan etkilerini mindmap-design ile araştır; doğrulanmış bulguları (`before` kod kesitleriyle) `reviews.json` dosyasına yaz ve `mindmap_build` (`lang='tr'`, `reviews`, `strict_reviews=true`, `plan=true`, `report='mindmap-out/audit_report.md'`) ile etkileşimli HTML raporlarını da üret."* |

> **Why?** Read-only MCP tools (`mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, `mindmap_audit`) answer questions directly in chat. Mentioning **`reviews.json` + `mindmap_build` (HTML)** ensures the agent completes the artifact step instead of stopping at text.

---

## English Prompts

### 1. Codebase Exploration & Docs

```text
Map this repository with mindmap-design: run mindmap_build with docs/cache enabled and summarize the main modules, circular dependencies, and top 3 complexity hotspots. Link the generated mindmap-out/index.html.
```

### 2. Zero-Sampling Bug-Hunt + Remediation Plan & HTML Studio

```text
Audit <file_or_module> with mindmap-design using zero sampling: page through mindmap_findings(unreviewed_only=True, offset=0, limit=50) starting with swallow_risk="high", verify every candidate against actual source lines via mindmap_review_context, and write grounded verdicts ("bug", "risk", or "ok" — with verbatim "before" snippets on bug/risk) to mindmap-out/reviews.json. Then run mindmap_build with reviews="mindmap-out/reviews.json", strict_reviews=true, plan=true, and report="mindmap-out/audit_report.md" so index.html (1 Architecture · 2 Flow · 3 Audit Report) and the topological remediation plan are generated.
```

### 3. Impact Analysis Before Editing (Read-Only, Fast)

```text
Before changing <Symbol>, use mindmap_query (callers, trace depth=3, tests_for) to show the blast radius, affected callers, and related tests. Do not modify files or rebuild HTML yet.
```

### 4. Focused Single-Module Slice (`--scope`)

```text
Run a scoped mindmap-design audit on "<module_slug_or_glob>" (e.g. "src/shop/services/*"): keep the full code_graph.json at the root, write reviews to mindmap-out/reviews/<slug>.json, and generate the sliced HTML studio + audit_report.md.
```

### 5. Architectural Regression Check (`diff-arch`)

```text
Compare mindmap-out-before and mindmap-out-after using `mindmap diff-arch` and report any new circular dependencies, added cross-module edges, or complexity/risk regressions.
```

### 6. Structural Architecture Audit (`mindmap_audit`)

```text
Run mindmap_audit with preset="strict_audit" on this repository and report any single points of failure (SPOFs), high-centrality bottlenecks, untested hub files, and swallowed-exception hotspots.
```

### 7. Pre-Commit Git Diff, Side-Effect Shadow & Orphan Check (`mindmap_diff`)

```text
Run mindmap_diff (base="HEAD") to map my uncommitted git changes onto affected symbols, upstream callers, side_effect_warnings (callers wrapping my changes in silent except/finally blocks), orphaned_symbols, and the exact tests I should run before committing.
```

### 8. Evidence-Backed 3-Tier Dead-Code Audit (`mindmap_query`)

```text
Run mindmap_query with kind="dead_code" on this repository (or target="<module>") and separate truly unreferenced symbols from test-only symbols and live dynamic callbacks/hooks. Do not delete anything in dynamic_callbacks. For a full audit, page with reviews="mindmap-out/reviews.json", unreviewed_only=true, offset=0, limit=100 (follow next_offset) and record DEAD-UNREF-* / DEAD-TEST-* or DEAD-OK-* (verdict "ok") reviews.
```

---

## Türkçe Prompt Örnekleri

### 1. Proje Keşfi & Dokümantasyon

```text
Bu repoyu mindmap-design ile haritala: mindmap_build (lang="tr") çalıştır; ana modülleri, döngüsel bağımlılıkları ve en karmaşık 3 sıcak noktayı özetle. Üretilen mindmap-out/index.html dosyasının bağlantısını paylaş.
```

### 2. Sıfır Örneklemeli Hata / Darboğaz İncelemesi + Düzeltme Planı & HTML Stüdyo

```text
<dosya_veya_modül> içindeki tüm hata riski adaylarını mindmap-design ile sıfır örnekleme ilkesiyle incele: mindmap_findings(unreviewed_only=True, offset=0, limit=50) üzerinden (öncelikle swallow_risk="high") sayfalar halinde ilerle, her adayı mindmap_review_context ile gerçek satırlardan doğrula ve kararları ("bug", "risk" veya "ok" — hata/risklerde birebir "before" kod kesitiyle) mindmap-out/reviews.json dosyasına yaz. Ardından mindmap_build (lang="tr", reviews="mindmap-out/reviews.json", strict_reviews=true, plan=true, report="mindmap-out/audit_report.md") çalıştırarak 3 sekmeli index.html (Mimari · Kod Akışı · Denetim Raporu) ve topolojik düzeltme planını üret.
```

### 3. Değişiklik Öncesi Etki Analizi (Salt-Okunur, Hızlı)

```text
<Sembol> üzerinde değişiklik yapmadan önce mindmap_query (callers, trace depth=3, tests_for) ile etki alanını, etkilenen çağıranları ve ilgili test dosyalarını listele. Şimdilik dosya değiştirme veya HTML üretme.
```

### 4. Tek Modül / Klasör Odaklı İnceleme (`--scope`)

```text
"<modul_slug_veya_glob>" (ör. "app/services/nobet/*") için kapsamlı (scoped) mindmap-design denetimi yap: kök code_graph.json korunsun, bulguları mindmap-out/reviews/<slug>.json dosyasına yaz ve scope HTML stüdyosu ile audit_report.md çıktısını üret.
```

### 5. Mimari Sağlık Farkı (`diff-arch`)

```text
`mindmap diff-arch` ile önceki ve güncel mindmap-out çıktılarını karşılaştır; yeni döngüsel bağımlılıkları, eklenen modül kenarlarını ve karmaşıklık/risk artışlarını özetle.
```

### 6. Yapısal Mimari Denetim (`mindmap_audit`)

```text
Bu repo üzerinde mindmap_audit (preset="strict_audit", lang="tr") çalıştır; tek hata noktalarını (SPOF), yüksek merkezilikli darboğazları, test edilmemiş hub dosyalarını ve yutulmuş istisna odaklarını raporla.
```

### 7. Commit Öncesi Etki, Yan Etki Gölgesi & Yetim Kod Kontrolü (`mindmap_diff`)

```text
mindmap_diff (base="HEAD", lang="tr") çalıştırarak son git değişikliklerimin etkilediği sembolleri, üst katman hata yutma gölgelerini (side_effect_warnings / bayat ok), yetim kalan sembolleri (orphaned_symbols) ve commit öncesi çalıştırmam gereken testleri listele.
```

### 8. AST Kanıtlı 3 Katmanlı Ölü Kod Taraması (`mindmap_query`)

```text
Bu repo (veya target="<modül>") üzerinde mindmap_query (kind="dead_code", lang="tr") çalıştır; gerçekten hiç çağrılmayan sembolleri, yalnızca testte çağrılanları ve dinamik referans/callback ile canlı olanları kanıtlarıyla ayır. Tam denetim için reviews="mindmap-out/reviews.json", unreviewed_only=true, offset=0, limit=100 ile sayfa sayfa ilerle (next_offset) ve kararları DEAD-UNREF-* / DEAD-TEST-* veya DEAD-OK-* (verdict "ok") olarak yaz.
```

---

## Quick Tip: Choosing the Right Mode

- **Fast question (no HTML needed):** *"Who calls X?"*, *"Which tests cover Y?"*, *"What did my git diff break?"*, *"Where are the SPOFs?"* → ask for `mindmap_query`, `mindmap_flow`, `mindmap_diff`, or `mindmap_audit`.
- **Full visual report + fix order (HTML + Markdown):** Mention **`reviews.json` + `mindmap_build` (`strict_reviews=true`, `plan=true`, `report="mindmap-out/audit_report.md"`)**.
- **Large repos:** Use **`scope`** (e.g. `scope="src/shop/services/*"`) so the Flow Map and Architecture Map zoom into the files you are reviewing.
