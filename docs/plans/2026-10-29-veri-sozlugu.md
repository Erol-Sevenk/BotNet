# Plan — Veri Sözlüğü (TwiBot) (2026-10-29)

**Durum:** Onaylandı (2026-10-29). Önceki adımlar: [twibot-eda](2026-10-29-twibot-eda.md), [twibot-temizlik](2026-10-29-twibot-temizlik.md).

## Amaç
Erol'un tek başına okuyup TwiBot temiz katmanını kullanabileceği belge: `docs/veri-sozlugu.md` (GitHub'da Markdown). Yeni kod yok; ham satır yok (örnek değerler uydurma).

## Bölümler
1. **Erişim:** Drive yolları (`İŞLENMİŞ/twibot22_temiz/` …), DuckDB/pandas okuma örnekleri (kenarlar `hive_partitioning`).
2. **ID'ler:** `u/t/l/h` önekleri, hangi tabloda; iki sette aynı ID = aynı hesap.
3. **Tablo başına sütun sözlüğü:** `user`, `user_features`, `label`, `list`, `hashtag`, `twibot_ortak_hesap` — ad, tür, anlam, boş oranı (EDA + temizlik sayıları; TwiBot-20'de etiketli hesaplar), not.
4. **İlişki sözlüğü:** kaynak/hedef tipi, anlam ve yön, kenar sayısı. Yön TwiBot-22 makalesinden (arXiv 2206.04564) doğrulanır; `following`/`followers` örtüşmesi burada yorumlanır. Doğrulanamazsa "doğrulanmadı" yazılır.
5. **Kullanım uyarıları:** EDA raporunun 6 sonucu kısa; ayrıntı için bağlantı.
6. **Kapsam ve sürüm:** üreten betikler ve commit'ler, referans tarihler, `kontrol.json` özeti; henüz olmayanlar (tweet'ler, Reddit, Bluesky — ileride bölüm olarak).

## İlerleme
- ✅ 2026-10-29 `docs/veri-sozlugu.md` yazıldı. TwiBot-22 ilişki yönleri makale Tablo 5'ten doğrulandı: `followers(A,B)` = B, A'yı takip ediyor → 31.731 takip iki kez kayıtlı, 410.823 karşılıklı takip çifti; tekil yönlü takip grafiği 3.711.903 kenar. TwiBot-20 `friend`/`follow` yönü çıkarım (aynı örtüşme deseni), kaynaktan doğrulanmadı.
