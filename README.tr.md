<div align="center">

# 🧠 MindMap Design
### **Kendi projenizin** interaktif zihin haritası ve mimari haritası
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
python mindmap.py build examples/sample-shop -o mindmap-out --lang tr
```

Tarayıcıda `mindmap-out/index.html` dosyasını açın (`1` Zihin Haritası · `2` Mimari Harita · `3` Kod Akışı). Yalnızca **Python 3.9+** gerekir.

## 3 Temel Kullanım Senaryosu

> İlk kez mi kullanıyorsunuz? Neyi hangi sırayla çalıştıracağınızı görmek için [Adım Adım Kullanım Rehberi (`docs/workflow.tr.md`)](docs/workflow.tr.md) dosyasına bakın (`build` → AI `reviews.json` → `--reviews --plan` → günlük `query`/`diff` döngüsü).

1. **Kod tabanını çevrimdışı anlama:** `mindmap build . -o mindmap-out --docs --cache` tek dosyada 3 sekmeli Stüdyo (`index.html`), modül bazlı Markdown dokümanları ve `code_graph.json` üretir (`code_graph.json` her derlemede yazılır; `--cache` `scan_cache.json` + git-blob içerik hash'i ile artımlı taramayı açar, `--no-html` ise HTML üretmeden grafı/dokümanları saniyenin altında yeniler).
2. **Düzenlemeden önce etki alanını kontrol etme:** `mindmap query callers <Sembol>` / `tests_for` / `trace` (veya MCP üzerinden `mindmap_query`) değişiklik öncesi etki yarıçapını çıkarır.
3. **Mimari denetim ve AI ile hata avı (3 adımlı akış):** `mindmap audit` SPOF, darboğaz ve kör noktaları bulur; **(1)** `mindmap build . -o mindmap-out --lang tr --docs --cache` sıfır token ile **bakım sinyallerini** (`HIGH_COMPLEXITY`, `DEEP_NESTING`) ve **doğrulanmamış hata-riski adaylarını** (`SWALLOWED_EXCEPTION`, `UNREACHABLE_CODE`, `INFINITE_LOOP_RISK`, `FINALLY_OVERRIDES_EXIT`, `INCONSISTENT_RETURN`, `MUTABLE_DEFAULT_ARG`) `static_findings.md` dosyasına çıkarır; **(2)** AI inceleme katmanı (`mindmap_review_context`) gerçek kod satırlarını doğrulayıp `reviews.json` dosyasını yazar; **(3)** *AI `reviews.json` ürettikten sonra* `mindmap build --reviews reviews.json --report audit_report.md --plan --strict-reviews` çalıştırılarak kararlar HTML'e ve düzeltme planına gömülür (`mindmap diff-arch` döngü/karmaşıklık regresyonlarını yakalar).

## Ne yapar?

Herhangi bir kod tabanını gösterin; tek bir **3 sekmeli çevrimdışı HTML stüdyosu** (`index.html`) ve ayrı dosyalar alın:

| Çıktı | İçerik |
| :-- | :-- |
| `index.html` | Birleşik 3 sekmeli stüdyo (`1` Zihin Haritası · `2` Mimari Harita · `3` Kod Akışı) — `?` hızlı rehber/lejand, tıklanabilir `1–3` kısayolları, görünümler arası derinleşme ve ortak Koyu/Açık tema |
| `mindmap.html` | `proje → modüller → dosyalar → sınıf / fonksiyonlar`; katlanabilir (büyük repolarda kademeli açılım), aranabilir (`Ctrl+K`), `★` hub ve `🔴`/`🟡` AI karar rozetleri, kaynak alıntısı + **AI Bağlamı Kopyala** |
| `architecture.html` | katmanlı modüller (büyük repolarda üst klasör ayrımı ve `80+` modülde katlanabilir klasör kümelemesiyle), bağımlılık ve SQL/API köprü okları, Renk Lejandı, `Katmanlar ▾` & **Tanı Modu** kadranları, detay çekmecesi ve adım adım *Bağımlılık* & *Düzeltme Sırası* turları |
| `mindmap flow <dosya.py>` | 3 panelli VS Code tarzı Kod Akışı (`Çekirdek→UI` Dosya Kuyruğu + `ÇEKİRDEK / SERVİS / YAPRAK` rolleri, `Uyarılı \| Tümü` fonksiyon filtresi, tıklanan uyarıya odaklanan CFG kamerası, açık çekirdek bağımlılığı bandı, AI kararları & senkron kod) + **AI Hata Analizi Kopyala** |
| `static_findings.md` | Projedeki **tüm** statik sinyaller **Hata riski adayları** ve **Bakım sinyalleri** olarak ayrılmış tabloda (Kod Akışı haritası uyarılı/hata-riskli adaylara öncelik vererek ilk 20 benzersiz Python dosyasını gömer). *Doğrulanmamış adaylar*: gerçek hata doğrulaması AI inceleme katmanına (`reviews.json` / `audit_report.md`) aittir |

Ayrıca **herhangi bir Markdown taslağını** (araştırma notu, makale, plan) zihin haritasına çevirir.

Desteklenen diller: **Python-öncelikli** (derin AST sembol/import/rota çıkarımı, Visustin tarzı kontrol akışı diyagramları, statik risk bulguları ve MCP akış analizi), JavaScript / TypeScript (regex tabanlı semboller, importlar ve rotalar) ve Go, Java, Kotlin, C#, Rust, PHP, Ruby (hafif dizin ve sembol haritalama). `CREATE TABLE` içeren SQL dosyaları, hangi modülün hangi tabloları kullandığını göstermek için kullanılır.

### Demo ve Ekran Görüntüleri (1.000+ Dosyalık Sentetik Python + TypeScript Projesi)

<div align="center">

![MindMap Design Tanıtım — 1.000+ Dosyalık Proje](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/demo.gif)

*1.019 dosya ve 3.751 sembol içeren sentetik proje üzerinde çevrimdışı 3 sekmeli stüdyo turu (`1` Zihin Haritası → `2` Mimari Harita + Düzeltme Turu ve Tanılama Modu → `3` 3 Panelli Kod Akışı → Tema Senkronizasyonu).*

</div>

| Zihin Haritası (`Ctrl+K` Arama ve Kaynak Paneli) | Mimari Harita (Düzeltme Turu, Tanılama Modu ve Odak) | 3 Panelli Kod Akış Diyagramı (`Çekirdek→UI` Gezgini ve CFG) |
| :---: | :---: | :---: |
| ![Zihin Haritası](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/synthetic-mindmap.png) | ![Mimari Harita](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/synthetic-architecture.png) | ![Kod Akışı](https://raw.githubusercontent.com/radpy-v4/mindmap-design/master/docs/images/synthetic-flow.png) |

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
| `mindmap build [dizin] -o çıktı [--docs] [--refresh-readmes] [--cache] [--no-html] [--scope mod\|glob] [--reviews reviews.json\|reviews/] [--plan] [--hotspots N] [--lang tr]` | tara → `code_graph.json` (her zaman yazılır) + `index.html` (birleşik) + `mindmap.html` + `architecture.html` + `static_findings.md` (+ 4 dosyalı doküman). `--cache` değişmeyen dosyaları `scan_cache.json` + içerik hash'i ile yeniden kullanır; `--no-html` HTML/akış olmadan grafı (+ dokümanları) hızlı yeniler; `--scope` dilimi `scopes/` altına yazar; `--reviews` *(AI `reviews.json` ürettikten sonra çalıştırılır)* tek dosya veya `reviews/` klasörünü salt-okunur birleştirir (`--plan` ile `--report` çıktısına topolojik düzeltme planı ekler) |
| `mindmap merge taslak.md spec.json [--flow dosya.py] -o studio.html` | Zihin Haritası + Mimari Harita (+ isteğe bağlı Kod Akışı) tek birleşik HTML'de |
| `mindmap flow dosya.py [fn] -o flow.html [--json]` | Visustin tarzı akış diyagramı + statik hata bayrakları + AI hata analizi promptu |
| `mindmap report reviews.json -o rapor.md [-p dizin] [--plan]` | yapılandırılmış Markdown denetim raporu (özet tablo + isteğe bağlı topolojik Mermaid/etki-matrisi düzeltme planı + bulgular + çözüm kodları) |
| `mindmap audit [dizin] [--scope ...] [--preset quick_triage\|strict_audit] [--json]` | deterministik yapısal graf tanılaması (SPOF, darboğazlar, MST, kör noktalar) |
| `mindmap diff [dizin] [--base HEAD] [--declared <hedefler>] [-g code_graph.json]` | git-diff etki ve kapsam sapması analizi: değişen semboller, çağıranlar, testler ve `in_scope`/`out_of_scope` kontrolü |
| `mindmap diff-arch <önce> <sonra> [--json] [--fail-on-regression]` | iki anlık görüntü arasında Tarjan SCC döngülerini, kenar ve karmaşıklık farklarını kıyaslar |
| `mindmap query <callers\|callees\|deps\|file\|search\|overview\|trace\|tests_for\|subclasses> [hedef] [-g code_graph.json] [--depth 1..5] [--lang en\|tr]` | çağıranlar, çağrılanlar, bağımlılıklar, dosya özeti, `fan_in` sıralı arama (`sym:`/`doc:`/`route:`/`table:`/`path:`), `graph_digest` içeren proje özeti, çok adımlı izleme, testler (barrel re-export dahil) veya alt sınıflar ve `did_you_mean` önerileri |
| `mindmap install-skill [dizin] [--agent agents\|antigravity\|claude\|cursor] [--global]` | paketlenmiş AI ajan skill'ini (`SKILL.md` + sözleşmeler) proje veya global skill klasörüne kurar |
| `mindmap init [dizin]` | başlangıç `mindmap.config.json` yazar |
| `mindmap scan [dizin] -o graph.json` | yalnızca tara |
| `mindmap render taslak.md -o harita.html` | Markdown → zihin haritası |
| `mindmap archmap spec.json -o harita.html` | elle yazılmış mimari spec → harita |

## Örnekler

`examples/sample-shop/` küçük bir demo projedir (`examples/sample-shop-out/`); `examples/open-webui-demo/` ise `open-webui/open-webui` (`8f8ff29`) üzerinden üretilmiş 605 dosyalık gerçek dünya canlı demosudur.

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

Gerçek **1.021 dosyalı, 10.473 sembollü bir Python + TypeScript kod tabanında** ölçülen değerler (`~4 karakter ≈ 1 token`; kümülatif bağlam `3.000` token temel istem varsayar):

| Görev | MCP Olmadan (Klasik Keşif) | `mindmap-design` MCP ile | Tasarruf (Ham / Kümülatif) |
| :-- | :-- | :-- | :-- |
| **Etki analizi** (merkezi metot çağıranları) | **5 tur** · `~78,9k` ham / `~226,8k` küm. tok *(tek başına grep: 315 satır / ~6,6k tok)* | **1 tur** (`mindmap_query`) · **`~551`** ham / **`~3,6k`** küm. tok | **-%99 / -%98** |
| **Derin kod inceleme** (1 karmaşık servis metodu) | **4 tur** · `~50,7k` ham / `~129,2k` küm. tok | **1 tur** (`mindmap_review_context`: dilim + çağıranlar + `[HUB]` kontratları + testler + CFG) · **`~4,0k`** ham / **`~7,0k`** küm. tok | **-%92 / -%95** |
| **Modül bug triyajı** (11 servis dosyası) | **3 toplu tur** · `~249,7k` ham / `~500,8k` küm. tok | **1 tur** (`mindmap_findings`) · **`~750`** ham / **`~3,8k`** küm. tok | **-%99 / -%99** |
| **Repo keşfi + yapısal sağlık** | **5 tur** · `~21,5k` ham / `~72,5k` küm. tok | **1 tur** (`overview` + `audit`) · **`~634`** ham / **`~3,6k`** küm. tok | **-%97 / -%95** |

* **Gerçek proje tam denetim kanıtı (sentetik değil):** Geliştirme aşamasındaki aynı 1.021 dosyalı gerçek projede **23 modülün tamamı** uçtan uca incelendi (**388 doğrulanmış karar**: 179 bug, 116 risk, 93 doğrulanan bilinçli tasarım) ve 0 hedef/satır doğrulama hatasıyla tek bir **3,76 MB** çevrimdışı `index.html` stüdyosuna gömüldü.
* **Yerleşik token korumaları:** Hem `content.text` hem `structuredContent` çağrı başına `16.000` karakterle (`~4k` token) sınırlandırılmıştır; çoklu sembol `mindmap_review_context` çağrıları kaynak satır bütçesini sembollere böler (`max(40, 240 // N)`); 7 araçlı MCP şeması kompakttır (toplam `~2,8k` token; Antigravity gibi tembel yükleyen istemcilerde açılış maliyeti `~35` token).
* **MCP gerektirmeyen kademeli dokümantasyon (`--docs`):** MCP kurulmasa bile `mindmap build --docs`, `docs/modules/<modül>/` altında her modül için `@` ile bağlanabilen 4 Markdown dosyası üretir: `README.md` (`~450` tok, giriş noktaları ve modül bağımlılıkları; elle eklenen notlar yeniden derlemede korunur), `files.md` (`~1,5k` tok, dosya boyutları + 1 satırlık özetler), `graph.md` (ana semboller, `dosya:satır` çağıranlar, SQL tabloları) ve `schema.md` (`CREATE TABLE` şemaları). Antigravity, Cursor, Copilot, Claude Code veya Codex gibi tüm IDE ajanlarında yalnızca gereken katmanı bağlamaya imkân verir.
* **Dürüst notlar:** Dosyayı baştan sona okumak yerine satır aralığı dilimleri okuyan bir ajan karşısında ham token tasarrufu %95+ yerine genellikle **%70–85** bandındadır (yine de **3–4 tur**, gecikme, düşünme tokenı ve bağlam bozulması tasarrufu sağlar). Prompt caching tekrarlı turların giriş maliyetini düşürse de daha az tur toplam faturalanan çağrıyı azaltır. Düzenleyeceğiniz 50 satırlık tek bir dosyayı zaten biliyorsanız doğrudan okuyup düzenleyin; `mindmap-design` asıl farkını **100–5.000+ dosyalı repolarda** etki analizi, kod inceleme, bug triyajı ve keşifte gösterir.
* **Kendi ortamınızda yeniden üretin:** [`benchmarks/token_bench.py`](benchmarks/token_bench.py) betiği hem **Tam Dosya** hem **Hedefli Satır Dilimi (Targeted-Slice)** tabanlarına karşı gerçek MCP çıktılarını ölçer (`python benchmarks/token_bench.py --repo . --markdown`, `python benchmarks/token_bench.py --markdown` veya `--repo /open-webui/yolu`); ham sonuçlar [`benchmarks/results_self.json`](benchmarks/results_self.json) ve [`benchmarks/results_synthetic_1020.json`](benchmarks/results_synthetic_1020.json) dosyalarındadır (bu reponun kendisinde hedefli satır dilimi tabanına karşı dahi **-%74 ile -%85** ham, **-%73 ile -%84** kümülatif tasarruf; tur sayıları görev başına modellenmiş sabit iş akışıdır, karakter/token hacimleri ise doğrudan repo ve canlı MCP çıktıları üzerinden ölçülmüştür).

## Güvenlik ve gizlilik

* Tarayıcı dosyaları **yalnızca metin olarak okur**; kodunuzu çalıştırmaz, sembolik bağları izlemez.
* Üretilen HTML tamamen çevrimdışıdır ve tüm başlık/docstring/dosya adlarını kaçışlar.
* MCP sunucusu `project`, `output` ve `file` yollarını varsayılan olarak geçerli çalışma dizinine (veya `--root` / `MINDMAP_MCP_ROOT` dizinine) sınırlar; devre dışı bırakmak için `--root *` geçin veya `MINDMAP_MCP_ROOT=*` ayarlayın.
* Çıktı, projenizin dosya yollarını ve docstring'lerini içerir; paylaşmadan önce gözden geçirin.

## Lisans

MIT - [LICENSE](https://github.com/radpy-v4/mindmap-design/blob/master/LICENSE). Katkıda bulunmak için: [CONTRIBUTING.md](https://github.com/radpy-v4/mindmap-design/blob/master/CONTRIBUTING.md).
