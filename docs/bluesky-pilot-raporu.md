# Bluesky Pilot Raporu (2026-10-29 – 2026-11-05)

**Durum:** Son (2026-12-03). Reddit tarafı artık tam: **2026-10-28 15:20 – 2026-11-06 00:00 UTC** (Ekim + Kasım dosyaları). Önceki ön sürüm (2026-11-06) yalnız Ekim dosyalarıyla, Reddit penceresinin ~3,4 günüyle hesaplanmıştı; farklar aşağıda "önce" olarak verildi. Bluesky sayıları da değişti: pilottan sonra kendini silen hesapların satırları veritabanından silindi (karar 8).
Plan: [plans/2026-10-29-bluesky-pilot.md](plans/2026-10-29-bluesky-pilot.md) · Kod: `python src/bluesky_pilot.py report` → `data/interim/bluesky_pilot_report.json` · Kaynak bilgisi: [veri-kaynaklari.md §7](veri-kaynaklari.md) · Toplamanın tamamı (29 Eki – 1 Ara): [veri sözlüğü §9](veri-sozlugu.md)

## Sonuç
**Başarı ölçütü geçti:** yaygın domain'ler dışında **118 farklı link** iki platformda 24 saat içinde paylaşıldı (eşik ≥30; ön sürümde 65), kapsama **%99,98** (eşik ≥%90). Ekip toplamayı 2026-12-01 00:00 UTC'ye kadar sürdürdü ve orada bitirdi (karar 13); `reddit_bluesky` kenarı tüm dönemle son hâlini aldı (4.653 kenar, 347 Reddit yazarı; [veri sözlüğü §7.6](veri-sozlugu.md)).

## 1. Kapsama ve kesinti
- Pencere 10.120 dk (2026-10-29 15:20 – 2026-11-05 16:00 UTC); **10.118 dk'da olay var**. Tek boşluk: 2026-11-05 00:47, 2 dk.
- ~800 kopma oldu (sunucu 504'leri, handshake zaman aşımları); hepsi cursor'la kayıpsız kapandı. Bilgisayarda bir hafta kesintisiz toplama **gerçekçi** (toplamanın tamamı da bir ay boyunca böyle sürdü).
- Toplam 30,9 M olay işlendi. Veritabanı pilot sonunda 2,2 GB (planda 0,5 GB tahmin edilmişti), toplama bitişinde 10,3 GB. Trafik ~5 GB/gün.
- Not: pilot bitişinden sonra saatlik tetikleyici toplayıcıyı her saat birkaç saniyeliğine yeniden açtı (~5,8 bin satır). Rapor ve dışa aktarım yalnız pencereyi kullanıyor.

## 2. Hacim
| Gün (UTC) | Linkli gönderi | Link satırı | Kripto satırı |
|---|---:|---:|---:|
| 10-29 (15:20'den) | 366.778 | 405.206 | 2.959 |
| 10-30 | 776.369 | 864.628 | 10.351 |
| 10-31 | 654.641 | 723.620 | 4.873 |
| 11-01 | 596.907 | 658.004 | 4.196 |
| 11-02 | 721.165 | 798.158 | 6.550 |
| 11-03 | 967.973 | 1.042.161 | 10.882 |
| 11-04 | 975.619 | 1.065.560 | 6.942 |
| 11-05 (16:00'ya kadar) | 475.392 | 524.464 | 3.849 |
| **Toplam** | **5.534.844** | **6.081.801** | **50.602 (%0,8)** |

- 494 bin yazar, 4,02 M farklı link (normalize), 211 bin domain. Olay başına linkli gönderi 0,18 (olay sayısına silme ve hesap olayları da dahil).
- ≥2 farklı hesabın paylaştığı link: **292.363** (Bluesky içi Co-URL adayı).
- Kısaltıcı satırı 262.879 (%4,3; liste `twibot_tweets.SHORTENERS`): dlvr.it 72 bin, bit.ly 55 bin, is.gd 52 bin, buff.ly 23 bin, tinyurl 16 bin. Sonradan hepsi açıldı ([veri sözlüğü §10](veri-sozlugu.md)).
- Ön sürüme göre ~496 bin satır (%7,5) az: pilottan sonra kendini silen hesaplar. Moderasyon işaretli hesaplar bu tabloda var, Drive'daki dosyada yok (dosya 6.043.149 satır).

## 3. Reddit ile kesişim
Normalizasyon ekipteki tablolarla aynı (`twibot_tweets.url_sql`): şema, port, `#parça`, `www.`, `utm_*` ve sondaki `/` atılır, host küçük harf. Reddit linkleri `reddit_parquet.py` gibi çıkarıldı (gönderi linki + metin; markdown `\` ve `&amp;` temizlenir); reddit.com/redd.it/redditmedia.com sayılmadı. Kısa linkler bu tabloda açılmadı (kenar tablosu açıyor).

| | Sayı | Ön sürüm |
|---|---:|---:|
| Reddit'te farklı dış link (pencere) | 1.109 (520 domain) | 497 (265) |
| Bluesky'de de geçen tam link | 161 | 83 |
| …24 saat içinde iki platformda | 128 | 73 |
| …yaygın domain'ler dışında | **118** | 65 |
| Ortak domain | 304 (yaygın dışı 283) | 172 (156) |
| Eşleşen linkleri paylaşan Bluesky hesabı | 1.249 | 780 |

- 24 saat içindeki yaygın dışı linklerin domain'leri: haber (cnbc 10, reuters 6, bloomberg, bbc, npr, sky, nbc, fortune, foxbusiness), kripto (coindesk 6, etherscan.io, binance, trmlabs, news.bitcoin.com, pump.fun), finans / resmi (finance.yahoo, sec.gov), teknoloji (techcrunch 4, blog.google).
- İlk paylaşım farkı (Bluesky − Reddit, saat, n=161): medyan −3,0; çeyrekler −24,5 / +1,9; %10–%90 −60,6 / +20,7. Bluesky daha erken görünüyor (ön sürümde medyan −0,8), ama pencereler simetrik değil (Reddit 24 saat önce başlıyor, 8 saat sonra bitiyor) → öncülük iddiası yapılmaz. Ortak linkler büyük ölçüde aynı haberin iki platformda paylaşılması.
- "Yaygın domain" listesi `src/bluesky_pilot.py` → `COMMON` (youtube, x.com, google, wikipedia, sosyal medya, github, t.me, discord …).

## 4. Moderasyon (karar 8)
- Toplama boyunca (2026-12-01'e kadar) moderasyon işareti alan hesap: takendown 131.798, throttled 48.336, suspended 2 (tüm Bluesky, linkli olmayanlar dahil). Ön sürümde (pilot haftası) 29.058 / 13.211.
- Pilot penceresinde linkli gönderisi olan yazarların %1,22'si işaretli (6.042 / 493.771); **kripto bayraklı yazarlarda %2,07** (139 / 6.715), yani ~1,7 kat (ön sürümde de 1,7 kat). Zayıf etiketlerin isabetini sınamak için yan sinyal olabilir.
- İşaretli hesapların satırları Drive'a çıkmadı.

## 5. Profiller (kripto bayraklı yazarlar, public AppView, 2026-11-06)
| | Kripto yazarlar (n=6.705) | Reddit'le eşleşen linki paylaşan kripto yazarlar (n=594) | Sonradan işaretlenen kripto yazarlar (n=13) |
|---|---:|---:|---:|
| Hesap yaşı, gün (medyan; %10) | 716; 52 | 724; 243 | 7; 5 |
| Takipçi (medyan) | 313 | 1.005 | 56 |
| Takip (medyan) | 78 | 358 | 144 |
| Gönderi (medyan) | 3.538 | 6.582 | 2.261 |

- Profiller 2026-11-06'da çekildi, yeniden çekilmedi. 6.954 kripto yazarın 249'unun profili gelmedi (silinmiş/askıda).
- İşaretli 142 kripto yazarın 129'unun profili gelmedi (işaret profil düzeyinde de geçerli). Gelen 13'ü profil çekildikten **sonra** işaretlenmiş: medyan hesap yaşı 7 gün → moderasyonun yakaladığı hesaplar çok genç. n küçük; yalnız yön göstergesi.
- Eşleşen linkleri paylaşanlar daha eski ve daha büyük hesaplar; ortak linkler çoğunlukla haber paylaşımı, koordinasyon değil.
- Profil sayıları yalnız kripto yazarlar için var (DID yalnız onlar için tutuldu, plan §1).

## 6. Sınırlar
- Pencereler simetrik değil (§3); ilk paylaşım farkının işareti bu yüzden yorumlanmaz.
- `crypto` bayrağı kelime/cashtag kalıbı; yanlış pozitifi var (ör. `$` ile başlayan kısaltmalar).
- 24 saatlik eşleşme link düzeyinde. Hesap–hesap kenarı (`reddit_bluesky`) sonradan kuruldu, ama "aynı linki paylaştılar" demek, "aynı kişi" değil.
- Bluesky sayıları silmelerle küçülebilir (ön sürüm → bu sürüm %7,5); toplama bittiği için bundan sonra değişmez.

## 7. Öneriler ve durumları
1. ~~Sürekli toplama~~ → toplama 2026-12-01'e kadar sürdü ve bitti (karar 13).
2. Platformlar arası kenar: `reddit_bluesky` kuruldu ([veri sözlüğü §7.6](veri-sozlugu.md)), ama **modele ve grafa girmez** (karar 15): 33 günde 425 link, 347 Reddit yazarı (%0,15); bu yazarlarda zayıf etiket sinyali sayılamayacak kadar az (şüpheli 3). Pilotun sorusunun cevabı olumsuz: kripto subreddit'leriyle Bluesky arasında ortak link neredeyse yok.
3. ~~Bluesky içi Co-URL~~ → kurulmayacak (karar 15).
