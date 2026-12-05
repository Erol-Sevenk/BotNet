# Plan — Aralık Başı İşleri (2026-11-16)

**Durum:** Derleme (Faruk'un isteği, 2026-11-16). Yeni karar içermez; adımlar aşağıdaki onaylı planlardan toplandı. Çelişki olursa kaynak plan geçerlidir.

| Konu | Kaynak |
|---|---|
| Bluesky toplama bitişi (2026-12-01T00:00 UTC) | `2026-10-29-bluesky-pilot.md` (ilerleme), ekip kararı 2026-11-10 |
| Aylık Reddit yenilemesi (ay bitimi + 36 saat) | `2026-10-24-reddit-asil-toplama.md` |
| Kasım'ın 8 subreddit'le inmesi | `2026-11-15-ethereum-defi-ekleme.md` |
| 09'un Kasım verisiyle yeniden çalışması | `2026-11-06-reddit-kenar.md` |
| Kısa link açma | `2026-11-06-kisaltici-acma.md` |
| Yeni yazarların hesap yaşı | `2026-11-06-reddit-hesap-yasi-tum.md` |
| MetaMask yenilemesi | `2026-11-29-metamask-tehdit.md` |

Betikler sistem Python 3.11'iyle çalışır (`.venv`'de `duckdb` yok).

## Aralık'tan önce
- Bilgisayar **24 saatten uzun** uykuda/kapalı kalmamalı: Jetstream ~24 saat geri sarar, daha uzun boşluk geri alınamaz.
- Hesap yaşı kuyruğu bitmiş olmalı (tahmin 18–19 Kasım). Bitmediyse 6. adımda durdurulur.
- ✅ 2026-11-16 — `417ce3c` push edildi, 06 + 09 Colab'da 8 subreddit'le çalıştı (sayılar yerel denemeyle aynı). **Erol 16 Kasım haftasında graf kurmaya ve model eğitmeye başlıyor** (Faruk, 2026-11-16); Drive'daki kenarlar artık 8 subreddit'lik.
- Erol'a önceden haber: Aralık başında Reddit tabloları bir ay büyür, `reddit_bluesky` kenarı yeniden üretilir (şu an yalnız ~2,5 günlük ortak dönem). Takma kimlikler değişmez; kenar ve yazar sayıları değişir.

## A. 1 Aralık — Bluesky kapanışı (03:00 TR sonrası)
1. **Bitiş kontrolü:** `python src/bluesky_pilot.py status` → son olay dakikası `2026-11-30T23:59`, kapsama. Süreç bitiş zamanında kendisi çıkar.
2. **Görevi kapat:** `Disable-ScheduledTask -TaskName "VeriMadenciligi-BlueskyPilot"`. Kapatılmazsa saatlik tetikleyici toplayıcıyı her saat yeniden açar (pilotta oldu).
3. **Kısa link son turu:** 04:00 TR görevi son Bluesky linklerini kendiliğinden tarar. Logda `bitti` + `export` + `Drive'a kopyalandı` görülür, `python src/resolve_shorteners.py status` ile `sırada` 0 doğrulanır. Sonra görev devre dışı bırakılır (yeni link gelmeyecek).
4. **Parquet (iki pencere):** `export` pencereyi tümüyle belleğe okuduğu için ikiye bölünür (karar aşağıda):
   - `python src/bluesky_pilot.py export 2026-11-05T16:00 2026-11-18T00:00` → `url_2026-11-05_2026-11-18.parquet`
   - `python src/bluesky_pilot.py export 2026-11-18T00:00 2026-12-01T00:00` → `url_2026-11-18_2026-12-01.parquet`

   Çıktı `data/processed/bluesky/`. Her dosyanın satır / yazar / kısaltıcı sayıları not edilir; iki dosyanın satır toplamı penceredeki satır sayısıyla karşılaştırılır.
5. **Drive:** iki dosya `İŞLENMİŞ/bluesky/`'ye elle kopyalanır (`export` kopyalamıyor), SHA-256 ile doğrulanır. MANIFEST'e girmez.

## B. 2 Aralık 15:00 TR (12:00 UTC) sonrası — Reddit Kasım
Daha erken indirme **yapılmaz**: erken inen dosya eksik kalır, betik var olan dosyayı atlar.

6. **İndirme:** HesapYasi görevi çalışıyorsa durdurulur → `python src/reddit_pilot.py 2026-11-01 2026-12-01` → 16 dosya (8 subreddit × gönderi/yorum). Hata ve boş dosya kontrolü.
7. **Kayıt:** `python src/manifest.py update` (+16 satır) → `verify` → commit → push (Faruk'a sorulur; 06 yeni MANIFEST'i ister).
8. **Drive:** 16 dosya `HAM/reddit-arcticshift/`'e (114 → 130), SHA-256 ile doğrulanır.
9. **Hesap yaşı:** görev yeniden başlatılır; Kasım'ın yeni yazarları kendiliğinden sıraya girer, bitince `İŞLENMİŞ/reddit_hesap_yasi.parquet` güncellenir.

## C. Sonra — birleştirme ve belgeler
10. **Colab (Faruk):** 06 (130 dosya), ardından 09. 09'un girdileri: `reddit_temiz/`, `bluesky/url_*.parquet` (üç dosya), `kisaltici.parquet` → 3. ve 5. adım bitmeden çalıştırılmaz. `reddit_bluesky` kenarı son hâlini alır (ortak dönem 29 Eki–30 Kas).
11. **Pilot raporu:** `python src/bluesky_pilot.py report` → `docs/bluesky-pilot-raporu.md` sayıları güncellenir (Reddit tarafı artık 1–5 Kasım'ı da içerir; pilot planının 4. adımı böyle kapanır, kısmi dosya indirmeye gerek kalmaz).
12. **Belgeler:** veri sözlüğü §7 (Kasım sayıları), §7.6 (kenar sayıları ve ~2,5 günlük dönem uyarısı), §9 (iki yeni dosyanın satırları); `kararlar.md`'ye Bluesky bitiş kararı (2026-11-10 ekip kararı, henüz yazılmadı); kaynak planların ilerleme satırları.
13. **MetaMask yenileme:** Kasım Reddit + Bluesky son export Drive'a girdikten sonra MetaMask commit'ini yükselt (`src/metamask.py` sabitleri: `METAMASK_COMMIT`, `METAMASK_SHA256`) → defter 11 ve 13'ü yeniden çalıştır (Drive'da eski `zayif_etiket.parquet` ve `tehdit/` dosyalarını önce sil). Reddit zararlı-link sayıları değişebilir; veri sözlüğü §7.8 ve §11 güncellenir ([plan](2026-11-29-metamask-tehdit.md)).
13b. **Bluesky içi Co-URL kenarı** (Faruk, 2026-11-29): son export (A) sonrası, ayrı plan (Reddit / TwiBot kuralı: 2–100 yazar, kısa link açılmış hedefle; ana sayfa linkleri hariç; eş zamanlılık penceresi veriden). Etiket ve hesap bilgisi yok → değerlendirme yalnız betimsel + `reddit_bluesky` / MetaMask ile örtüşme.
14. **Erol'a bildirim:** yeni kenar sayıları ve `reddit_bluesky`'nin son hâli (taslak hazırlanır, Faruk gönderir).

## Açık noktalar (karar Faruk'ta)
- **Kasım'ın tamamı için Bluesky raporu:** `report` pilot penceresine sabit. Tam dönem sayıları istenirse kod değişikliği gerekir → ayrı plan.

## Kararlar
- **`export` iki pencereyle çalışır** (Faruk, 2026-11-16): 5–18 Kasım ve 18 Kasım–1 Aralık. Tek pencere ~22–23 M satır olurdu (tahmin; pilot 6,56 M), bellek sınırda. Kod değişmez; ekip `url_*.parquet` olarak birleşik okuduğu için kimsenin kodu etkilenmez. Veri sözlüğü §9'da iki satır.
- **`bluesky.sqlite` saklanır** (Faruk, 2026-11-16). Parquet'in tek kaynağı (Colab'da yeniden üretilemez), bitişte ~8–9 GB. Gerçek DID içerdiği için yalnız Faruk'un bilgisayarında kalır; Drive'a ve ekibe gitmez.

## İlerleme
- ✅ 2026-12-01 — **A.1** Toplayıcı 00:00:02 UTC'de kendisi çıktı. `status`: 30.431.856 satır, 914.927 yazar, kripto 204.334 satır / 15.279 yazar; moderasyon işaretli 180.136 hesap (takendown 131.798, throttled 48.336, suspended 2); ilk/son dakika 2026-10-29T15:20 / 2026-12-01T00:00; veritabanı 10,3 GB (tahmin 8–9).
- ✅ 2026-12-01 — **A.2** BlueskyPilot görevi devre dışı (FeedCollector, KisaltmaAcma, HesapYasi da devre dışı; 2026-12-02 kontrol).
- ✅ 2026-12-01 — **A.3** Kısa link son turu 02:27 UTC'de bitti: 28.579 işlendi; `kisaltici.parquet` 935.236 kısa link, 926.939 açıldı (hata 1.252, ölü 1.354, yönlendirme yok 5.691), `sırada` 0. Drive o saatte bağlı değildi → 2026-12-02 elle kopyalandı.
- ✅ 2026-12-01 — **A.4** Export (yazar = takma kimlik; moderasyon işaretli hesaplar hariç):

  | Dosya | Satır | Yazar | Kısaltıcı satır | Kripto satır |
  |---|---|---|---|---|
  | `url_2026-11-05_2026-11-18` | 10.433.540 | 605.935 | 459.709 | 70.893 |
  | `url_2026-11-18_2026-12-01` | 12.303.072 | 602.595 | 477.863 | 80.858 |

  İki dosya veritabanındaki pencere sayısıyla (işaretli hesaplar hariç) bire bir aynı.
- ✅ 2026-12-02 — **A.5** İki yeni dosya + `kisaltici.parquet` Drive `İŞLENMİŞ/`'de, SHA-256 yerelle aynı (pilot dosyası `url_2026-10-29_2026-11-05` da).
- ⚠️ 2026-12-02 — Pilot dosyası (6 Kasım export'u) 6.564.021 satır; bugünkü veritabanında aynı pencere 6.043.149 → **520.872 satır**, 6 Kasım'dan sonra işaretlenen / kendini silen hesaplara ait.
- ✅ 2026-12-02 — **Pilot yeniden export** (Faruk): `url_2026-10-29_2026-11-05` → 6.043.149 satır, 487.729 yazar, kısaltıcı 260.249 (eski: 6.564.021 / 496.695 / 261.749). Drive'daki dosya değiştirildi, SHA-256 aynı. Eski dosyanın yedeği yalnız yerel geçici klasörde. Pilot raporu (`bluesky-pilot-raporu.md`) veritabanından okuduğu için etkilenmez; 09 yeni dosyayla çalışacak.
- ✅ 2026-12-03 — **B.6** Kasım indirildi (16 dosya, 8 subreddit). İlk deneme bellek baskısıyla durdu, yeniden başlatınca kalan 7 dosya indi; hata yok, her dosyada ayın 30 günü var. Ekim'e göre satır: Bitcoin, stocks, CryptoMarkets artışta; pennystocks yorum −%42, defi yorum −%47, CryptoMoonShots gönderi −%58 / yorum −%72 (günlük dağılım boşluksuz → etkinlik düşüşü).
- ✅ 2026-12-03 — **B.7** MANIFEST +16, `verify` OK, commit `6520fd3`.
- ✅ 2026-12-03 — **B.8** 16 dosya Drive `HAM/reddit-arcticshift/`'te (toplam 130), SHA-256 16/16 aynı.
- ✅ 2026-12-03 — **B.9** HesapYasi görevi etkin ve çalışıyor: 229.646 yazar, 24.508 sırada.
- ✅ 2026-12-03 — **Yerel deneme** (`reddit_parquet` + `reddit_edges`, geçici klasör; Drive'a yazılmadı; Bluesky üç dosya, pilot yeniden export'lu). 128 dosya kullanıldı (SatoshiStreetBets 2 dosya dışarıda), manifest farkı 0, tekrar ID 0, takma kimlik çakışması 0. Colab sayıları bununla karşılaştırılır:

  | | Ekim'e kadar (11-15) | Kasım dahil | Fark |
  |---|---:|---:|---:|
  | Gönderi | 87.651 | 96.383 | +8.732 |
  | Yorum | 1.255.715 | 1.423.193 | +167.478 |
  | Yazar | 205.114 | 229.622 | +24.508 |
  | `yanit` kenarı | 894.463 | 1.030.651 | +136.188 |
  | `bahis` kenarı | 1.670 | 1.845 | +175 |
  | `co_url` çifti (≥1) / yazar | 3.911 / 1.850 | 4.445 / 2.090 | +534 / +240 |
  | `co_url` çifti (≥2) | 136 | 148 | +12 |
  | `es_zamanli` | 110 | 120 | +10 |
  | `reddit_bluesky` kenarı / Reddit yazarı | 1.365 / 84 | 4.653 / 347 | +3.288 / +263 |
  | Bluesky'yle ortak link (24 sa) | 68 | 425 | +357 |

  - Koordinasyon aralığı 442 → 449 sn. Bluesky dönemi 29 Eki 15:20 – 30 Kas 23:59 UTC (artık ~2,5 gün değil, tüm Kasım); Bluesky link satırı 28.779.761 (işaretli hesaplar hariç).
  - Sırada: push → Colab 06 + 09 (Faruk).
- ✅ 2026-12-03 — Push edildi (`6148069`; Murat'ın `veritabani/` commit'lerinin üstüne rebase, çakışma yok).
- ✅ 2026-12-03 — **C.10 Colab (Faruk):** 06 (0,6 dk) ve 09 (1,9 dk) çalıştı; kontrol çıktılarının hepsi yerel denemeyle bire bir aynı (128 dosya, manifest farkı 0, tekrar ID 0, takma kimlik çakışması 0, koordinasyon aralığı 448,6 sn, beş kenar tablosu). `reddit_bluesky` son hâlinde (ortak dönem 29 Eki–30 Kas). Drive `İŞLENMİŞ/reddit_temiz/` güncel.
- ✅ 2026-12-03 — **C.11 Pilot raporu** son sürüm: Reddit tarafı 1–5 Kasım'la tam; yaygın dışı 24 saat eşleşmesi 65 → 118, Reddit dış linki 497 → 1.109. Bluesky pilot satırları 6,58 M → 6,08 M (sonradan kendini silen hesaplar).
- ✅ 2026-12-03 — **C.12 Belgeler:** veri sözlüğü §7 (Kasım), §7.6 (kenarlar, `reddit_bluesky` son hâli), §7.7, §7.8 (Drive'da yok uyarısı), §9 (üç dosya), §10, §11, §12; `kararlar.md` madde 13 (gerekçe Faruk tamamlayacak).
- ⚠️ 2026-12-03 — 06 `reddit_temiz/`'i baştan yazdığı için Drive'daki `zayif_etiket.parquet` silindi; 11 çalışana kadar yok.
- ✅ 2026-12-03 — **13. MetaMask:** commit `6284ea8`'e yükseltildi, defter 13 yerelde denendi (sayılar [MetaMask planında](2026-11-29-metamask-tehdit.md)). Defter 11 hesap yaşı kuyruğu bitince çalışır (yoksa Kasım'ın yeni yazarlarında `s_genc_hizli` boş kalır).
- ✅ 2026-12-05 — **B.9 Hesap yaşı** bitti: 229.646 yazar (tamam 229.642, bulunamadı 4, hata 0); Drive `İŞLENMİŞ/reddit_hesap_yasi.parquet` güncel. Arctic Shift bağlantı kopması (`RemoteDisconnected`) görevi bir kez durdurdu; `reddit_pilot.get()` artık bunu da bekle-tekrar dene kapsamında (commit `a22b779`).
- ✅ 2026-12-05 — **Defter 11 (Colab, Faruk):** kontrol çıktısı yerel denemeyle bire bir aynı. 229.622 yazar; sinyaller zararlı link 180, genç-hızlı 482, kopya metin 339, koordinasyon 274; şüpheli (≥2) 90 (önce 91). Taban oranları korunuyor (genç-hızlı 5,46×). Drive `reddit_temiz/zayif_etiket.parquet` yeniden var.
