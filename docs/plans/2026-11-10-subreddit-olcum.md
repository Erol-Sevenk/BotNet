# Plan — Subreddit Genişletme Ölçümü (2026-11-10)

**Durum:** Onaylandı (Faruk, 2026-11-10). Uygulamada.

## Soru
Yeni subreddit eklemek Reddit `co_url` ve `reddit_bluesky` kenarlarını maliyetine değecek kadar büyütür mü?

Bugünkü durum (Nisan–Ekim, 6 subreddit; veri sözlüğü §7.6):
- `co_url` 3.537 çift, yazarların %0,8'i; ≥2 ortak linkte 108 çift.
- Dış linklerin %96'sını tek yazar paylaşmış.
- `reddit_bluesky` ~2,5 günlük ortak dönemden 65 link.

Dayanak:
- Karar 2: platformlar arası Co-URL.
- Karar 4 ve 7: Co-URL bir zayıf etiket sinyali.
- Ekip kararı (2026-11-10): Bluesky 2026-12-01'de durur. Platformlar arası kenar yalnız 29 Ekim–30 Kasım dönemine dayanır, bu yüzden ekleme Kasım indirmesinden (2026-12-02 sonrası) önce kararlaştırılmalı.

## Yöntem
**Pencere:** 2026-10-29 → 2026-11-05 (7 gün). Bu pencere, eldeki Bluesky Parquet'iyle (`data/processed/bluesky/url_2026-10-29_2026-11-05.parquet`) bire bir aynı.

Mevcut 6 subreddit **ve** adaylar bu pencere için ayrıca indirilir. Böylece taban ile adaylar aynı süre üzerinden karşılaştırılır. 7 aylık sayılar 7 günlükle kıyaslanamaz.

**Adaylar (12).** Kripto/borsa teması korunur (kararlar 2: kripto domain'leri).

| Grup | Subreddit'ler |
|---|---|
| Kripto | ethereum, solana, altcoin, CryptoCurrencies, memecoins, airdrops, defi, btc, CryptoCurrencyTrading |
| Pump / küçük hisse | smallstreetbets, Shortsqueeze |
| Kripto haber | CryptoNews |

Konu dışı (fırsat/indirim) adaylar tema dağılmasın diye alınmadı.

**Adımlar**
1. **Hacim ve varlık kontrolü** (Arctic Shift `time_series`, Nisan–Ekim). Ölü ya da erişilemeyen subreddit listeden düşer. Mevcut 6'nın toplamından büyük olan da düşer (wallstreetbets kuralı, asıl toplama planı). Bu sayılar tam indirmenin süre ve boyut tahminine girer.
2. **Örnek indirme:** kalan adaylar + mevcut 6, penceredeki gönderi ve yorumlar. Dosyalar `data/interim/subreddit_olcum/ham/` altına iner. `data/raw/`'a, MANIFEST'e ve Drive'a girmez.
3. **Ölçüm betiği** (`src/subreddit_olcum.py`, yerel). Yeni kural yazılmaz:
   - link çıkarma ve normalizasyon `reddit_parquet.build` ile,
   - Co-URL kuralları `reddit_edges.links` ve aynı sabitlerle (iç link, ana sayfa ve açılmamış kısa link dışarıda; 2 ≤ k ≤ 100),
   - kısa linkler `kisaltici.parquet` ile açılır.

   Hesaplanan sayılar:
   - **Taban (6 subreddit):** yazar; dış link; ≥2 yazarlı link oranı; `co_url` çift sayısı ve kapsadığı yazar (≥1, ≥2); Bluesky'yle ortak link (pencere içinde ve ≤24 saat).
   - **Her aday tek başına:** aynı sayılar.
   - **Marjinal katkı (6 + aday):** eklenen `co_url` çifti (mevcut subreddit'lerle çapraz paylaşım dahil), eklenen `reddit_bluesky` linki, yeni yazar sayısı.
4. **Sonuç:** plana sayı tablosu + `data/interim/subreddit_olcum/sonuc.json`. Link, hesap ya da metin basılmaz; domain adları yalnız toplu sayılarla verilir.

## Karar kuralı
Verim = 1.000 yeni yazar başına eklenen `co_url` çifti (≥1) ve eklenen `reddit_bluesky` linki. Taban verimi = 6 subreddit'in kendi verimi.

- **Ekle:** iki verimden biri tabanın **≥3 katı.**
- **Sınırda (1,5–3×):** hesap yaşı maliyetiyle birlikte tartılır, karar Faruk'ta.
- **Hiçbiri geçmezse:** genişletme yapılmaz, `co_url` mevcut haliyle zayıf sinyal olarak kalır.

Bir aday eklenirse dönemi Nisan'dan itibaren indirilir, böylece veri seti tutarlı kalır. Bu ayrı bir plan olur: asıl toplama planına ek, veri sözlüğü §7, karar kaydı, Erol'a bildirim. Hesap yaşı yalnız kenarı olan yeni yazarlarla sınırlanabilir.

## Maliyet ve zamanlama
- **Varlık kontrolü:** birkaç dakika.
- **Örnek indirme:** 18 subreddit × 7 gün. Tahmin ~100–200 bin kayıt, ~1–2 saat; 1. adımın sayılarıyla netleşir.
- **Ölçüm:** dakikalar.
- **Zamanlama:** hesap yaşı görevi bitince başlar (tahmin 13–14 Kasım). İki iş aynı anda Arctic Shift'e istek atarsa ikisi de yavaşlar; sunucu zaten sık "Timeout" veriyor. Son tarih 2026-12-02.
- **Ortam:** yerel. Arctic Shift indirmeleri zaten yerelde yapılıyor ve bu tek seferlik bir ölçüm; karar 9'un istisnası.

## Sınırlar
- **7 gün kısa.** Az paylaşılan linkler için gürültülü olabilir. Karar oranlara dayanıyor; mutlak sayılar 7 aya ölçeklenmez.
- **Adayların kısa linkleri `kisaltici.parquet`'te yok.** Açılmamış sayılıp dışarıda kalırlar, bu adayları biraz aşağı çeker. Kısa link payı aday başına raporlanır; yüksekse yalnız o aday için açma denenir.
- **Moderasyon:** bazı subreddit'ler tekrar linki siliyor. Arctic Shift silinmeden önceki kaydı tutabilir, yine de oran gerçeğin altında kalabilir.
- **`reddit_bluesky` "aynı linki paylaştılar" demek, "aynı kişi" değil.**

## Kapsam dışı
Tam indirme, Parquet'e ve Drive'a ekleme, 09'un yeniden çalıştırılması. Bunlar yalnız "ekle" kararından sonra, ayrı planla yapılır.

## İlerleme
- ✅ 2026-11-10 — Betik `src/subreddit_olcum.py` (`hacim`, `indir`, `olc`). `reddit_pilot.download` çıktı klasörünü argüman olarak alıyor (varsayılan değişmedi).
- ✅ 2026-11-10 — **1. adım, hacim** (`time_series`, Nisan–Ekim; `data/interim/subreddit_olcum/hacim.json`):

  | Subreddit | Gönderi | Yorum | Ekim gönderi / yorum |
  |---|---:|---:|---:|
  | ethereum | 1.376 | 26.972 | 123 / 2.636 |
  | solana | 7.446 | 34.196 | 886 / 3.413 |
  | altcoin | 887 | 606 | 74 / 48 |
  | memecoins | 5.858 | 18.327 | 974 / 3.170 |
  | defi | 3.616 | 29.239 | 303 / 2.193 |
  | btc | 4.857 | 78.748 | 489 / 7.167 |
  | CryptoCurrencyTrading | 1.302 | 1.844 | 119 / 182 |
  | smallstreetbets | 11.774 | 197.743 | 622 / 24.410 |
  | Shortsqueeze | 2.920 | 31.908 | 227 / 1.782 |
  | *düştü:* airdrops | 0 | 0 | veri yok |
  | *düştü:* CryptoCurrencies | 290 | 374 | 11 / 5 |
  | *düştü:* CryptoNews | 499 | 428 | 21 / 2 |
  | **Mevcut 6 toplam** | **82.670** | **1.197.987** | |

  9 adayın toplamı mevcut 6'nın ~%33'ü (gönderi), ~%35'i (yorum). Hiçbiri tek başına mevcut toplamı aşmıyor. En büyük aday smallstreetbets.
- ✅ 2026-11-10 — **Doğrulama:** `olc` mevcut 7 aylık ham veride (6 subreddit, aday olarak SatoshiStreetBets) çalıştırıldı. Reddit tarafı 09'un Drive `kontrol.json`'uyla bire bir aynı: yazar 199.052, link × hesap 27.996, link 26.417, `co_url` 3.537 çift / 1.682 yazar, ≥2'de 108 / 106. Bluesky ortak link 397 (09'da 395) ve 24 saatlik 67 (65); fark o günden beri açılan kısa linklerden. Tam veride taban verimi: `co_url` 17,8 çift / 1.000 yazar, `reddit_bluesky` 0,34 link / 1.000 yazar.
- ✅ 2026-11-15 — **2. adım, örnek indirme** (15 subreddit × 7 gün, 29 Eki–5 Kas): 60 dosya, 4,9 MB, boş dosya yok. Hesap yaşı görevi 13:35–13:52 UTC arası durduruldu (151.180 yazarda), sonra kaldığı yerden başladı. Not: `.venv`'de `duckdb` yok; betik sistem Python 3.11'iyle çalıştırıldı (zamanlanmış görevlerin kullandığı).
- ✅ 2026-11-15 — **3.–4. adım, ölçüm** (`data/interim/subreddit_olcum/sonuc.json`).

  Taban (6 subreddit, 7 gün): 15.106 yazar, 753 link, ≥2 yazarlı link payı %5,2, `co_url` ≥1 133 çift / 92 yazar, ≥2'de 0; Bluesky'yle 24 saatte ortak 98 link. Taban verimi: `co_url` 8,8 çift ve `reddit_bluesky` 6,49 link / 1.000 yazar.

  | Aday | Yeni yazar | Eklenen `co_url` çifti (≥1) | Eklenen `reddit_bluesky` linki | `co_url` katı | `reddit_bluesky` katı | Kural |
  |---|---:|---:|---:|---:|---:|---|
  | defi | 164 | 10 | 0 | 6,93 | 0 | ≥3× |
  | ethereum | 151 | 8 | 3 | 6,02 | 3,06 | ≥3× (ikisi de) |
  | CryptoCurrencyTrading | 19 | 0 | 1 | 0 | 8,11 | ≥3× (tek link, 19 yazar) |
  | btc | 449 | 8 | 2 | 2,02 | 0,69 | sınırda |
  | solana | 259 | 1 | 2 | 0,44 | 1,19 | geçmedi |
  | Shortsqueeze | 197 | 0 | 1 | 0 | 0,78 | geçmedi |
  | smallstreetbets | 1.857 | 0 | 4 | 0 | 0,33 | geçmedi |
  | memecoins | 201 | 0 | 0 | 0 | 0 | geçmedi |
  | altcoin | 11 | 0 | 0 | 0 | 0 | geçmedi |

  - `co_url` ≥2 çifti hiçbir adayda yok (tabanda da 7 günde 0).
  - Eklenen çiftlerin neredeyse tamamı mevcut 6 subreddit'le çapraz paylaşım: defi ve btc tek başına 0 çift, ethereum 1 çift üretiyor.
  - Mutlak sayılar çok küçük (en fazla 10 çift, 4 link); katlar birkaç linke dayanıyor.
  - Aday kısa link payı ≤%1; açılmamış kısa link etkisi ihmal edilebilir.
- ✅ 2026-11-15 — **Karar (Faruk): ethereum ve defi eklenir** → `docs/plans/2026-11-15-ethereum-defi-ekleme.md`. Gerekçe: iki aday kuralı geçti (ikisinin Nisan–Ekim hacmi mevcut 6'nın ~%6'sı gönderi, ~%5'i yorum); CryptoCurrencyTrading tek gözleme dayandığı için, btc sınırda kaldığı için eklenmez. Ekleme ayrı planla yapılır.
