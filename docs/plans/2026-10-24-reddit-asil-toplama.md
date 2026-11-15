# Plan — Reddit Asıl Toplama (2026-10-24)

**Durum:** Onaylandı (2026-10-24) · **Kaynak:** [reddit-pilot-raporu.md](../reddit-pilot-raporu.md) §4 önerileri

## Kararlar
- **Subreddit'ler:** r/CryptoCurrency, r/pennystocks, r/Bitcoin, r/CryptoMarkets, r/stocks, r/CryptoMoonShots (Maddeler.docx önerisi). r/SatoshiStreetBets çıkarıldı (pilot: ölü). r/wallstreetbets çıkarıldı (hacim testi, aşağıda; Faruk 2026-10-24).
- **Dönem:** Nisan–Eylül 2026; sonrası aylık, ay bitiminden ≥36 saat sonra (Arctic Shift gecikmesi).
- **Dosyalar:** ay başına bir dosya, `data/raw/reddit-arcticshift/<sub>_<kind>_<ay başı>_<sonraki ay başı>.jsonl.gz`. Pilotun Eylül dosyaları aynı adla olduğu için yeniden indirilmez; kesilen indirme kaldığı aydan sürer.
- **Araç:** `src/reddit_pilot.py` genişletilir (ad korunur: `reddit_author_age.py` buradan `get` alıyor): aylara bölme, subreddit listesi argümanla.

## Hacim testi (Arctic Shift `time_series`, Nisan–Eylül 2026)
| Subreddit | Gönderi | Yorum |
|---|---|---|
| CryptoCurrency | 26.287 | 212.785 |
| pennystocks | 5.991 | 96.745 |
| Bitcoin | 17.040 | 321.813 |
| CryptoMarkets | 7.764 | 50.526 |
| stocks | 15.550 | 387.393 |
| CryptoMoonShots | 2.342 | 6.111 |
| **wallstreetbets** | **45.057** | **4.633.117** |

- `time_series` Eylül sayıları pilotla tutuyor (pennystocks 537 / 9.884 ↔ 537 / 9.882). `search/aggregate` yorumlarda sunucu zaman aşımına düşüyor; kullanılmaz.
- Silinmiş/ölü subreddit yok. CryptoMoonShots yorumu az ama gönderi (shill/link) odaklı → kalır.
- **wallstreetbets:** diğer 6'nın toplamının ~4 katı yorum; pilot hızıyla (~40 kayıt/sn) ~30 saat, ~400 MB; kripto dışı, grafiği domine eder → **çıkarıldı**; borsa tarafını pennystocks + stocks temsil eder.

## Adımlar
1. `reddit_pilot.py`: aylara bölme + argümanla subreddit listesi; varsayılan liste ve dönem bu plan.
2. 6 subreddit × 6 ay indirme (~1,15 M kayıt, tahmini 7–8 saat, ~100 MB), arka planda.
3. `src/manifest.py` ile `data/raw/MANIFEST.csv` güncelle; dosyaları Drive `02_Veri/HAM/reddit-arcticshift/`'e kopyala.
4. Aylık yenileme: Ekim verisi 2026-11-02'den sonra; zamanlanmış görev o zaman ayrıca önerilir.
5. Analiz (yanıt grafiği, URL'ler, OSINT eşleştirme) → OSINT füzyonu planında.

## İlerleme (2026-10-25)
- ✅ 1 Betik · ✅ 2 İndirme: 74 aylık dosya (pilotun 6 Eylül dosyası dahil), 113 MB; kayıt sayıları `time_series` ile birkaç kayıt farkla tutuyor (sonradan silinenler). Hata yok.
- ✅ 3 MANIFEST (80 satır, `verify` OK) · Drive `HAM/reddit-arcticshift/`'e 68 yeni dosya kopyalandı (toplam 74).
- 2026-11-03 — 4 Ekim yenilemesi: Arctic Shift ay sonunda kayıt azken `before`'lu sorguda hep "Timeout" verdi (CryptoMarkets yorumları 31 Ekim 23:49 sonrası; aynı sorgu `before`'suz çalışıyor). Düzeltme: `before` gönderilmiyor, ay sınırı istemcide (`created_utc < end`). Eylül SatoshiStreetBets dosyalarıyla denendi: id kümeleri bire bir aynı (71 / 23).
  Ekim: 12 dosya, 131.981 kayıt (gönderi 7.693, yorum 124.288), ay dışı kayıt 0, günlük dağılımda boşluk yok; MANIFEST güncellendi (`verify` OK). Sırada: Drive `HAM/reddit-arcticshift/`'e 12 dosya → 06.
- ✅ 2026-11-03 — Ekim dosyaları Drive'a yüklendi, 06 Colab'da 86 ham dosyayla çalıştı (Faruk: hatasız).
  06 kontrolü: 84 dosya (SatoshiStreetBets 2 dosya dışarıda), gönderi 82.659 (+7.693), yorum 1.199.444 (+124.288), yazar 199.052; tekrar ID 0, manifest farkı 0, takma kimlik çakışması 0. Veri sözlüğü §7 güncellendi.
- 2026-11-15 — **Ek: r/ethereum ve r/defi** aynı dönemle (Nisan–Ekim) eklendi; `SUBREDDITS` 8 oldu, aylık yenileme 8 subreddit'le sürer. Plan: `docs/plans/2026-11-15-ethereum-defi-ekleme.md`; karar: `docs/kararlar.md` madde 12.
