# Bluesky Pilot Raporu (2026-10-29 – 2026-11-05)

**Durum:** Ön sonuç (2026-11-06). Reddit tarafı şimdilik **2026-10-28 15:20 – 2026-11-01 00:00 UTC** (Ekim dosyaları); 1–5 Kasım verisi 2026-11-07 12:00 UTC'den sonra inecek, sonra `report` yeniden çalıştırılıp bu sayılar güncellenecek.
Plan: [plans/2026-10-29-bluesky-pilot.md](plans/2026-10-29-bluesky-pilot.md) · Kod: `python src/bluesky_pilot.py report` → `data/interim/bluesky_pilot_report.json` · Kaynak bilgisi: [veri-kaynaklari.md §7](veri-kaynaklari.md)

## Sonuç
**Başarı ölçütü geçti, Reddit verisi yarım haliyle bile:** yaygın domain'ler dışında **65 farklı link** iki platformda 24 saat içinde paylaşıldı (eşik ≥30), kapsama **%99,98** (eşik ≥%90). → Plan §4'e göre **sürekli toplamaya geçiş önerilir** (karar ekipte).

## 1. Kapsama ve kesinti
- Pencere 10.120 dk (2026-10-29 15:20 – 2026-11-05 16:00 UTC); **10.118 dk'da olay var**. Tek boşluk: 2026-11-05 00:47, 2 dk.
- ~800 kopma oldu (sunucu 504'leri, handshake zaman aşımları); hepsi cursor'la kayıpsız kapandı. Bilgisayarda bir hafta kesintisiz toplama **gerçekçi**.
- Toplam 30,9 M olay işlendi. Veritabanı 2,2 GB (planda 0,5 GB tahmin edilmişti; günde ~0,3 GB). Trafik ~5 GB/gün.
- Not: bitişten sonra saatlik tetikleyici toplayıcıyı her saat birkaç saniyeliğine yeniden açtı (~5,8 bin satır). Rapor ve dışa aktarım yalnız pencereyi kullanıyor; görev 2026-11-06'da devre dışı bırakıldı.

## 2. Hacim
| Gün (UTC) | Linkli gönderi | Link satırı | Kripto satırı |
|---|---:|---:|---:|
| 10-29 (15:20'den) | 411.118 | 470.489 | 3.008 |
| 10-30 | 833.569 | 932.813 | 10.604 |
| 10-31 | 672.680 | 745.058 | 4.959 |
| 11-01 | 650.373 | 717.728 | 4.270 |
| 11-02 | 753.269 | 835.256 | 6.633 |
| 11-03 | 1.100.216 | 1.189.653 | 11.010 |
| 11-04 | 1.047.900 | 1.142.099 | 7.065 |
| 11-05 (16:00'ya kadar) | 492.932 | 544.354 | 3.895 |
| **Toplam** | **5.962.057** | **6.577.450** | **51.444 (%0,8)** |

- 502 bin yazar, 4,41 M farklı link (normalize), 217 bin domain. Olay başına linkli gönderi 0,19 (olay sayısına silme ve hesap olayları da dahil).
- ≥2 farklı hesabın paylaştığı link: **302.678** (Bluesky içi Co-URL adayı).
- Kısaltıcı satırı 263.671 (%4,0; liste `twibot_tweets.SHORTENERS`): dlvr.it 72 bin, bit.ly 55 bin, is.gd 52 bin, buff.ly 23 bin, tinyurl 16 bin. Açma işi OSINT füzyon planında.

## 3. Reddit ile kesişim (ön)
Normalizasyon ekipteki tablolarla aynı (`twibot_tweets.url_sql`): şema, port, `#parça`, `www.`, `utm_*` ve sondaki `/` atılır, host küçük harf. Reddit linkleri `reddit_parquet.py` gibi çıkarıldı (gönderi linki + metin; markdown `\` ve `&amp;` temizlenir); reddit.com/redd.it/redditmedia.com sayılmadı.

| | Sayı |
|---|---:|
| Reddit'te farklı dış link (pencere) | 497 (265 domain) |
| Bluesky'de de geçen tam link | 83 |
| …24 saat içinde iki platformda | 73 |
| …yaygın domain'ler dışında | **65** |
| Ortak domain | 172 (yaygın dışı 156) |
| Eşleşen linkleri paylaşan Bluesky hesabı | 780 |

- 24 saat içindeki yaygın dışı linklerin domain'leri: haber (cnbc, bloomberg, reuters, bbc, npr, sky), kripto (coindesk, etherscan.io, trmlabs, pump.fun, binance, arkm.com), teknoloji (techcrunch).
- İlk paylaşım farkı (Bluesky − Reddit, saat, n=83): medyan −0,8; çeyrekler −5,5 / +12,6; %10–%90 −19,4 / +30,3. İki platform aynı haberi aynı saatlerde paylaşıyor, belirgin bir öncü yok.
- "Yaygın domain" listesi `src/bluesky_pilot.py` → `COMMON` (youtube, x.com, google, wikipedia, sosyal medya, github, t.me, discord …).

## 4. Moderasyon (karar 8)
- Hafta içinde moderasyon işareti alan hesap: takendown 29.058, throttled 13.211 (tüm Bluesky, linkli olmayanlar dahil).
- Linkli gönderisi olan yazarların %1,07'si işaretli (5.379 / 502.074); **kripto bayraklı yazarlarda %1,86** (128 / 6.892), yani ~1,7 kat. Zayıf etiketlerin isabetini sınamak için yan sinyal olabilir.
- İşaretli hesapların satırları Drive'a çıkmadı.

## 5. Profiller (kripto bayraklı yazarlar, public AppView, 2026-11-06)
| | Kripto yazarlar (n=6.705) | Reddit'le eşleşen linki paylaşan kripto yazarlar (n=489) |
|---|---:|---:|
| Hesap yaşı, gün (medyan; %10) | 716; 52 | 724; 285 |
| Takipçi (medyan) | 313 | 982 |
| Takip (medyan) | 78 | 391 |
| Gönderi (medyan) | 3.538 | 6.118 |

- 6.954 kripto yazarın 249'unun profili gelmedi (silinmiş/askıda). Moderasyon işaretli 128 kripto yazarın **hiçbirinin** profili gelmedi; işaret profil düzeyinde de geçerli.
- Kripto yazarların %10'u 52 günden genç. Eşleşen linkleri paylaşanlar daha eski ve daha büyük hesaplar; ortak linkler çoğunlukla haber paylaşımı, koordinasyon değil.
- Profil sayıları yalnız kripto yazarlar için var (DID yalnız onlar için tutuldu, plan §1).

## 6. Sınırlar
- Reddit yarım: 7 günün ~3,4'ü (yukarıda). Sayılar yalnız artabilir.
- `crypto` bayrağı kelime/cashtag kalıbı; yanlış pozitifi var (ör. `$` ile başlayan kısaltmalar).
- 24 saatlik eşleşme link düzeyinde; hesap–hesap kenarı (Reddit yazarı ↔ Bluesky yazarı) yeni bir eşleştirme gerektirir, bu pilotta kurulmadı.

## 7. Öneri (karar ekipte)
1. **Sürekli toplama:** ölçüt geçti → Bluesky toplayıcıyı yeniden aç (aynı kurallar). Disk: ~9 GB/ay, C: diskinde 63 GB boş (2026-11-06) → ~7 ay yeter; aylık Parquet'e aktarıp SQLite'ı budamak gerekir.
2. Platformlar arası kenar link düzeyinde zaten var; ekip grafiğine (`src/graph/`) eklenmesi Erol'la konuşulmalı.
3. Bluesky içi Co-URL (302 bin adaylı link) ve moderasyon işareti, TwiBot dışındaki ikinci kaynak olarak değerlendirilebilir.
