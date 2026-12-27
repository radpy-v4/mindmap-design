# Adım Adım Kullanım Rehberi

[English](workflow.md) · [Türkçe](workflow.tr.md) · [Promptlar](prompts.md) · [Referans](reference.md)

Bu rehber, hangi dosyanın CLI tarafından, hangisinin AI ajanı tarafından üretildiğini karıştırmadan **neyi hangi sırayla çalıştıracağınızı** gösterir.

---

## 0. Amacınızı Seçin (10 Saniyelik Yönlendirici)

| Ne yapmak istiyorsunuz? | Buradan başlayın |
| :--- | :--- |
| **Yabancı bir projeyi sıfır token ile anlamak** | Yalnızca **1. Adım** → `mindmap-out/index.html` ve `mindmap-out/docs/README.md` dosyalarını açın |
| **Kod değiştirmeden önce etki alanını görmek** | **1. Adım**'ı bir kez çalıştırın → **4. Adım**'ı kullanın (`query callers`, `tests_for`, `diff`) |
| **AI ile gerçek hata avı ve düzeltme planı çıkarmak** | Sırasıyla **1. Adım → 2. Adım → 3. Adım**'ı izleyin |

---

## 1. Adım — Tokensiz İlk Tarama (CLI)

Proje kök dizininde şu komutu çalıştırın:

```bash
mindmap build . -o mindmap-out --lang tr --docs --cache
```

*(Çok büyük repolarda tek bir alt sistemi taramak için `--scope <modül|glob>` ekleyebilirsiniz.)*

**Ne üretir? (Tamamen yerel, 0 AI token):**

- `mindmap-out/index.html` — Çevrimdışı 3 sekmeli Stüdyo (`1` Zihin Haritası · `2` Mimari Harita · `3` Kod Akışı).
- `mindmap-out/code_graph.json` — `mindmap query`, `diff` ve MCP tarafından kullanılan sembol/import/çağıran grafı.
- `mindmap-out/static_findings.md` ve `static_findings.json` — *Hata riski adayları* ve *Bakım sinyalleri* olarak ayrılmış **doğrulanmamış** statik sinyaller.
- `mindmap-out/docs/` — Herhangi bir AI IDE'de `@` ile verebileceğiniz modül bazlı Markdown dokümanları (`README.md`, `files.md`, `graph.md`, `schema.md`).

> **Önemli:** 1. Adım `reviews.json` dosyasını **üretmez**. Statik bayraklar kesin hata değil, incelenecek *adaylardır*; gerçek hata doğrulaması 2. Adım'da yapılır.

---

## 2. Adım — AI İncelemesi (`reviews.json` Üretimi)

Şimdi AI kodlama ajanınızın (Antigravity, Claude Code, Cursor, Codex vb.) adayları gerçek kod satırlarında doğrulayıp `reviews.json` dosyasını yazmasını sağlayın.

- **MCP kuruluysa (önerilen, en düşük token maliyeti):**
  Ajanınıza şunu yazın:
  > *"`mindmap_findings` ve `mindmap_review_context` kullanarak `<modül_veya_klasör>` içindeki hata-riski adaylarını gerçek kod satırlarında doğrula; `bug` / `risk` / `ok` kararlarını birebir `before` kod kanıtlarıyla `reviews.json` dosyasına yaz."*
- **MCP kurulu değilse (`--docs` ile kademeli okuma):**
  Ajanınıza `mindmap-out/static_findings.md` dosyasını ve ilgili `mindmap-out/docs/modules/<modül>/README.md` özetini gösterip aday fonksiyonları doğrulamasını ve `reviews.json` yazmasını isteyin.

*(Hazır kopyala-yapıştır promptlar: [`docs/prompts.md`](prompts.md). Karar şeması: [`skills/mindmap-design/references/review-contract.md`](../skills/mindmap-design/references/review-contract.md).)*

---

## 3. Adım — HTML Stüdyoya Gömme ve Düzeltme Planı (CLI)

**Yalnızca `reviews.json` oluşturulduktan sonra** `mindmap build` komutunu `--reviews` ile tekrar çalıştırın:

```bash
mindmap build . -o mindmap-out --lang tr --docs --cache \
  --reviews reviews.json \
  --strict-reviews \
  --report mindmap-out/audit_report.md \
  --plan
```

**Ne günceller?**

- Her kararı gerçek kodla doğrular (`--strict-reviews` uydurma sembolleri, yanlış satır numaralarını veya eşleşmeyen `before` kesitlerini yakalar).
- `🔴` / `🟡` / `✅` karar rozetlerini doğrudan `mindmap-out/index.html` içindeki 3 sekmeye gömer.
- `mindmap-out/audit_report.md` dosyasına en güvenli düzeltme sırasını gösteren topolojik planı (`--plan`) yazar.

---

## 4. Adım — Günlük Düzenleme ve Regresyon Döngüsü

`code_graph.json` hazır olduktan sonra değişiklik yaparken minimum tokenla güvenli ilerleyin:

```bash
# Bir sembolü veya dosyayı değiştirmeden önce — kimler çağırıyor, hangi testler kapsıyor?
mindmap query callers <Sembol>   -g mindmap-out/code_graph.json
mindmap query tests_for <Sembol> -g mindmap-out/code_graph.json

# Değişiklik sonrası — HTML üretmeden grafı saniyeler içinde tazele
mindmap build . -o mindmap-out --cache --no-html

# Git diff etki alanını ve mimari regresyonları kontrol et
mindmap diff . --base HEAD [--declared SembolA,dosya_b.py]
mindmap diff-arch onceki-out mindmap-out --fail-on-regression
```

---

## Sık Düşülen 3 Hata

1. **İlk çalıştırmada doğrudan `--reviews reviews.json` vermek:**
   `error: Reviews path not found: reviews.json` hatası 2. Adım'ın henüz yapılmadığını gösterir. Önce `--reviews` olmadan 1. Adım'ı çalıştırın, AI ajanına `reviews.json` yazdırın, sonra 3. Adım'a geçin.
2. **`static_findings.md` satırlarını kesin hata sanmak:**
   `SWALLOWED_EXCEPTION` veya `INCONSISTENT_RETURN` gibi bayraklar bilinçli fallback olabilir. Aksiyon almadan önce gerçek kodu okuyun (veya AI'ya `mindmap_review_context` ile doğrulatın).
3. **Büyük repolarda `--cache` veya `--scope` kullanmamak:**
   Hızlı artımlı yenileme için `--cache`, yalnızca `code_graph.json` / `docs/` tazelemek için `--no-html`, tek bir alt sistemi incelerken `--scope <modül>` kullanın.
