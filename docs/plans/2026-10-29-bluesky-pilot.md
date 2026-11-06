# Plan — Bluesky 1 Haftalık Pilot (2026-10-29)

**Durum:** Onaylandı (2026-10-29). Karar: `docs/kararlar.md` 2 ve 6 (danışman onayı 2026-10-28).

## Pilotun cevaplayacağı soru
1. Bir haftada Reddit (6 subreddit) ile Bluesky arasında **aynı dönemde** kaç ortak link çıkıyor? (Platformlar arası Co-URL kenarı veri üretir mi?)
2. Faruk'un bilgisayarında bir hafta kesintisiz toplama gerçekçi mi? (Kesinti, disk, bant genişliği.)

## 1. Toplama — `src/bluesky_pilot.py run`
- Kaynak: Jetstream v2 (herkese açık, anahtarsız); yalnız `app.bsky.feed.post` commit'leri + hesap olayları.
- Yalnız **linkli gönderiler**, alanlar: gönderi anahtarı (DID+rkey hash'i), yazar takma kimliği (`b_…`, Reddit'teki tuzlu hash), zaman, link (facet + dış bağlantı önizlemesi), dil, kripto bayrağı. **Metin saklanmaz** (kripto bayrağı denemedeki kalıpla hesaplanıp metin atılır).
- Silme: silinen gönderi silinir. Hesap olayları (karar 8, `docs/kararlar.md`): `deleted`/`deactivated` → hesabın tüm satırları silinir; moderasyon (`takendown`, `throttled` vb.) → satırlar kalır, hesap yerel durum tablosunda işaretlenir; yeniden aktifleşirse işaret kalkar.
- Düzenleme (`update`): gönderinin linkleri yenisiyle değiştirilir.
- Gerçek DID yalnız kripto bayraklı yazarlar için ayrı yerel tabloda (sonda profil çekmek için); bilgisayardan çıkmaz (Drive/GitHub yok).
- Kesinti: son olay numarası (cursor) düzenli kaydedilir, kopunca kalınan yerden devam; kurtarılamayan boşluklar oturum tablosuna yazılır → kapsama oranı ölçülür.
- Depolama: `data/interim/bluesky.sqlite` (git'e girmez). Hafta sonunda yalnız takma kimlikli tablo Drive'a.
- Tahmin: günde ~470 bin linkli gönderi, hafta ~3,3 M satır, ~0,5 GB; trafik günde 2–3 GB (kısa denemede ölçülecek).
- Çalıştırma: Görev Zamanlayıcı, oturum açılınca başla + çökerse yeniden başlat (`src/register_bluesky_task.ps1`).

## 2. Reddit tarafı
Hafta bitince (+36 saat) aynı haftanın verisi: `python src/reddit_pilot.py <başlangıç> <bitiş>` → MANIFEST. Yeni kod yok.

## 3. Analiz — `src/bluesky_pilot.py report` (yalnız toplu sayılar)
- Kapsama ve kesintiler; günlük hacim, linkli ve kripto oranı.
- Link normalizasyonu (küçük harf host, `www` ve `utm_*` atılır, sondaki `/`); Reddit'le aynı hafta **tam link** ve **domain** kesişimi; iki platformdaki paylaşım zaman farkı dağılımı.
- Co-URL adayları: iki platformda 24 saat içinde paylaşılan linkler; Bluesky içinde ≥2 hesap.
- Kısaltıcılar (bit.ly, is.gd…): yalnız sayı; açma OSINT füzyon planında.
- Profil (açılış tarihi, takipçi/takip/gönderi): kripto bayraklı + Reddit'le eşleşen hesaplar, public AppView.
- Rapor: `docs/bluesky-pilot-raporu.md`.

## 4. Başarı ölçütü
Sürekli toplamaya geçiş: haftada yaygın domain'ler (youtube, x.com, google…) dışında **≥30 farklı link** iki platformda 24 saat içinde paylaşılmış **ve** kapsama **≥%90**. Değilse: domain düzeyinde kenar veya TwiBot içi Co-URL.

## Kısa deneme sonuçları (2026-10-29, Jetstream v2 us-east, 8 dk)
- 3.635 mesaj/dk; trafik 28,6 MB / 8 dk → **günde ≈ 5,2 GB, haftada ≈ 36 GB** (tahminin üstünde).
- Olaylar: create 27.730 · delete 1.175 · account 184 · update 7 (düzenleme → kayıt yenilenir).
- Zarf: `{"$type": "message", "payload": {...}}`; commit payload: `did, seq (int), time (ISO), rkey, operation, record`; account payload: `account.active`, `account.status`.
- Hesap olayları (8 dk): aktif 142 · takendown 15 · deactivated 14 · deleted 12 · throttled 1.
- `cursor=<seq>` ile devam boşluksuz (kapsayıcı). Zaman damgalı cursor ile **24 saat geri sarma çalıştı**; 72 saatte olay zamanı okunamadı (pencere 24–72 sa arası, belirsiz). → Bilgisayar ≤24 saat kapalı kalırsa veri kaybı yok.
- İlk 8 dk'lık denemede bir kez "keepalive ping timeout" kopması → toplayıcı kopunca son seq'ten yeniden bağlanmalı.

## 5. Adımlar
1. Kısa deneme (10 dk): v2 olay biçimleri, cursor ile devam, geri sarma penceresi, trafik.
2. Betik + `requirements.txt` (`websockets`) + görev kaydı; sahte olaylarla test.
3. Toplama 7 gün; günlük kısa durum kontrolü.
4. Aynı haftanın Reddit verisi.
5. Rapor + `docs/veri-kaynaklari.md` Bluesky bölümü (erişim, saklanan alanlar, geliştirici kurallarına uyum).

## İlerleme
- ✅ 2026-10-29 Adım 1 kısa deneme (sonuçlar yukarıda).
- ✅ 2026-10-29 Adım 2: `src/bluesky_pilot.py` (`run`, `status`) + `src/register_bluesky_task.ps1` + `requirements.txt` (`websockets`). Sahte olaylarla denendi (oluştur/düzenle/sil, bsky iç linki, kendi silinen hesap → satırlar silindi, takendown → işaret, throttled→aktif → işaret kalktı); canlı 75 sn + yeniden başlatmada cursor'dan devam; pencere yokken (pythonw) log'a yazıyor. Canlı örnek: 77 sn'de 804 linkli gönderi (~625/dk, günün saatine bağlı).
- ⏳ Adım 3: görev kaydedildi ve başladı 2026-10-29 15:20 UTC (18:20 TR), bitiş 2026-11-05T16:00 UTC. Reddit aynı hafta: 2026-11-07 sonrası `python src/reddit_pilot.py 2026-10-29 2026-11-06`.
  - ✅ 2026-11-05 16:00 UTC bitti: kapsama %99,98 (tek boşluk 2 dk), 6,58 M satır, 2,2 GB. Bitişten sonra saatlik tetikleyici toplayıcıyı her saat birkaç saniye açtı (~5,8 bin satır pencere dışı; rapor/dışa aktarım pencereyle sınırlı) → görev 2026-11-06'da devre dışı (`Disable-ScheduledTask`).
  - 2026-10-29 18:34 UTC kontrol: 3 sa 14 dk'da kapsama %100 (12 kopma, en uzunu 17:06–17:09 sunucu HTTP 504; hepsi cursor'la kayıpsız). ~730 linkli gönderi/dk, veritabanı ~18 MB/sa → haftada ~3 GB (tahminin üstünde). 2 olay atlandı (`langs` listesinde sayı) → düzeltildi; `status` kapsamayı geçen süreye göre hesaplıyor. Görev 18:37 UTC'de yeniden başlatıldı, cursor'dan devam.
- ⏳ Adım 4: Reddit aralığı **`2026-11-01 2026-11-06`** (sapma: 29–31 Ekim zaten Ekim dosyalarında; `2026-10-29`'dan başlatmak aynı kayıtları ikinci bir dosyaya indirirdi). 36 saat kuralı → **2026-11-07 12:00 UTC (TR 15:00) sonrası**. Bu 12 kısmi Kasım dosyası yalnız pilot raporu için: MANIFEST'e ve Drive `HAM/`'a **girmez** (tam Kasım dosyalarıyla çakışır, 06 tekrar sayar) → `report` çalıştıktan hemen sonra silinir (`manifest.py update` yanlışlıkla eklemesin).
- ✅ 2026-11-06 Adım 5 (ön): `src/bluesky_pilot.py` → `profiles` (6.954 kripto yazar, public AppView), `report` (→ `data/interim/bluesky_pilot_report.json`), `export` (→ `data/processed/bluesky/url_2026-10-29_2026-11-05.parquet` = Drive `İŞLENMİŞ/bluesky/`, 6,56 M satır, 492 MB, moderasyon işaretli hesaplar hariç, ekipteki `url_norm`/`domain`/`kisaltici` sütunlarıyla; veri sözlüğü §9). İlk sürüm `HAM/bluesky-jetstream/`'e normalizasyonsuz konmuştu, aynı gün kaldırıldı. `docs/bluesky-pilot-raporu.md` (Reddit 1 Kasım'a kadar): **ölçüt geçti** (65 yaygın dışı link 24 saatte, kapsama %99,98). `docs/veri-kaynaklari.md` §7. Kalan: Reddit 1–5 Kasım → `report` yeniden → rapordaki sayıları güncelle.
- Sürekli toplama (plan §4, ölçüt geçti): 2026-11-06'da **2026-12-01T00:00 UTC'ye kadar** önerildi (Kasım'ın tamamı = Reddit Kasım dosyasıyla aynı dönem); görevi Faruk yeniden kaydeder (`register_bluesky_task.ps1 -Until 2026-12-01T00:00`). `run` artık bitiş zamanı geçmişse bağlanmadan çıkıyor.
