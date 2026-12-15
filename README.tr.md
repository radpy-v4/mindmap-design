<div align="center">

# 🧠 MindMap Design
### **Kendi projenizin** interaktif zihin haritası ve mimari haritası
**Tek komut. Tek dosyalık HTML. Sunucu yok, bulut yok, bağımlılık yok.**

[English](README.md) · [Türkçe](README.tr.md)

</div>

---

## Ne yapar?

Herhangi bir kod tabanını gösterin, iki çevrimdışı HTML dosyası alın:

| Çıktı | İçerik |
| :-- | :-- |
| `mindmap.html` | `proje → modüller → dosyalar → sınıf / fonksiyonlar`; katlanabilir, aranabilir (Ctrl+K); docstring'ler yan panelde kaynak alıntısı olarak görünür |
| `architecture.html` | modüller katmanlara (sunum / uygulama / domain / veri / araçlar) yerleşir; bağımlılık okları, detay çekmecesi ve adım adım *bağımlılık turu* |

Ayrıca **herhangi bir Markdown taslağını** (araştırma notu, makale, plan) zihin haritasına çevirir.

Desteklenen diller: Python (kesin, AST), JavaScript / TypeScript (iyi), Go, Java, Kotlin, C#, Rust, PHP, Ruby (kabaca). `CREATE TABLE` içeren SQL dosyaları, hangi modülün hangi tabloları kullandığını göstermek için kullanılır.

## Hızlı başlangıç

```bash
git clone https://github.com/radpy-v4/mindmap-design.git && cd mindmap-design
python mindmap.py build /projenizin/yolu -o mindmap-out --docs --lang tr
```

`mindmap-out/mindmap.html` ve `mindmap-out/architecture.html` dosyalarını tarayıcıda açın. Yalnızca Python 3.9+ gerekir.

`mindmap` komutu olarak kurmak için: `pip install .` → `mindmap build .`

Demo: `python mindmap.py build examples/sample-shop -o /tmp/shop`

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

Hiçbir modülün almadığı dosyalar *Shared & Unassigned* modülüne düşer. Ayrıntılar: [`docs/reference.md`](docs/reference.md).

## Komutlar

| Komut | Amaç |
| :-- | :-- |
| `mindmap build [dizin] -o çıktı [--docs] [--refresh-readmes] [--cache] [--lang tr]` | tara → taslak → `index.html` (birleşik) + `mindmap.html` + `architecture.html` (+ 4 dosyalı doküman, + JSON) |
| `mindmap merge taslak.md spec.json [--flow dosya.py] -o studio.html` | Zihin Haritası + Mimari Harita (+ isteğe bağlı Kod Akışı) tek birleşik HTML'de |
| `mindmap flow dosya.py [fn] -o flow.html [--json]` | Visustin tarzı akış diyagramı + statik hata bayrakları + AI hata analizi promptu |
| `mindmap query <callers\|deps\|file> <hedef> [-g code_graph.json]` | sembol çağıranları, dosya bağımlılıkları veya dosya özeti sorgusu |
| `mindmap init [dizin]` | başlangıç `mindmap.config.json` yazar |
| `mindmap scan [dizin] -o graph.json` | yalnızca tara |
| `mindmap render taslak.md -o harita.html` | Markdown → zihin haritası |
| `mindmap archmap spec.json -o harita.html` | elle yazılmış mimari spec → harita |

## Örnekler

`examples/sample-shop/` küçük bir demo projedir; üretilen çıktılar `examples/sample-shop-out/` içindedir.

**MCP sunucusu** (MCP destekli IDE/ajanlar): `python -m mindmap_design.mcp_server` komutu `mindmap_build`, `mindmap_query`, `mindmap_flow` araçlarını sunar.

## Güvenlik ve gizlilik

* Tarayıcı dosyaları **yalnızca metin olarak okur**; kodunuzu çalıştırmaz, sembolik bağları izlemez.
* Üretilen HTML tamamen çevrimdışıdır ve tüm başlık/docstring/dosya adlarını kaçışlar.
* Çıktı, projenizin dosya yollarını ve docstring'lerini içerir; paylaşmadan önce gözden geçirin.

## Lisans

MIT - [LICENSE](LICENSE).
