# MindMap Design — Kurulumdan Son Çıktıya Uçtan Uca Kullanım Rehberi

[English](workflow.md) · [Türkçe](workflow.tr.md) · [Promptlar](prompts.md) · [Referans](reference.md)

`mindmap-design`, herhangi bir kod tabanını veya Markdown taslağını **hiçbir dış kütüphaneye ihtiyaç duymadan** (yalnızca Python `3.9+` standart kütüphanesiyle) tarayıp **tamamen çevrimdışı çalışan etkileşimli HTML haritalara**, **modül bazlı Markdown dokümanlara** ve **kanıtlı AI denetim raporlarına** dönüştüren statik analiz ve görselleştirme aracıdır.

> [!IMPORTANT]
> **Üç Temel Güvenlik ve Şeffaflık İlkesi**
> 1. **Kodu asla çalıştırmaz:** Tarayıcı kaynak dosyaları yalnızca düz metin olarak okur (`import` veya `exec` yapmaz) ve sembolik kısayolları (`symlink`) asla takip etmez.
> 2. **%100 çevrimdışı HTML üretir:** Üretilen HTML dosyalarında hiçbir CDN, dış font veya ağ çağrısı yoktur; gömülen tüm başlık, dosya adı ve kod metinleri HTML kaçışından (`escape`) geçirilir.
> 3. **Karanlık alan bırakmaz ve niyet uydurmaz:** Araç kullanıcının geçmişte ne istediğini tahmin etmeye çalışmaz; **mevcut kodun bugün gerçekte ne yaptığını** sade bir dille gösterir ve AI incelemesinde henüz açılıp açıklanmamış tek bir uyarı bile varsa sayısını şeffafça raporlar.

---

## 0. Hızlı Yönlendirici (Amacınıza Göre Nereden Başlamalısınız?)

| Ne yapmak istiyorsunuz? | İzlenecek yol |
| :--- | :--- |
| **Projeyi sıfır AI token ile anlamak ve akışları görmek** | **Aşama 1** (Kurulum) → `mindmap build . -o mindmap-out --lang tr --docs --cache` → **Aşama 6** (`index.html` ve `docs/README.md`) |
| **Kod değiştirmeden önce etki alanını ve ölü kodları görmek** | Bir kez `build` alın → **Aşama 4** (`query callers`, `tests_for`, `dead_code`, `diff`) |
| **AI ile sıfır karanlık alanlı hata avı ve düzeltme planı çıkarmak** | **Aşama 3** (İlk tarama) → **Aşama 5** (`reviews.json` üretimi + `--reviews --strict-reviews --plan`) → **Aşama 6** |

```mermaid
flowchart TD
    A["1. Kurulum & Bağlantı (CLI / Skill / MCP Sunucusu)"] --> B["2. Yapılandırma (Otomatik Algılama veya mindmap.config.json)"]
    B --> C["3. Statik Tarama Motoru (scanner.py -> code_graph.json + scan_cache.json)"]
    C --> D["4. Modül & Katman Gruplama (modules.py + diagnostics.py)"]
    C --> E["5. Python AST Akış & Döngü Analizi (flow.py + complexity.py -> static_findings.json)"]
    C --> F["6. Anlık Graf Sorguları & 3 Katmanlı Ölü Kod Tespiti (query/ + dead_code.py)"]
    E --> G["7. İlk Çıktı: 3 Sekmeli index.html + static_findings.md + docs/"]
    G --> H["8. AI İnceleme Döngüsü (mindmap_findings + mindmap_review_context -> reviews.json)"]
    H --> I["9. Doğrulama & Planlama (--strict-reviews --plan -> Yan Etki Gölgeleri & Dalga Sırası)"]
    I --> J["10. Nihai Çıktı: Gömülü Kararlı index.html + audit_report.md + diff Kontrolü"]
```

---

## Aşama 1: Kurulum ve AI Ajan Entegrasyonu

`mindmap-design` sıfır dış bağımlılığa (`dependencies = []` — [`pyproject.toml`](../pyproject.toml)) sahip olduğu için yalnızca **Python 3.9 veya üzeri** yeterlidir.

### 1.1. CLI Kurulum Seçenekleri

| Kullanım Senaryosu | Komut | Açıklama |
| :--- | :--- | :--- |
| **Kurulumsuz (Klon içinden doğrudan)** | `python mindmap.py build <proje_yolu> -o mindmap-out` | Sisteme hiçbir paket kurmadan [`mindmap.py`](../mindmap.py) giriş noktasıyla çalışır. |
| **Standart CLI Kurulumu** | `pip install .` | `mindmap` ve `mindmap-mcp` komutlarını aktif sanal ortama (`venv`) tanımlar. |
| **Geliştirici (Düzenlenebilir) Kurulum** | `pip install -e .` | Kodda yaptığınız değişiklikler yeniden kurulum gerekmeden anında `mindmap` komutuna yansır. |
| **PyPI / `uvx` ile Tek Seferlik Çalıştırma** | `uvx --from mindmap-design mindmap build .` | Paketi kalıcı kurmadan izole ortamda çalıştırır. |

### 1.2. AI Kodlama Ajanı Yeteneği (`SKILL.md`) Kurulumu

Antigravity, Cursor, Claude Code veya Codex gibi ajanların `mindmap-design` iş akışını (önce etki analizi, sıfır örnekleme ile inceleme, `reviews.json` kanıt sözleşmesi) kendiliğinden uygulaması için paket içindeki yetenek dosyaları ([`skills/mindmap-design/SKILL.md`](../skills/mindmap-design/SKILL.md)) tek komutla kurulur:

```bash
# Yalnızca mevcut çalışma alanına kurar (./.agents/skills/mindmap-design)
mindmap install-skill

# Antigravity global yetenek klasörüne kurar (~/.gemini/config/skills/mindmap-design)
mindmap install-skill --agent antigravity --global

# Diğer ajan hedefleri: claude, cursor, agents
mindmap install-skill --agent cursor --global
```

### 1.3. MCP Sunucusu (`mindmap-mcp`) Kurulumu

MCP destekli IDE'lerde ajanların kabuk komutu çalıştırmadan doğrudan yapılandırılmış JSON (`structuredContent`) ile kod grafını sorgulaması için [`mindmap_design/mcp_server.py`](../mindmap_design/mcp_server.py) kullanılır:

```json
{
  "mcpServers": {
    "mindmap-design": {
      "command": "uvx",
      "args": ["--from", "mindmap-design", "mindmap-mcp"],
      "env": { "MINDMAP_MCP_ROOT": "/projelerinizin/ust/klasoru" }
    }
  }
}
```

*(Yerel kurulumda `"command": "mindmap-mcp"` ve `"args": ["--root", "/projelerinizin/ust/klasoru"]` olarak da tanımlanabilir.)*

> [!NOTE]
> **Kök Dizin Sınırlandırması (`--root` / `MINDMAP_MCP_ROOT`):** MCP sunucusu güvenlik gereği yalnızca başlatıldığı klasör (veya `--root` / `MINDMAP_MCP_ROOT` ile izin verilen üst klasör) altındaki dosyaları okur ve yazar. Sınırlamayı tamamen kapatmak için `--root *` verilebilir.

---

## Aşama 2: Proje Yapılandırması (`mindmap init` ve `mindmap.config.json`)

Herhangi bir ayar dosyası **yazmadan** doğrudan `mindmap build <proje>` çalıştırabilirsiniz. Araç klasör yapısına bakarak (`src/` gibi sarmalayıcı kökleri atlayıp) modülleri ve mimari katmanları otomatik çıkarır.

Özel kontrol istediğinizde taslak yapılandırmayı üretmek için:

```bash
mindmap init <proje_dizini>
```

Bu komut proje kökünde `mindmap.config.json` (veya `.mindmap.json`) oluşturur ([`mindmap_design/config.py`](../mindmap_design/config.py)). Bilinmeyen anahtarlar sessizce yutulmaz, yazım hatalarını yakalamak için hata fırlatır.

| Ayar Anahtarı | Varsayılan | Görevi |
| :--- | :--- | :--- |
| `name`, `version`, `description` | Klasör adı | HTML başlıklarında ve dokümanlarda görünen proje kimliği. |
| `lang` | `"en"` | `"tr"` verildiğinde tüm HTML arayüzü, uyarı sonuçları ve raporlar Türkçe üretilir. |
| `include` / `extensions` | Tüm proje | Taranacak alt klasörler ve dosya uzantıları (`.py`, `.ts`, `.js`, `.sql`, `.go`, `.java`, `.kt`, `.cs`, `.rs`, `.php`, `.rb`). |
| `exclude_dirs` / `unexclude_dirs` | Standart dışlamalar | `.git`, `node_modules`, `venv`, `dist`, `build` ile kök altındaki `examples`, `fixtures`, `testdata` varsayılan olarak atlanır. Varsayılan bir klasörü geri açmak için `"unexclude_dirs": ["examples"]` kullanılır. |
| `respect_gitignore` | `false` | `true` yapıldığında projenin `.gitignore` kurallarına uyan dosyalar taramadan dışlanır. |
| `modules` | Otomatik | `{ "id", "title", "desc", "include": [...], "exclude": [...], "rules": [...] }` listesi. Otomatik modda `40` dosyayı (`max_auto_module_files`) aşan alt klasörler özyinelemeli olarak alt modüllere bölünür. |
| `layers` | Otomatik | Modülleri `Sunum (UI/API)`, `Uygulama (Servis)`, `Alan (Domain)`, `Kalıcılık (DB/Repo)`, `Araçlar` katmanlarına yerleştirir. |
| `forbid_deps` / `allowed_deps` | `{}` | Katman/modül sınır kuralları (ör. `"ui": ["persistence"]` ile arayüzün doğrudan veritabanı katmanını import etmesini yasaklama). `--fail-on-arch-violations` ile CI'da hata döndürür. |
| `schema_files` / `api_prefixes` | `*schema*.sql` | SQL `CREATE TABLE` şemalarını ve istemci-sunucu HTTP API köprülerini eşleştirir. |
| `max_hotspots` | `20` | Kod Akışı (`Flow Map`) sekmesine gömülecek öncelikli benzersiz Python dosyası sayısı (dosya başına en kritik `8` fonksiyon; `static_findings.md` ise sınır olmadan **tüm** bayrakları yazar). |
| `include_tests` / `test_patterns` | `false` | Test dosyaları kod grafına (`tests_for` sorguları için) her zaman kaydedilir; haritalarda ve statik bulgularda ise yalnızca `--include-tests` verildiğinde gösterilir. |

*(Tüm yapılandırma anahtarlarının tam referansı: [`docs/reference.md`](reference.md).)*

---

## Aşama 3: İçeride Ne Çalışıyor? (Tarama ve Analiz Motoru)

`mindmap build` çalıştırıldığında arka planda sırasıyla beş deterministik motor devreye girer:

### 3.1. Çok Dilli Statik Kod Grafı Motoru ([`scanner.py`](../mindmap_design/scanner.py))
- **Python (`.py`, `.pyw`):** Standart `ast` modülüyle sınıflar, metotlar, fonksiyonlar, dekoratörler, `self.alan` tip çıkarımları, FastAPI/Flask/Django rotaları (`@app.post(...)`), içe aktarımlar ve fonksiyon çağrıları tam satır aralıklarıyla çıkarılır.
- **JavaScript / TypeScript (`.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`):** Parantez/süslü parantez derinliğini izleyen durum makineli ayrıştırıcıyla sınıflar, fonksiyonlar, Express rotaları, `tsconfig.json` yol takma adları ve `fetch`/`axios` API çağrıları çözülür.
- **Diğer Diller & SQL:** Go, Java, Kotlin, C#, Rust, PHP ve Ruby için sembol/import haritalaması; `.sql` dosyalarından ise `CREATE TABLE` şemaları ve hangi kod dosyasının hangi tabloya dokunduğu (`shared_table` köprüleri) çıkarılır.
- **Hız ve Önbellek (`--cache`):** Her derlemede `code_graph.json` üretilir. `--cache` verildiğinde ek olarak `scan_cache.json` tutulur; değişmeyen dosyalar `mtime_ns + boyut` ve `git-blob` içerik özetiyle milisaniyeler içinde yeniden kullanılır. `2.000+` dosyalık ilk soğuk taramalarda otomatik olarak çok çekirdekli `ProcessPoolExecutor` devreye girer.

### 3.2. Çağrı Çözümleme Hassasiyeti (`callers_by_id`)
Aynı isimli metotların (`OrderRepo.save` ile `Cache.save`) birbirine karışmaması için her sembole `<dosya>::<Sinif.metot>` kimliği verilir ve çağrılar üç güven düzeyine ayrılır:
- **`exact`:** İçe aktarım, sınıf örneği veya `self`/`cls` üzerinden hedefi kesin kanıtlanmış çağrı.
- **`name-only`:** Alıcı tipi statik olarak bilinemeyen ancak proje sembolüyle eşleşen çağrı.
- **`ambiguous`:** `x.get()`, `x.update()` gibi yerleşik Python veri tipleriyle (`dict`, `list`, `str`) çakışan belirsiz çağrılar (yanlış pozitif üretmemek için gizlenir ve sayacı tutulur).

### 3.3. Python Kontrol Akışı (CFG), Döngü ve Darboğaz Motoru ([`flow.py`](../mindmap_design/flow.py), [`complexity.py`](../mindmap_design/complexity.py))
Her Python fonksiyonunun Visustin tarzı karar/döngü/hata akış grafiği çıkarılır ve sinyaller **iki ayrı kategoriye** bölünür:

#### A) Hata Riski Adayları (`bug_risk` — 7 Bayrak)
Her bayrak hem teknik kodu hem de kod bilmeyen bir uzmanın anlayacağı **sade iş sonucunu (`human_impact`)** taşır:

| Bayrak Kodu | Sade İş Etkisi (`--lang tr`) | Özel AST Detayı |
| :--- | :--- | :--- |
| `UNREACHABLE_CODE` | Bu adım bir çıkışın (`return`/`raise`/`break`) arkasında kaldığı için gerçek çalışmada hiç devreye girmez. | Kesin ölü dal (`error` seviyesi). |
| `INFINITE_LOOP_RISK` | Döngünün görünür bir çıkış koşulu yok; işlemi kilitleyebilir. | `except` / `match` içindeki çıkışları ve `yield` üreteçlerini doğru tanır. |
| `ONE_ITERATION_LOOP` | Bu döngü daha ilk öğede işlemden çıkıyor; listedeki kalan öğelere hiç bakmaz. | CFG'de sıfır `loop_back` kenarı (`continue` dahil) olduğunu doğrular; `yield` üreteçlerini, `while False:` dallarını ve tek satırlık `for k, v in d.items(): return k, v` kalıbını hariç tutar. |
| `FINALLY_OVERRIDES_EXIT` | Temizlik (`finally`) bloğu önceki sonucu ezer ve oluşmuş hataları sessizce yok sayar. | Tam `try_line..try_end_line` aralığını kaydeder. |
| `SWALLOWED_EXCEPTION` | Bu adımda hata çıkarsa sistem durmaz; hatayı gizleyip sonraki adıma devam eder. | AST gövdesine göre **`high`** (geniş `Exception` + DB/dosya yazma veya durum değişimi), **`medium`**, **`low`** (`close()`/`int()` gibi dar temizlik) risk derecesine ayrılır; iç içe `try` bloklarını izole eder. |
| `INCONSISTENT_RETURN` | Bazı durumlar veri dönerken bazı durumlar sessizce boş (`None`) döner. | Açık değer dönüşü ile son satırdan düşmeyi karşılaştırır. |
| `MUTABLE_DEFAULT_ARG` | Varsayılan koleksiyon (`[]`, `{}`) çağrılar arasında ortak kullanılır; önceki işlemin verisi sızabilir. | Konumsal ve `kwonly` argümanları tarar. |

#### B) Bakım Sinyalleri, Döngü Darboğazları ve Pragmatik Refaktör Matrisi (`KK × Derinlik × Satır`)
- **`QUADRATIC_LOOP_RISK` (`complexity.py` + 1-hop `code_graph.json` yayılımı):** 4 kanıt sınıflı koleksiyon takibi (`dyn_list`, `const_seq`, `fast_lookup`, `unknown`) ve amortize iki-gösterge (`two-pointer`) `while` kontrolü sayesinde `set`, `dict`, `deque`, sabit literaller ve kayan pencerelerde sıfır gürültü üretir. Kanıtlanmış döngü içi doğrusal işlemleri (`x in dyn_list`, `list.pop(0)` / `insert(0, ...)`, `list.remove/index`, `sorted()` / `.sort()` ve dış koleksiyonla çağrılan 1-hop dosyalar arası doğrusal yardımcıları) `trap_kind` ve hazır çözüm ipucu (`hint`: `deque.popleft()`, `set`) ile işaretler; `bug_risk` denetim kapsamını veya yapısal refaktör matrisini şişirmez.
- **`HIGH_COMPLEXITY` (`KK >= 10`) ve `DEEP_NESTING` (`Derinlik >= 4`):** Aynı fonksiyon iki bayrağı birden tetiklediğinde fonksiyon bazında tekilleştirilir ve çalışan düz kodu gereksiz bölme baskısından korumak için **3 kümeye** ayrılır:
1. 🔴 **Derin Monolit (`monolith` — `350+` satır ve yüksek `KK × Derinlik`):** Aktif yapısal refaktör hedefi.
2. 🟡 **Yoğun Mantık (`dense` — `< 350` satır, `KK >= 10` veya `Derinlik >= 4`):** Erken dönüş (`guard clause`) ve birim testi adayı.
3. ⚪ **Uzun ama Düz Akış (`flat_long` — `170–349` satır, `Derinlik <= 3`):** Ardışık form/doğrulama adımları gibi çalışan düz kod; aktif refaktör listesini şişirmemek için bilinçli olarak ayrılır.

### 3.4. Yapısal Graf Teşhisi ([`diagnostics.py`](../mindmap_design/diagnostics.py))
- **Döngüsel Bağımlılıklar:** Tarjan SCC algoritmasıyla hem dosya hem modül döngülerini (`A -> B -> A`) bulur.
- **SPOF ve Köprüler:** Koptuğunda mimariyi ikiye bölen tek hata noktası modülleri ve köprü kenarları çıkarır.
- **Darboğazlar ve Omurga:** Brandes arasındalık merkeziliği (`betweenness centrality`) ve Maksimum Yayılan Ağaç (`MST`) ana omurgasını hesaplar.
- **Kör Noktalar:** Çok yerden çağrılan (`hub`) ama hiç testi olmayan dosyaları ve izole dosyaları yakalar.

### 3.5. AST Kanıtlı 3 Katmanlı Ölü Kod Sınıflandırıcısı ([`dead_code.py`](../mindmap_design/query/dead_code.py))
Doğrudan `fn()` çağrısı görünmeyen sembolleri tek torbaya atmak yerine proje dosyalarının AST ağacını tarayarak kanıtlı 3 sınıfa ayırır:
1. **Gerçekten Hiç Çağrılmayanlar (`unreferenced`):** Üretimde `0` çağrı, `0` callback/sözlük/`@property` referansı, testlerde `0` çağrı (öz-özyinelemeli ölü fonksiyonları ve yalnızca `__init__.py` içinde yeniden dışa aktarılan ölü sembolleri de yakalar).
2. **Üretimde Ölü, Yalnızca Testte Çağrılanlar (`test_only`):** Üretim kodunda hiçbir referansı kalmamış, yalnızca eski testlerin hayatta tuttuğu semboller (hangi `test_dosyasi:satir` tarafından çağrıldığıyla birlikte).
3. **Dinamik Referans / Callback / Kanca — Canlı (`dynamic_callbacks`):** Sözlük/tablo değerleri (`HANDLERS = {"x": fn}`), callback argümanları (`connect(self.kaydet)`, `Depends(fn)`, `set_defaults(func=...)`), gerçekten okunan `@property` metotları, çerçeve dekoratörleri (`@field_validator`, `@abstractmethod`, `@fixture`, `@pyqtSlot`), çağrılan üst sınıf metot ezmeleri (`overrides`), sınıf hiyerarşisi ve mixin üzerinden yapılan çok biçimli `nesne.metot()` çağrıları, dış `Q*` sınıflarından türeyen sınıflardaki Qt/PySide6 sanal metotları (`paint`, `sizeHint`, `eventFilter`, `rowCount`, `data` …), kayıt dekoratörleri (`@DatasetRegistry.register(...)`), `getattr` sabit/önek (`f"cmd_{x}"`) çağrıları ve `pyproject.toml` `[project.scripts]` girişleri — her biri `dosya:satır` kanıtıyla canlı olarak işaretlenir.

**Sıfır örneklemeli ölü kod incelemesi:** Tüm adayları `mindmap_query(kind="dead_code", reviews="reviews.json", unreviewed_only=True, offset=0, limit=100)` ile sayfa sayfa (`next_offset`) gezin; kararları `DEAD-UNREF-*` / `DEAD-TEST-*` (doğrulanmış ölü) veya `verdict: "ok"` ile `DEAD-OK-*` (`.ui`/config/dış import ile canlı) olarak yazın. Denetim Raporu'ndaki Ölü Kod kartı ham AST toplamı yerine **doğrulanmış (+N incelenmemiş aday)** gösterir.

---

## Aşama 4: Günlük Sorgulama, Etki Analizi ve 7 MCP Aracı

Kod değiştirmeden önce veya değişiklik sonrasında hem CLI hem de MCP üzerinden şu araçlar kullanılır:

### 4.1. MCP Araçları Özeti ([`mcp_server.py`](../mindmap_design/mcp_server.py))

| MCP Aracı | Salt Okunur mu? | Ne Zaman Kullanılır? |
| :--- | :---: | :--- |
| `mindmap_review_context` | Evet | `1..10` sembolü incelemeden önce: kaynak kod dilimini, sınıf sözleşmesini (`__init__`), çağıranları, alt `[HUB]` sözleşmelerini, ilgili testleri ve AST bayraklarını (`risk_tier`, `try -> ...`, `trap`, `hint`, `LOC`) **tek çağrıda** getirir. |
| `mindmap_query` | Evet | Tekil graf sorguları: `overview`, `callers`, `callees`, `trace` (`1..5` adım), `deps`, `file`, `search` (`sym:`, `doc:`, `route:`, `table:`, `path:`), `tests_for`, `subclasses` ve **`dead_code`**. |
| `mindmap_findings` | Evet | `mindmap_build` sonrası `static_findings.json` üzerinde AST'yi yeniden ayrıştırmadan filtreleme ve sayfalama (`scope`, `flag`, `swallow_risk`, `min_cc`, `min_loc`, `min_depth`, `unreviewed_only`, `offset`, `limit`) + **anlık kapsam muhasebesi (`coverage`)**. |
| `mindmap_flow` | Evet | Henüz `build` alınmamış tek bir `.py` dosyasının fonksiyon bazlı CFG ve statik bayrak özeti. |
| `mindmap_diff` | Evet | `git diff` değişikliklerinin hangi sembolleri, üst çağıranları ve testleri etkilediğini, ilan edilen kapsam dışına taşmayı (`declared`), değişen dosyalardaki **yetim sembolleri (`orphaned_symbols`)** ve **üst katman hata yutma gölgelerini (`side_effect_warnings`)** raporlar. |
| `mindmap_audit` | Evet | Yapısal mimari sağlık taraması (SPOF, köprüler, darboğazlar, döngüler, testsiz hub'lar ve `reviews.json` hayalet düğümleri). |
| `mindmap_build` | Hayır (Çıktı yazar) | HTML stüdyoyu, `docs/` modül dokümanlarını, `static_findings.{md,json}`, `code_graph.json` ve `audit_report.md` dosyalarını üretir veya günceller (`no_html=true` ile saniye altı başsız yenileme). |

### 4.2. Sık Kullanılan CLI Komutları

```bash
# 1. Tam derleme (Türkçe arayüz + modül dokümanları + artımlı önbellek)
mindmap build . -o mindmap-out --lang tr --docs --cache

# 2. Yalnızca tek bir modül veya glob dilimi için hızlı odaklı üretim
mindmap build . -o mindmap-out --scope services --lang tr --cache

# 3. Düzenleme öncesi etki, test ve 3 katmanlı ölü kod analizi
mindmap query callers OrderService.save -g mindmap-out/code_graph.json --lang tr
mindmap query tests_for OrderService.save -g mindmap-out/code_graph.json
mindmap query dead_code [klasör_veya_modül] -p . --lang tr
mindmap query dead_code -p . --reviews mindmap-out/reviews --unreviewed-only --offset 0 --limit 100 --lang tr

# 4. Tek bir Python dosyası için Visustin kontrol akışı HTML'i
mindmap flow services/assign.py -o assign_flow.html --lang tr

# 5. Değişiklik sonrası grafı başsız yenileme + yan etki gölgesi & yetim kod kontrolü
mindmap build . -o mindmap-out --cache --no-html
mindmap diff . --base HEAD --declared "OrderService.save" --lang tr

# 6. İki mimari anlık görüntü arasında döngü/karmaşıklık gerileme kontrolü (CI kapısı)
mindmap diff-arch eski-out mindmap-out --lang tr --fail-on-regression
```

---

## Aşama 5: Yaşayan AI İnceleme Döngüsü (`reviews.json`, Şeffaflık ve `--plan`)

`mindmap-design`, statik tarayıcının bulduğu **adaylar** ile insan/AI tarafından kaynak kodu okunarak doğrulanmış **kararları** kesin olarak birbirinden ayırır. *(Hazır kopyala-yapıştır istemler: [`docs/prompts.md`](prompts.md); karar şeması: [`skills/mindmap-design/references/review-contract.md`](../skills/mindmap-design/references/review-contract.md).)*

1. **Adım 1 — Sıfır Tokenlı Tarama:** `mindmap build` projedeki tüm adayları `static_findings.json` içine yazar. *(Bu adım `reviews.json` üretmez.)*
2. **Adım 2 — Sıfır Örnekleme ile İnceleme ve Tercüme:** AI ajanı `mindmap_findings(unreviewed_only=True, offset=0, limit=50)` (öncelikle `swallow_risk="high"`) ile sayfalar arasında ilerler, `mindmap_review_context` ile gerçek satırları okur ve mevcut kod davranışını `reviews.json` (veya `reviews/*.json` klasörü) içine yazar:
   - `"bug"` (🔴 Kritik Hata) ve `"risk"` (🟡 Orta Risk): Dosyadaki gerçek satırlarla birebir eşleşen `"before"` kod kanıtı zorunludur.
   - `"ok"` (✅ Bilinçli Tasarım / Doğrulanmış Güvenli): Statik tarayıcı uyardı ancak kod okunarak mevcut davranışın kasıtlı ve güvenli olduğu doğrulandı.
   - `"info"` (🟢 Bilgi / Not) veya `"kind": "gap"` (Eksik senaryo / hayalet düğüm).
   - Aynı fonksiyonda aynı bayraktan birden fazla varsa çakışmasız eşleşme için `"flag": "SWALLOWED_EXCEPTION"` ve `"line"` (veya `"occurrence": 1`) yazılır.
3. **Adım 3 — Sıkı Doğrulama, Karanlık Alan Muhasebesi ve Topolojik Plan:**

```bash
mindmap build . -o mindmap-out --lang tr --docs --cache \
  --reviews reviews.json --strict-reviews \
  --report mindmap-out/audit_report.md --plan
```

- **`--strict-reviews`:** `reviews.json` içindeki her kaydın dosya, satır, sembol hedefi ve `before` kod bloğunu gerçek kaynak kodla karşılaştırır; uydurma satır veya döngüsel `depends_on` varsa hata kodu `1` ile durur.
- **Karanlık Alan Muhasebesi (`Coverage Ledger`):** `300` hata adayının `40` tanesi incelenmişse sistem asla "proje temiz" demez; hem HTML üst çubuğunda hem de `audit_report.md` içinde **`40 / 300 (%13.3) açıklandı — 260 aday henüz AI tarafından açılıp açıklanmadı`** bilgisini bayrak bazında tablolar.
- **`--plan` Deterministik Düzeltme Planı ve Yan Etki Gölgeleri ([`remediation.py`](../mindmap_design/remediation.py)):**
  - Açık bulguları bağımlılık grafına göre **Dalga 1: Çekirdek `HUB` -> Dalga 2: `SERVICE` -> Dalga 3: `LEAF` (Arayüz)** sırasına dizer (önce temel sözleşme düzeltilir, sonra çağıranlar).
  - **Üst Katman Yan Etki Gölgesi Kontrolü:** Düzeltilecek veya `git diff` ile değiştirilen bir fonksiyonu çağıran üst fonksiyonlarda `SWALLOWED_EXCEPTION` veya `FINALLY_OVERRIDES_EXIT` varsa — üstteki fonksiyona daha önce `"ok"` verilmiş olsa bile — **`[BAYAT OK — yeniden doğrula]`** uyarısı üreterek yeni fırlatılacak hatanın üst katmanda sessizce yutulmasını önler.

---

## Aşama 6: Son Çıktılar (`mindmap-out/` Klasörü ve Okuma Rehberi)

Derleme tamamlandığında `mindmap-out/` altında üretilen her dosyanın görevi şudur:

| Çıktı Dosyası | Tür | İçeriği ve Amacı |
| :--- | :--- | :--- |
| **`index.html`** | Etkileşimli HTML Stüdyo | **Ana çıktı.** `1 · 🏗️ Mimari Harita`, `2 · 🔀 Kod Akışı` ve `3 · 📋 Denetim Raporu` görünümlerini tek bir çevrimdışı dosyada (`STUDIO_DATA` + `postMessage` mimarisiyle) birleştirir. |
| `architecture.html` | Bağımsız HTML | Yalnızca `1 · 🏗️ Mimari Harita` görünümü. |
| `mindmap.html` / `mindmap.md` | İsteğe Bağlı HTML & Taslak | Yalnızca `--mindmap` bayrağı verildiğinde (veya `mindmap render` / `mindmap merge` ile) üretilen arka plan `🧠 Zihin Haritası` çıktıları. |
| `code_graph.json` | Makine Grafı | Dosyalar, semboller, `callers_by_id`, SQL tabloları, rotalar ve bağımlılık kenarları (`query`, `diff`, `audit` bu dosyayı okur). |
| `scan_cache.json` | Artımlı Önbellek | Yalnızca `--cache` ile yazılır; sonraki derlemeleri saniye altına indirir. |
| `static_findings.md` | Markdown Tablo | AI ajanları için projedeki **tüm** doğrulanmamış hata riski adayları, `KK × Derinlik × Satır` refaktör matrisi, döngüler ve mimari kural ihlalleri. |
| `static_findings.json` | Makine İndeksi | Dosya tazelik damgalı (`file_stamps`) tam statik bulgu indeksi (`mindmap_findings` MCP aracı buradan sayfalama yapar). |
| **`audit_report.md` / `.html`** | Denetim Raporu | `--report` veya `mindmap report` ile üretilir (AI ajanları ve git için `.md`, bağımsız görsel paylaşım için `.html`): Özet + **Denetim Şeffaflığı** + **`--plan` Topolojik Düzeltme Planı & Yan Etki Gölgeleri** + Eski/Yeni Kod Çözümleri + Bilinçli Tasarımlar (`ok`) + Pragmatik Refaktör Matrisi. |
| `docs/README.md` ve `docs/modules/<id>/` | Modül Dokümanları | `--docs` ile her modül için 4 dosya: `README.md` (görev, giriş noktaları, kurallar — **elle yazılan notlar sonraki derlemelerde korunur**), `files.md`, `graph.md` (çağıranlar), `schema.md` (`CREATE TABLE` SQL şemaları). |
| `scopes/<slug>/` | Kapsam Dilimi | `--scope` verildiğinde kök `code_graph.json`'u bozmadan yalnızca seçilen modülün HTML ve raporlarını barındırır. |

### `index.html` 3 Sekmeli Görsel Stüdyoda Neler Var?

1. **Üst Çubuk (Topbar):**
   - `1` Mimari Harita · `2` Kod Akışı · `3` Denetim Raporu sekmeleri (klavyeden `1`, `2`, `3` tuşlarıyla anında geçiş; Python içermeyen projelerde `1` Mimari Harita · `2` Denetim Raporu).
   - **`🔍 Açıklanan / Toplam (%X)` Şeffaflık Rozeti:** `--reviews` gömüldüğünde sağ üstte görünür; kısmi denetim varsa kehribar rengiyle uyarır, tıklandığında doğrudan `3 · 📋 Denetim Raporu` sekmesindeki açıklanmamış adaylar bölümünü açar. (`--reviews` henüz verilmemişse üstte 3 adımlı inceleme rehber şeridi görünür.)
   - `🌓` Karanlık/Aydınlık tema senkronizasyonu ve `?` Hızlı Rehber.

2. **Sekme 1 — `🏗️ Mimari Harita` (Mezo / İş Akışı Görünümü):**
   - Katmanlı modül kartları (`80+` modüllü büyük depolarda açılır/kapanır üst klasör kümeleri, `Ctrl+K` ile modül ve ikincil dosya araması), bağımlılık okları ve çapraz yığın köprüleri (ortak SQL tablosu ve HTTP API okları).
   - **`▶️ Mevcut Akış` Senaryoları:** Koddaki gerçek API rotalarından ve giriş noktalarından başlayarak `Giriş -> Servis -> Veritabanı Tablosu` zincirini adım adım yürüten rehberli turlar. Her adımda mevcut kodun ne yaptığı, dokunduğu tablolar, varsa hata yutma/monolit uyarıları, tıklanabilir `❓` açıklanmamış aday rozetleri ve doğrudan ilgili fonksiyona atlayan **`🔀 Adımı Kod Akışında Aç`** düğmesi yer alır.
   - **`🐞 Düzeltme Turu` (`--plan` ile):** Açık hataları çekirdekten uç katmana doğru düzeltme sırasıyla gezdirir.
   - **`Teşhis Modu (Diagnostics)` & `Katmanlar (Overlays)`:** Tek tıkla SPOF (`!`), darboğaz (`⚡`), MST omurgası ve testsiz hub vurgularını harita üzerinde yakar.

3. **Sekme 2 — `🔀 Kod Akışı / Flow Map` (Mikro Görünüm — 3 Bölmeli):**
   - **Sol Bölme (`E` tuşu):** `Çekirdek -> Arayüz` (`HUB / SERVICE / LEAF`) sırasına dizilmiş dosya kuyruğu ve `Bayraklı | Tümü` fonksiyon listesi (`"ok"` verilen temiz fonksiyonlar kuyruğu tıkamamak için otomatik düşer).
   - **Orta Bölme:** Fonksiyonun Visustin kontrol akışı diyagramı (`BAŞLA`, karar baklavaları `True/False`, döngüler, `try/except`, kırmızı `ÖLÜ KOD` kutuları), üstte fonksiyonun gerçekte nereden tetiklendiğini gösteren **`📌 Çağıran Akışlar`** şeridi ve metrik rozetleri (`KK`, `Derinlik`, `Satır/LOC`, `AI` karar sayısı).
   - **Sağ Bölme (`P` tuşu):** Grafikle senkronize kaynak kodu (grafikteki kutuya tıklayınca ilgili kod satırına, koddaki satıra veya uyarıya tıklayınca grafikteki kutuya odaklanır), AI inceleme kararları ve her statik uyarının yanında **`Yüksek Risk`**, **`✓ Açıklandı` / `? Açıklanmadı`** rozetleri ile **sade Türkçe iş sonucu açıklaması**.
   - **`📊 KK×Derinlik Matrisi` Penceresi:** Üst çubuktaki düğmeden de açılabilen etkileşimli dağılım grafiği ve şeffaflık tablosu.

4. **Sekme 3 — `📋 Denetim Raporu` (İnsan Odaklı Şeffaflık & Çözüm Raporu):**
   - **İki Aşamalı Akıllı Görünüm:** Henüz `reviews.json` oluşturulmamışken bile ilk taramada bulunan hata adaylarını (`0 / N`), `KK × Derinlik × Satır` SVG dağılım grafiğini, döngü/kural ihlallerini ve tek tıkla **AI İnceleme İstemi Kopyala** düğmesini sunar; `--reviews` gömüldüğünde tam etkileşimli denetim panosuna dönüşür.
   - **KPI Kartları, Filtre Hapları ve `Ctrl+K` Arama:** `🔴 Kritik Hatalar`, `🟡 Orta Riskler`, `✅ Bilinçli Tasarım (ok)`, `❓ Açıklanmamış Adaylar` ve `🧱 Derin Monolit (350+ Satır)` kartlarına tıklayarak bölümleri anında filtreler.
   - **Tek Tıkla Görsel Geçiş:** Rapordaki herhangi bir bulgunun, yan etki gölgesinin (`⚠️ Bayat ok`), topolojik düzeltme adımının veya refaktör adayının konum düğmesine tıkladığınızda doğrudan **`2 · Kod Akışı`** içindeki ilgili fonksiyon diyagramına veya **`1 · Mimari Harita`** içindeki modül çekmecesine atlar.

> [!TIP]
> **Kim Nereden Başlamalı?**
> - **Kod bilmeyen saha / iş uzmanı:** `index.html` dosyasını açıp **`1 · Mimari Harita`** sekmesindeki **`▶️ Mevcut Akış`** turuyla yazılımın sahadaki süreci nasıl yürüttüğünü izler; **`3 · Denetim Raporu`** sekmesinden doğrulanmış riskleri, henüz incelenmemiş karanlık alanları ve iş etkilerini Markdown okumak zorunda kalmadan görsel kartlar üzerinden takip eder.
> - **Yazılımcı ve AI Ajanı:** Değişiklik öncesi `mindmap_query(callers / tests_for)`, denetimde `mindmap_findings` + `mindmap_review_context` -> `reviews.json` -> `mindmap build --strict-reviews --plan`, değişiklik sonrasında ise `mindmap_diff` (üst katman hata yutma gölgeleri + yetim sembol kontrolü) ve `mindmap_query(dead_code)` döngüsünü kullanır.

---

## Sık Düşülen 3 Hata

1. **İlk çalıştırmada doğrudan `--reviews reviews.json` vermek:**
   `error: Reviews path not found: reviews.json` hatası henüz AI inceleme dosyasının oluşturulmadığını gösterir. Önce `--reviews` olmadan `mindmap build` çalıştırın, AI ajanına adayları inceletip `reviews.json` yazdırın, ardından `--reviews` ile yeniden derleyin.
2. **`static_findings.md` satırlarını doğrudan kesin hata sanmak:**
   `SWALLOWED_EXCEPTION` veya `INCONSISTENT_RETURN` bilinçli bir geri dönüş (`fallback`) olabilir. Karar vermeden önce gerçek satırları okuyun (`mindmap_review_context`) ve bilinçli tasarımları `"ok"` olarak kaydedin ki karanlık alan sayacı sıfırlansın.
3. **Büyük repolarda `--cache`, `--no-html` veya `--scope` kullanmamak:**
   Hızlı artımlı derleme için `--cache`, yalnızca `code_graph.json` / `docs/` tazelemek için `--no-html`, tek bir alt sistemi incelerken `--scope <modül>` bayraklarını kullanın.
