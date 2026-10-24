# Reddit Pilot Raporu

**Tarih:** 2026-10-22 · **Plan:** [plans/2026-10-22-veri-toplama.md](plans/2026-10-22-veri-toplama.md) (Adım 5)
**Kaynak:** Arctic Shift API · **Dönem:** 1–30 Eylül 2026 · **Subreddit'ler:** r/CryptoCurrency, r/SatoshiStreetBets, r/pennystocks

## 1. Amaç
Asıl toplamadan önce: (1) Arctic Shift'ten veri çekmenin yapılabilirliği, (2) yanıt grafiğinin anlamlılığı, (3) dış linklerin yoğunluğu ve zararlı URL kaynaklarıyla eşleşmesi, (4) asıl toplamanın ölçeği.

## 2. Yöntem
- **Toplama** (`src/reddit_pilot.py`): `/api/{posts,comments}/search`, `limit=auto`, artan zaman sıralı sayfalama, ≤1 istek/sn, 429/"Timeout" durumunda bekle-tekrar dene.
- **Doğrulama:** Rastgele 1 saatlik pencerede dosya ile API kayıt sayısı karşılaştırıldı: 54 = 54 → sayfalama eksiksiz.
- **Analiz** (`src/reddit_pilot_analyze.py`): yanıt grafiği (yorum yazarı → yanıtlanan yazar; silinmiş hesaplar, kendine yanıt ve isim tabanlı bot hesapları hariç), bağlı bileşenler, karşılıklılık; URL çıkarımı ve domain analizi; zararlı URL arşivi ile tam URL ve host eşleşmesi.
- **VirusTotal** (`src/vt_check_domains.py`): yaygın/bilinen domain'ler hariç en çok geçen 100 domain için domain raporu (101/500 günlük kota kullanıldı).
- **Gizlilik:** Çıktılarda kullanıcı adı yok; kenar listesi tuzlu SHA-256 takma kimliklerle.

## 3. Bulgular

### 3.1 Hacim
| | r/CryptoCurrency | r/pennystocks | r/SatoshiStreetBets |
|---|---|---|---|
| Gönderi | 3.054 | 537 | 71 |
| Yorum | 25.665 | 9.882 | 23 |
| Farklı yazar | 9.730 | 2.149 | 44 |
| Silinmiş yazar oranı | %11,2 | %3,8 | %21,3 |
| Sıkıştırılmış boyut | 2,6 MB | 1,0 MB | 7 KB |

- Hacim beklenenden çok düşük (r/CryptoCurrency ≈ 850 yorum/gün). Arctic Shift'teki veri eksiksiz çekildi; Reddit'teki gerçek hacimle karşılaştırma yapılamadı.
- r/SatoshiStreetBets fiilen ölü → **listeden çıkarılmalı**.
- İndirme ~15 dk sürdü; 30 kez sunucu yoğunluğu nedeniyle bekleme yapıldı.

### 3.2 Yanıt grafiği
| | r/CryptoCurrency | r/pennystocks |
|---|---|---|
| Düğüm / tekil kenar | 7.882 / 17.557 | 1.910 / 4.297 |
| Etkileşim (ağırlık toplamı) | 20.401 | 6.320 |
| Karşılıklılık | %29,9 | %43,2 |
| Bileşen sayısı | 62 | 15 |
| En büyük bileşen | %98,3 | %98,4 |
| Ebeveyni pencere dışında kalan yorum | 1.222 | 184 |
| Silinmiş hesap nedeniyle düşen kenar | 2.758 | 360 |

- Neredeyse tüm kullanıcılar tek dev bileşende → Louvain/PageRank için uygun yapı.
- En çok yanıt alan hesaplar 250–350 gelen yanıt topluyor (ağır kuyruklu dağılım).
- **İsim tabanlı bot tespiti zayıf:** adı "bot" ile biten 6 hesabın bir kısmı (ör. "...Robot") büyük olasılıkla insan. Davranış/ağ tabanlı yaklaşımı destekleyen bir bulgu.

### 3.3 URL'ler
- 6.308 URL geçişi; Reddit dışı **1.647** geçiş, **1.134** tekil URL, **537** domain.
- En sık: snapshot.org (124, DAO oylaması), x.com (90), youtube.com + youtu.be (108), finance.yahoo.com (53), **discord.gg (46)**, sec.gov (32).
- **Zararlı URL arşivi:** tam URL eşleşmesi **0** (Eylül linkleri ↔ Ekim listeleri; beklenen). Host eşleşmelerinin tümü paylaşımlı platformlar (docs.google.com, github.com, t.me, t.co…) → **host eşleştirmesi kullanılamaz; tam URL eşleştirmesi gerekli**.

### 3.4 VirusTotal (100 domain)
**8 domain** en az bir motor tarafından zararlı/şüpheli işaretlendi:

| Domain | Zararlı | Şüpheli | Kayıt tarihi | Geçiş / farklı yazar | Not |
|---|---|---|---|---|---|
| merlin.finance | 11 | 2 | 2025-04 | 4 / 3 | alphaMountain: **Phishing** |
| exchange.taxi | 5 | 1 | 2026-04 | 4 / 2 | |
| ltcbet.win | 2 | 3 | **2026-08** | 4 / 1 | Kumar, şüpheli |
| pump.fun | 2 | 0 | 2023-09 | 9 / 7 | Meme coin platformu; itibar −1 |
| giveth.io | 0 | 2 | 2016-11 | 2 / 1 | |
| pr.report | 1 | 0 | 2015-10 | 5 / 3 | r/pennystocks |
| kycnot.me | 1 | 0 | 2020-06 | 4 / 3 | |
| cryptorider.net | 0 | 1 | **2026-08-30** | 2 / 1 | "Yeni kayıtlı site" |

- **Yeni kayıtlı domain sinyali güçlü:** 100 domain'den 16'sı 2025 ve sonrasında kayıtlı; 4'ü Ağustos–Eylül 2026'da, yani paylaşıldıkları aydan günler önce kaydedilmiş (solanawitches.com 07.09, cryptokoincap.com 02.09, cryptorider.net 30.08, commentod.com 23.08).
- Tek motorun işaretlediği domain'ler (pr.report, kycnot.me, giveth.io) yanlış pozitif olabilir → eşik olarak **≥2 motor** önerilir.
- 2 domain geçersiz biçim (HTTP 400), 1 domain VT'de kayıtsız (404).

## 4. Sonuç ve Öneriler (asıl toplama)
1. **Subreddit listesi:** r/SatoshiStreetBets çıkarılsın. Hacim düşük olduğundan liste genişletilsin: r/CryptoCurrency, r/pennystocks + r/Bitcoin, r/CryptoMarkets, r/wallstreetbets, r/stocks (her biri önce 1 haftalık hacim testiyle). → Uygulama: [plans/2026-10-24-reddit-asil-toplama.md](plans/2026-10-24-reddit-asil-toplama.md) (wallstreetbets çıkarıldı, CryptoMoonShots eklendi).
2. **Dönem:** 6 ay (Nisan–Eylül 2026). Tahmini boyut sıkıştırılmış < 100 MB — disk ve süre sorun değil.
3. **Zaman uyumu:** Zararlı URL arşivi bugün başladı. Ekim 2026 sonrası veriyi Arctic Shift'ten **aylık** (36 saatlik gecikmeden sonra) çekmek, arşivle eşleşmeyi anlamlı kılar ve erken uyarı metriğini mümkün kılar.
4. **URL eşleştirme:** Tam URL (normalize edilmiş) + VirusTotal URL raporu; domain raporu yalnız ek özellik.
5. **Yeni özellikler:** domain kayıt yaşı (paylaşım tarihi − kayıt tarihi), VT motor sayısı, aynı domain'i paylaşan farklı hesap sayısı.
6. **Bilinen domain filtresi:** Elle yazılmış liste yerine Tranco popülerlik listesi (ücretsiz, akademik) kullanılsın.

## 5. Sınırlılıklar
- Arctic Shift'in kapsama oranı bilinmiyor; Reddit API onayı gelirse karşılaştırma yapılacak.
- Moderatörce kaldırılan içerik oranı ölçülemedi (`removed_by_category` alanı API'de yok).
- Bot etiketi yok; bulgular keşif amaçlı.

## 6. Dosyalar
| Dosya | İçerik |
|---|---|
| `data/raw/reddit-arcticshift/*.jsonl.gz` | Ham gönderi/yorumlar (manifest'te) |
| `data/processed/reddit_pilot_edges.csv` | Takma kimlikli yanıt kenarları |
| `data/processed/reddit_pilot_domains.csv` | Domain'ler, geçiş/yazar sayıları, arşiv eşleşmesi |
| `data/processed/reddit_pilot_stats.json` | Tüm istatistikler |
| `data/interim/vt_domains.sqlite` | VirusTotal domain sonuçları (önbellek) |
