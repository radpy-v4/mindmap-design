<div align="center">

# 🧠 MindMap Design
### **Kendi projeniz için** AST kod grafı, mimari haritası ve MCP sunucusu
**Tek komut. Tek dosyalık HTML. Sunucu yok, bulut yok, bağımlılık yok.**

[English](README.md) · [Türkçe](README.tr.md) · [Canlı Demo](https://radpy-v4.github.io/mindmap-design/) · [Open WebUI Demo (605 Dosya)](https://radpy-v4.github.io/mindmap-design/open-webui/) · [1.000+ Dosya Canlı Demo](https://radpy-v4.github.io/mindmap-design/synthetic/)

[![PyPI](https://img.shields.io/pypi/v/mindmap-design)](https://pypi.org/project/mindmap-design/)
[![Python 3.9+](https://img.shields.io/pypi/pyversions/mindmap-design)](https://pypi.org/project/mindmap-design/)
[![CI](https://github.com/radpy-v4/mindmap-design/actions/workflows/python.yml/badge.svg)](https://github.com/radpy-v4/mindmap-design/actions/workflows/python.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/radpy-v4/mindmap-design/blob/master/LICENSE)
[![radpy-v4/mindmap-design MCP server](https://glama.ai/mcp/servers/radpy-v4/mindmap-design/badges/score.svg)](https://glama.ai/mcp/servers/radpy-v4/mindmap-design)

</div>

---

## 5 saniyede dene

```bash
git clone https://github.com/radpy-v4/mindmap-design.git && cd mindmap-design
python mindmap.py build . -o mindmap-out --lang tr --reviews examples/self-demo/reviews.json --plan
```

Tarayıcıda `mindmap-out/index.html` dosyasını açın (`1` Mimari Harita · `2` Kod Akışı · `3` Denetim Raporu — `mindmap-design`'ın kendi üzerinde). Yalnızca **Python 3.9+** gerekir. Kurulumsuz MCP/CLI için: `uvx --from mindmap-design mindmap-mcp`.

## Neden tercih edilir?

* **Çevrimdışı 3 sekmeli HTML stüdyo (`index.html`):** Katmanlı modüller, canlı akış turları (`▶️ Mevcut Akış`), 3 panelli kontrol akışı haritası ve etkileşimli denetim raporu.
* **Etki analizi ve 3 katmanlı ölü kod:** `mindmap query` ve `mindmap diff` çağıranları, testleri, `orphaned_symbols` kayıtlarını ve hata yutan yan etkileri gösterir.
* **MCP ve `--docs` token tasarrufu:** Etki analizinde tam dosya okumaya göre **-%98 ham / -%98 kümülatif** tasarruf (1.073 dosyalı Python + TS ölçümü). Ayrıntılar: [`docs/benchmarks.md`](docs/benchmarks.md).

> Çalışma sırası: [`docs/workflow.tr.md`](docs/workflow.tr.md) (`build` → AI `reviews.json` → `--reviews --plan` → günlük `query`/`diff`).

## Denetim Akışı (3 Adım)

1. **Derle ve adayları çıkar:** `mindmap build . -o mindmap-out --lang tr --docs --cache` ile `code_graph.json`, modül dokümanları, `static_findings.{md,json}` ve `KK × Derinlik × Satır` matrisini üretin.
2. **AI ajanı ile incele:** `mindmap_findings` (`unreviewed_only=True`) + `mindmap_review_context` üzerinden satırları okuyup `bug`, `risk` veya `ok` kararlarını `reviews.json` dosyasına yazın.
3. **Doğrulanan çözümleri göm:** `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` ile topolojik düzeltme dalgalarını, yan etki gölgelerini (`⚠️ Bayat ok`) ve `açıklanan / toplam` muhasebesini `index.html` ve `audit_report.md` içine ekleyin.

## Ne yapar?

| Çıktı | İçerik |
| :-- | :-- |
| `index.html` | 3 sekmeli çevrimdışı stüdyo (`1` Mimari · `2` Akış · `3` Rapor), `açıklanan / toplam` rozeti, `Ctrl+K`/kısayollar ve Koyu/Açık tema |
| `architecture.html` | Katmanlı modüller (`80+` kümeleme), SQL/API köprüleri, `▶️ Mevcut Akış`, *Düzeltme Sırası* turu ve Tanı Modu |
| `mindmap flow <dosya.py>` | 3 panelli Akış Haritası (`Çekirdek→UI` kuyruğu, Visustin CFG, `ONE_ITERATION_LOOP` & `QUADRATIC_LOOP_RISK` döngü kontrolleri, `KK×Derinlik×Satır` matrisi, AI kararları, senkron kod) |
| `audit_report.md` / `.html` | Kapsam muhasebesi, `--plan` dalgaları, yan etki gölgeleri, Eski/Yeni farkları ve refaktör matrisi |
| `static_findings.md` / `.json` | Sayfalı MCP incelemesi için tüm statik risk ve döngü darboğazı adayları (hazır düzeltme `hint` ipuçlarıyla), döngüler ve kural ihlalleri |
| `mindmap.html` / `mindmap.md` | İsteğe bağlı kavram/sembol ağacı (`--mindmap`, `mindmap render`, `mindmap merge`) |

Desteklenen diller: **Python-öncelikli** (AST, CFG, MCP akışı), JavaScript/TypeScript (regex sembol/rota), Go, Java, Kotlin, C#, Rust, PHP, Ruby (hafif haritalama) ve SQL `CREATE TABLE` bağlantıları.

### Demo ve Ekran Görüntüleri (`mindmap-design`'ın Kendi Üzerinde Denetimi)

<div align="center">

![MindMap Design Tanıtım](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/demo.gif)

*`mindmap-design` üzerinde çevrimdışı 3 sekmeli stüdyo turu (58 dosya, 769 sembol, 4 katman).*

</div>

| 1 · Mimari Harita | 2 · 3 Panelli Kod Akışı | 3 · Denetim Raporu |
| :---: | :---: | :---: |
| ![Mimari Harita](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/architecture.png) | ![Kod Akışı](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/flow.png) | ![Denetim Raporu](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/report.png) |

## Hızlı başlangıç

```bash
python mindmap.py build /projenizin/yolu -o mindmap-out --docs --cache --lang tr
pip install -e . && mindmap build .   # `mindmap build .` kısayolu
```

## IDE ve AI Ajan Entegrasyonu

* **Skill kurulumu:**
  ```bash
  mindmap install-skill                              # -> ./.agents/skills/mindmap-design
  mindmap install-skill --agent antigravity --global # -> ~/.gemini/config/skills/mindmap-design (ayrıca: claude, cursor)
  uvx --from mindmap-design mindmap install-skill --agent antigravity --global
  ```
* **MCP sunucusu** (`mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff`, `mindmap_audit`):
  ```json
  {
    "mcpServers": {
      "mindmap-design": {
        "command": "uvx",
        "args": ["--from", "mindmap-design", "mindmap-mcp"],
        "env": { "MINDMAP_MCP_ROOT": "/projelerinizin/ust/dizini" }
      }
    }
  }
  ```
* **MCP'siz dokümanlar (`--docs`):** `docs/modules/<modül>/` altında `@` ile bağlanabilen `README.md`, `files.md`, `graph.md` ve `schema.md` üretir.
* **Promptlar ve sözleşmeler:** [`AGENTS.md`](AGENTS.md) ve [`docs/prompts.md`](docs/prompts.md). `mindmap-out/` dizinini `.gitignore` dosyasına ekleyin.

## Ölçüm Özeti

1.073 dosyalı, 10.609 sembollü (25 modüllü) Python + TS kod tabanında (`~4 karakter ≈ 1 token`, `3.000` token temel istem):

| Görev | Tam Dosya (Ham / Küm.) | MCP (Ham / Küm.) | Tam Dosyaya Göre |
| :-- | :-- | :-- | :-- |
| Etki analizi | 5t · `38.932` / `173.378` | 1t · `938` / `3.938` | **-%98 / -%98** |
| Derin inceleme | 4t · `31.654` / `132.805` | 1t · `1.614` / `4.614` | **-%95 / -%96** |
| Modül triyajı | 3t · `16.367` / `42.146` | 1t · `1.751` / `4.751` | **-%89 / -%89** |
| Keşif + sağlık | 5t · `24.813` / `96.378` | 1t · `567` / `3.567` | **-%98 / -%96** |

* MCP çıktıları çağrı başına 16.000 karakterle (`~4k` token) sınırlandırılır ve çoklu inceleme bütçesini böler.
* Hedefli satır dilimine karşı hedefi bilinen görevlerde kümülatif tasarruf **%65–88** bandındadır; küçük tek dosya düzenlemelerinde doğrudan okuma daha pratiktir.
* Yeniden üretmek için: `python benchmarks/token_bench.py --repo . --markdown` (çıktı: [`benchmarks/results_self.json`](benchmarks/results_self.json)).

## Projenize uyarlayın

```bash
mindmap init /projenizin/yolu && mindmap build /projenizin/yolu --lang tr
```

```json
{
  "name": "Mağazam",
  "lang": "tr",
  "modules": [
    { "title": "Ödeme", "desc": "Sepet, ödeme, sipariş", "include": ["src/odeme/*", "web/src/sepet/*"] },
    { "title": "Katalog", "include": ["src/katalog/*"] }
  ]
}
```

Modüle girmeyen dosyalar *Shared & Unassigned* altında toplanır. Test dosyaları `--include-tests` verilmeden gizlenir. Örnek/fikstür klasörleri (`examples`, `fixtures`, `testdata`, `third_party`, …) atlanıp bildirilir; `vendor`, `node_modules`, `dist`, `venv` sessizce hariç tutulur. `mindmap.config.json` içinde `"respect_gitignore": true` veya `"unexclude_dirs"` ile override edebilirsiniz. Ayrıntılar: [`docs/reference.md`](docs/reference.md).

## Komutlar

| Komut | Özet |
| :-- | :-- |
| `mindmap build` | Tara → `code_graph.json`, `index.html`, `architecture.html`, `static_findings.{md,json}` (`--docs`, `--cache`, `--no-html`, `--mindmap`, `--scope`, `--reviews`, `--report`, `--plan`, `--hotspots`, `--lang`) |
| `mindmap merge` | Taslak + mimari spec (+ isteğe bağlı akış) → tek HTML |
| `mindmap flow` | Visustin tarzı CFG + statik bayraklar + AI prompt |
| `mindmap report` | Bağımsız Markdown veya HTML denetim raporu (`--plan`) |
| `mindmap audit` | Yapısal graf tanılaması (SPOF, darboğaz, MST, kör noktalar) |
| `mindmap diff` | Git-diff etki, `orphaned_symbols`, `side_effect_warnings`, `--declared` |
| `mindmap diff-arch` | Anlık görüntü farkı (Tarjan SCC döngüleri, kenar, karmaşıklık) |
| `mindmap query` | `callers`, `callees`, `deps`, `file`, `search`, `overview`, `trace`, `tests_for`, `subclasses`, `dead_code` |
| `mindmap install-skill` | `agents`, `antigravity`, `claude` veya `cursor` için skill kurulumu |
| `mindmap init / scan / render / archmap` | Başlangıç config, yalnızca tarama, Markdown zihin haritası, manuel spec |

## Markdown taslak sözdizimi

```markdown
# Ana Konu
## Dal
- Yaprak kavram #focal
  > "Yan panelde gösterilen alıntı veya açıklama."
  [Related: Başka Dal]
  - Alt ayrıntı
```

## Örnekler

* `examples/self-demo/` — GitHub Pages canlı demosunu besleyen öz-denetim çıktısı.
* `examples/open-webui-demo/` — 605 dosyalık `open-webui` mimari inceleme demosu.
* `examples/ai_systems_architecture.*` — Elle yazılmış Markdown zihin haritası.
* `examples/sample-shop/` — Çoklu yığın test fikstürü.

## Güvenlik ve gizlilik

* Statik tarayıcı dosyaları yalnızca metin olarak okur; kodu çalıştırmaz ve sembolik bağları izlemez.
* Üretilen HTML çevrimdışıdır, çıktıyı kaçışlar ve MCP yollarını `MINDMAP_MCP_ROOT` / `--root` ile sınırlar (`*` devre dışı bırakır).
* Yayınlamadan önce dosya yollarını ve docstring'leri kontrol edin.

## Geliştirme

```bash
python -m unittest discover -s tests -v
```

Katkılar memnuniyetle karşılanır — [CONTRIBUTING.md](https://github.com/radpy-v4/mindmap-design/blob/master/CONTRIBUTING.md).

## Lisans

MIT - [LICENSE](LICENSE).