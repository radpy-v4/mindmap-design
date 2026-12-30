<div align="center">

# 🧠 MindMap Design
### **Kendi projenizin** interaktif mimari haritası, kod akış diyagramı ve denetim raporu stüdyosu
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

Tarayıcıda `mindmap-out/index.html` dosyasını açın (`1` Mimari Harita · `2` Kod Akışı · `3` Denetim Raporu — doğrudan `mindmap-design`'ın kendi mimarisi üzerinde!). Yalnızca **Python 3.9+** gerekir.

## 3 Temel Kullanım Senaryosu

> İlk kez mi kullanıyorsunuz? Neyi hangi sırayla çalıştıracağınızı görmek için [Adım Adım Kullanım Rehberi (`docs/workflow.tr.md`)](docs/workflow.tr.md) dosyasına bakın (`build` → AI `reviews.json` → `--reviews --plan` → günlük `query`/`diff` döngüsü).

1. **Kod tabanını ve canlı iş akışlarını çevrimdışı anlama:** `mindmap build . -o mindmap-out --lang tr --docs --cache` tek dosyada 3 sekmeli Stüdyo (`index.html`: `1` **`▶️ Mevcut Akış`** turlarıyla Mimari Harita · `2` 3 Panelli Kod Akışı · `3` Etkileşimli Denetim Raporu), modül bazlı Markdown dokümanları ve `code_graph.json` üretir (`--cache` `scan_cache.json` + git-blob içerik hash'i ile artımlı taramayı açar, `--no-html` ise HTML üretmeden grafı/dokümanları saniyenin altında yeniler).
2. **Düzenleme öncesi/sonrası etki alanı ve 3 katmanlı ölü kod kontrolü:** `mindmap query callers <Sembol>` / `tests_for` / `trace` / `dead_code` (veya MCP üzerinden `mindmap_query`) çağıran etki yarıçapını çıkarır ve doğrudan çağrısı görünmeyen sembolleri AST `dosya:satır` kanıtıyla **Gerçekten Hiç Çağrılmayanlar**, **Yalnızca Testte Çağrılanlar** ve **Dinamik Referans / Callback (Canlı)** olarak 3 sınıfa ayırır; `mindmap diff` ise kapsam sapmasını (`--declared`), değişen dosyalardaki `orphaned_symbols` yetim sembollerini ve üst katman hata yutma gölgelerini (`side_effect_warnings`) yakalar.
3. **Tam şeffaflıkla mimari denetim ve AI hata avı (3 adımlı akış):** `mindmap audit` SPOF, darboğaz ve kör noktaları bulur; **(1)** `mindmap build . -o mindmap-out --lang tr --docs --cache` sıfır token ile **doğrulanmamış hata-riski adaylarını** (`high/medium/low` risk seviyeli `SWALLOWED_EXCEPTION`, `UNREACHABLE_CODE`, `INFINITE_LOOP_RISK`, `FINALLY_OVERRIDES_EXIT`, `INCONSISTENT_RETURN`, `MUTABLE_DEFAULT_ARG`) ve tekilleştirilmiş **`KK × Derinlik × Satır` Pragmatik Refaktör Matrisini** çıkarır; **(2)** AI ajanı `mindmap_findings` (`unreviewed_only=True`, sıfır örnekleme) + `mindmap_review_context` ile gerçek satırları okuyup `bug`, `risk` veya `ok` kararlarını `reviews.json` dosyasına yazar; **(3)** *AI `reviews.json` ürettikten sonra* `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` çalıştırılarak eski/yeni kod çözümleri, topolojik düzeltme dalgaları, üst katman yan etki gölgeleri (`⚠️ Bayat ok`) ve **Karanlık Alan Muhasebesi (`açıklanan / toplam`)** hem `index.html` hem de `audit_report.md` (veya `.html`) içine gömülür.

## Ne yapar?

Herhangi bir kod tabanını gösterin; tek bir **3 sekmeli çevrimdışı HTML stüdyosu** (`index.html`) ve ayrı dosyalar alın:

| Çıktı | İçerik |
| :-- | :-- |
| `index.html` | Birleşik 3 sekmeli stüdyo (`1` 🏗️ Mimari Harita · `2` 🔀 Kod Akışı · `3` 📋 Denetim Raporu) — canlı `açıklanan / toplam` şeffaflık rozeti, `?` hızlı rehber, tıklanabilir `1–3` kısayolları, görünümler arası derinleşme ve ortak Koyu/Açık tema |
| `architecture.html` | Katmanlı modüller (`80+` modülde katlanabilir klasör kümelemesi, `Ctrl+K` modül ve ikincil dosya araması), bağımlılık ve SQL/API köprü okları, **`▶️ Mevcut Akış` canlı iş akışı senaryoları** (`Giriş -> Servis -> SQL Tablosu`), *Düzeltme Sırası* turu ve **Tanı Modu** kadranları |
| `mindmap flow <dosya.py>` | 3 panelli VS Code tarzı Kod Akışı (`Çekirdek→UI` Dosya Kuyruğu + `ÇEKİRDEK / SERVİS / YAPRAK` rolleri, Visustin CFG, sade Türkçe iş sonucu açıklamaları, `Yüksek Risk` / `✓ Açıklandı` / `? Açıklanmadı` etiketleri, **`📊 KK×Derinlik×Satır` Refaktör Matrisi**, AI kararları & senkron kod) + **AI Hata Analizi Kopyala** |
| `audit_report.md` / `.html` | `--report` veya `mindmap report` ile üretilir (ayrıca her zaman `index.html` 3. sekmesinde gömülüdür): **Denetim Şeffaflığı ve Karanlık Alan Muhasebesi**, **`--plan` Topolojik Düzeltme Dalgaları & Yan Etki Gölgeleri**, Eski/Yeni kod çözümleri, bilinçli tasarımlar (`ok`) ve Pragmatik Refaktör Matrisi |
| `static_findings.md` / `.json` | AI ajanları için projedeki **tüm** statik hata riski adayları, tekilleştirilmiş `KK × Derinlik × Satır` Refaktör Matrisi, döngüler ve mimari kural ihlalleri (`mindmap_findings` MCP aracı `offset`, `swallow_risk`, `min_loc`, `min_depth` ve `unreviewed_only` ile sayfalama yapar) |
| `mindmap.html` / `mindmap.md` | İsteğe bağlı NotebookLM tarzı kavram ve sembol ağacı — kod derlemelerinde yalnızca `--mindmap` bayrağı verildiğinde veya `mindmap render` / `mindmap merge` ile üretilir |

Ayrıca **herhangi bir Markdown taslağını** (araştırma notu, makale, plan) `mindmap render` ile zihin haritasına çevirir.

Desteklenen diller: **Python-öncelikli** (derin AST sembol/import/rota çıkarımı, Visustin tarzı kontrol akışı diyagramları, statik risk bulguları ve MCP akış analizi), JavaScript / TypeScript (regex tabanlı semboller, importlar ve rotalar) ve Go, Java, Kotlin, C#, Rust, PHP, Ruby (hafif dizin ve sembol haritalama). `CREATE TABLE` içeren SQL dosyaları, hangi modülün hangi tabloları kullandığını göstermek için kullanılır.

### Demo ve Ekran Görüntüleri (`mindmap-design`'ın Kendi Kendini Haritalaması ve Denetlemesi)

<div align="center">

![MindMap Design Tanıtım — Kendi Üzerinde Denetim](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/demo.gif)

*`mindmap-design`'ın kendi kod tabanı (58 dosya, 769 sembol, 4 katman) üzerinde çevrimdışı 3 sekmeli stüdyo turu (`1` Mimari Harita + Canlı Akış & Tanı Modu → `3` Etkileşimli Denetim Raporu → `2` Doğrudan İlgili Satıra Odaklanan 3 Panelli Kod Akışı → Açık Tema Senkronizasyonu).*

</div>

| 1 · Mimari Harita (`▶️ Mevcut Akış` Turu & Katmanlar) | 2 · 3 Panelli Kod Akış Diyagramı (`Çekirdek→UI` & CFG) | 3 · Etkileşimli Denetim Raporu (Düzeltme Sırası & Diff) |
| :---: | :---: | :---: |
| ![Mimari Harita](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/architecture.png) | ![Kod Akışı](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/flow.png) | ![Denetim Raporu](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/report.png) |

## Hızlı başlangıç

```bash
python mindmap.py build /projenizin/yolu -o mindmap-out --docs --cache --lang tr
```

`mindmap` komutu olarak kurmak için: `pip install .` → `mindmap build .`

## Projenize uyarlayın

Otomatik gruplama klasör yapınızdan çalışır (`src/` gibi sarmalayıcı klasörler atlanır). Kontrolü almak için:

```bash
mindmap init /projenizin/yolu      # algılanan modüllerle mindmap.config.json yazar
# başlıkları, açıklamaları, glob'ları düzenleyin
mindmap build /projenizin/yolu --lang tr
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

Hiçbir modülün almadığı dosyalar *Shared & Unassigned* modülüne düşer. Test dosyaları (`tests/`, `test_*.py`, `*.test.ts`, …) grafikte indekslenir ancak varsayılan olarak harita ve statik bulgulardan gizlenir (`--include-tests` ile açılır). Taranan kökün altındaki örnek/veri klasörleri (`examples`, `example`, `samples`, `fixtures`, `testdata`, `test_data`, `third_party`) varsayılan olarak atlanır ve çıktıda bildirilir (`Skipped sample/fixture dirs: …`; `vendor`, `node_modules`, `dist`, `venv` gibi derleme/bağımlılık klasörleri ise her zaman sessizce hariç tutulur). Varsayılan hariç tutulan klasörleri geri açmak için `mindmap.config.json` içinde `"unexclude_dirs": ["examples", "env"]` veya `.gitignore` kuralları için `"respect_gitignore": true` kullanılabilir (eski sürümlerde bilinmeyen anahtarlar `unknown key` hatası verir). Ayrıntılar: [`docs/reference.md`](docs/reference.md).

## Komutlar

| Komut | Amaç |
| :-- | :-- |
| `mindmap build [dizin] -o çıktı [--docs] [--refresh-readmes] [--cache] [--no-html] [--mindmap] [--scope mod\|glob] [--reviews reviews.json\|reviews/] [--report rapor.md\|.html] [--plan] [--hotspots N] [--lang tr]` | tara → `code_graph.json` (her zaman yazılır) + `index.html` (`Mimari · Kod Akışı · Denetim Raporu`) + `architecture.html` + `static_findings.{md,json}` (+ 4 dosyalı doküman; `--mindmap` ile ek olarak `mindmap.{html,md}`). `--cache` değişmeyen dosyaları `scan_cache.json` + içerik hash'i ile yeniden kullanır; `--no-html` HTML/akış olmadan grafı (+ dokümanları) hızlı yeniler; `--scope` dilimi `scopes/` altına yazar; `--reviews` tek dosya veya `reviews/` klasörünü salt-okunur birleştirir (`--plan` topolojik düzeltme dalgaları ve yan etki gölgelerini ekler) |
| `mindmap merge taslak.md spec.json [--flow dosya.py] -o studio.html` | Zihin Haritası + Mimari Harita (+ isteğe bağlı Kod Akışı) tek birleşik HTML'de |
| `mindmap flow dosya.py [fn] -o flow.html [--json]` | Visustin tarzı akış diyagramı + statik hata bayrakları + AI hata analizi promptu |
| `mindmap report reviews.json -o rapor.md\|.html [-p dizin] [--plan]` | yapılandırılmış Markdown veya bağımsız etkileşimli HTML denetim raporu (kapsam muhasebesi + topolojik düzeltme sırası & yan etki gölgeleri + eski/yeni kod çözümleri + refaktör matrisi) |
| `mindmap audit [dizin] [--scope ...] [--preset quick_triage\|strict_audit] [--json]` | deterministik yapısal graf tanılaması (SPOF, darboğazlar, MST, kör noktalar) |
| `mindmap diff [dizin] [--base HEAD] [--declared <hedefler>] [-g code_graph.json]` | git-diff etki ve güvenlik analizi: değişen semboller, çağıranlar, testler, değişen dosyalardaki `orphaned_symbols` yetim semboller, üst katman hata yutma `side_effect_warnings` gölgeleri ve `--declared` kapsam kontrolü |
| `mindmap diff-arch <önce> <sonra> [--json] [--fail-on-regression]` | iki anlık görüntü arasında Tarjan SCC döngülerini, kenar ve karmaşıklık farklarını kıyaslar |
| `mindmap query <callers\|callees\|deps\|file\|search\|overview\|trace\|tests_for\|subclasses\|dead_code> [hedef] [-g code_graph.json] [--depth 1..5] [--lang en\|tr]` | çağıranlar, çağrılanlar, bağımlılıklar, dosya özeti, `fan_in` sıralı arama (`sym:`/`doc:`/`route:`/`table:`/`path:`), `graph_digest` içeren proje özeti, çok adımlı izleme, testler (barrel re-export dahil), alt sınıflar veya AST kanıtlı 3 katmanlı `dead_code` (`unreferenced` / `test_only` / `dynamic_callbacks`; `--offset` ile sayfalı, `--reviews` / `--unreviewed-only` ile inceleme durumuna duyarlı) ve `did_you_mean` önerileri |
| `mindmap install-skill [dizin] [--agent agents\|antigravity\|claude\|cursor] [--global]` | paketlenmiş AI ajan skill'ini (`SKILL.md` + sözleşmeler) proje veya global skill klasörüne kurar |
| `mindmap init [dizin]` | başlangıç `mindmap.config.json` yazar |
| `mindmap scan [dizin] -o graph.json` | yalnızca tara |
| `mindmap render taslak.md -o harita.html` | Markdown → zihin haritası |
| `mindmap archmap spec.json -o harita.html` | elle yazılmış mimari spec → harita |

## Örnekler

`examples/self-demo/` doğrudan `mindmap-design`'ın kendi kendini haritalayıp denetlediği canlı vitrin çıktısıdır (GitHub Pages kök Canlı Demosunu besler); `examples/open-webui-demo/` ise `open-webui/open-webui` (`8f8ff29`) üzerinden üretilmiş 605 dosyalık gerçek dünya demosudur (`examples/sample-shop/` çoklu yığın birim testi fikstürü olarak korunur).

**AI ajan skill'i:** Ajanın 2 aşamalı inceleme/haritalama iş akışını kendisinin çalıştırması için paketle gelen skill'i tek komutla kurabilirsiniz:

```bash
mindmap install-skill                              # -> ./.agents/skills/mindmap-design
mindmap install-skill --agent antigravity --global # -> ~/.gemini/config/skills/mindmap-design (ayrıca: claude, cursor)
```

**MCP sunucusu** (MCP destekli IDE/ajanlar): `python -m mindmap_design.mcp_server` (veya PyPI üzerinden `uvx --from mindmap-design mindmap-mcp`) komutu `outputSchema` / `structuredContent` tipli JSON çıktısıyla 7 aracı sunar: `mindmap_build`, `mindmap_query`, `mindmap_flow`, `mindmap_findings`, `mindmap_review_context`, `mindmap_diff` ve `mindmap_audit`. Global IDE yapılandırmalarında sunucu proje klasörünüzün içinde başlamayabileceği için `MINDMAP_MCP_ROOT` tanımlayın (veya `args` içinde `"--root", "/projelerinizin/ust/dizini"` geçin):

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

**En iyi sonuç için prompt örnekleri:** [`docs/prompts.md`](docs/prompts.md) — kopyala-yapıştır keşif, etki analizi ve HTML raporlu bug-hunt örnekleri:
* *"Bu repoyu `mindmap_build` (`lang='tr'`) ile haritala ve döngüsel bağımlılıkları özetle."*
* *"`X` üzerinde değişiklik yapmadan önce `mindmap_query` (`callers`, `tests_for`) ile etki alanını göster."*
* *"`<modül>` içindeki darboğazları mindmap-design ile araştır; bulguları `reviews.json` dosyasına yaz ve `mindmap_build` (`report='mindmap-out/audit_report.md'`) ile HTML çıktısını üret."*

## Token Verimliliği ve Ölçümler (MCP + `--docs`)

Büyük ajanlı oturumlarda asıl token maliyeti tek bir araç çağrısı değil, **çok turlu kör keşiftir** (`grep` → tüm dosyayı aç → tekrar `grep` → DB/altyapı dosyalarını aç → testleri bul); konuşma geçmişi her turda yeniden gönderildiği için maliyet tur sayısının karesiyle ($O(T^2)$) büyür.

Geliştirme aşamasındaki **1.073 dosyalı, 10.609 sembollü (25 modüllü) gerçek bir Python + TypeScript kod tabanında** ölçülen değerler (`~4 karakter ≈ 1 token`; kümülatif bağlam `3.000` token temel istem varsayar; *t* = tur):

| Görev | Tam Dosya Tabanı (Ham / Küm.) | Hedefli Satır Dilimi (Ham / Küm.) | `mindmap-design` MCP (Ham / Küm.) | Tam Dosyaya Göre (Ham / Küm.) | Dilime Göre (Ham / Küm.) |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Etki analizi** (merkezi çağıranlar) | 5t · `38.932` / `173.378` | 4t · `7.412` / `32.213` | 1t (`mindmap_query`) · **`938`** / **`3.938`** | **-%98 / -%98** | **-%87 / -%88** |
| **Derin kod inceleme** (1 karmaşık sembol) | 4t · `31.654` / `132.805` | 4t · `1.285` / `16.050` | 1t (`mindmap_review_context`) · **`1.614`** / **`4.614`** | **-%95 / -%96** | **+%26 / -%71** |
| **Modül bug triyajı** (15 dosya) | 3t · `16.367` / `42.146` | 3t · `2.264` / `13.698` | 1t (`mindmap_findings`) · **`1.751`** / **`4.751`** | **-%89 / -%89** | **-%23 / -%65** |
| **Repo keşfi + yapısal sağlık** | 5t · `24.813` / `96.378` | 3t · `6.462` / `22.409` | 1t (`overview` + `audit`) · **`567`** / **`3.567`** | **-%98 / -%96** | **-%91 / -%84** |
| **Hedef keşfi + inceleme** (bilinmeyen hedef) | 2t · `29.697` / `35.737` | 2t · `972` / `7.012` | 2t · **`1.669`** / **`7.724`** | **-%94 / -%78** | **+%72 / +%10** |

* **Gerçek proje tam denetim kanıtı (sentetik değil):** Geliştirme aşamasındaki aynı gerçek projede (1.021 dosya aşamasında) **23 modülün tamamı** uçtan uca incelendi (**388 doğrulanmış karar**: 179 bug, 116 risk, 93 doğrulanan bilinçli tasarım) ve 0 hedef/satır doğrulama hatasıyla tek bir **3,76 MB** çevrimdışı `index.html` stüdyosuna gömüldü.
* **Yerleşik token korumaları:** Hem `content.text` hem `structuredContent` çağrı başına `16.000` karakterle (`~4k` token) sınırlandırılmıştır; çoklu sembol `mindmap_review_context` çağrıları kaynak satır bütçesini sembollere böler (`max(40, 240 // N)`); 7 araçlı MCP şeması kompakttır (toplam `~2,7k` token; Antigravity gibi tembel yükleyen istemcilerde açılış maliyeti `~35` token).
* **MCP gerektirmeyen kademeli dokümantasyon (`--docs`):** MCP kurulmasa bile `mindmap build --docs`, `docs/modules/<modül>/` altında her modül için `@` ile bağlanabilen 4 Markdown dosyası üretir: `README.md` (`~450` tok, giriş noktaları ve modül bağımlılıkları; elle eklenen notlar yeniden derlemede korunur), `files.md` (`~1,5k` tok, dosya boyutları + 1 satırlık özetler), `graph.md` (ana semboller, `dosya:satır` çağıranlar, SQL tabloları) ve `schema.md` (`CREATE TABLE` şemaları). Antigravity, Cursor, Copilot, Claude Code veya Codex gibi tüm IDE ajanlarında yalnızca gereken katmanı bağlamaya imkân verir.
* **Dürüst notlar:** Dosyayı baştan sona okumak yerine satır aralığı dilimleri okuyan bir ajan karşısında hedefi bilinen görevlerde kümülatif tasarruf **%65–88** bandındadır (**2–4 tur**, gecikme, düşünme tokenı ve bağlam bozulması tasarrufu sağlar); `mindmap_review_context` tek turda çağıranları, `[HUB]` kontratlarını, testleri ve CFG'yi bir arada döndürdüğü için ham çıktısı dilim okumaya göre biraz büyük (`+%26`) olabilse de 3 tur azalttığı için kümülatifte **-%71** tasarruf sağlar. Tek bir bilinmeyen hedefin keşfinde (`Hedef keşfi + inceleme`), ön bağlam yüklemesi nedeniyle dilim okumaya göre ham/kümülatif maliyet biraz daha yüksek (`+%72` / `+%10`) çıkabilir. Prompt caching tekrarlı turların giriş maliyetini düşürse de daha az tur toplam faturalanan çağrıyı azaltır. Düzenleyeceğiniz 50 satırlık tek bir dosyayı zaten biliyorsanız doğrudan okuyup düzenleyin; `mindmap-design` asıl farkını **100–5.000+ dosyalı repolarda** etki analizi, kod inceleme, bug triyajı ve keşifte gösterir.
* **Kendi ortamınızda yeniden üretin:** [`benchmarks/token_bench.py`](benchmarks/token_bench.py) betiği hem **Tam Dosya** hem **Hedefli Satır Dilimi (Targeted-Slice)** tabanlarına karşı gerçek MCP çıktılarını ölçer (`python benchmarks/token_bench.py --repo . --markdown`, `python benchmarks/token_bench.py --markdown` veya `--repo /open-webui/yolu`); ham sonuçlar [`benchmarks/results_self.json`](benchmarks/results_self.json) ve [`benchmarks/results_synthetic_1020.json`](benchmarks/results_synthetic_1020.json) dosyalarındadır (bu reponun kendisinde v2.7.1 itibarıyla etki analizi, derin inceleme, modül triyajı ve keşif görevlerinde hedefli satır dilimi tabanına karşı **-%42 ile -%86** ham, **-%74 ile -%85** kümülatif tasarruf; hedefi bilinmeyen keşif + inceleme: **-%2** ham / **-%49** kümülatif; tur sayıları görev başına modellenmiş sabit iş akışıdır, karakter/token hacimleri ise doğrudan repo ve canlı MCP çıktıları üzerinden ölçülmüştür).

## Güvenlik ve gizlilik

* Tarayıcı dosyaları **yalnızca metin olarak okur**; kodunuzu çalıştırmaz, sembolik bağları izlemez.
* Üretilen HTML tamamen çevrimdışıdır ve tüm başlık/docstring/dosya adlarını kaçışlar.
* MCP sunucusu `project`, `output` ve `file` yollarını varsayılan olarak geçerli çalışma dizinine (veya `--root` / `MINDMAP_MCP_ROOT` dizinine) sınırlar; devre dışı bırakmak için `--root *` geçin veya `MINDMAP_MCP_ROOT=*` ayarlayın.
* Çıktı, projenizin dosya yollarını ve docstring'lerini içerir; paylaşmadan önce gözden geçirin.

## Lisans

MIT - [LICENSE](https://github.com/radpy-v4/mindmap-design/blob/master/LICENSE). Katkıda bulunmak için: [CONTRIBUTING.md](https://github.com/radpy-v4/mindmap-design/blob/master/CONTRIBUTING.md).
