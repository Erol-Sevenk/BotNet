# Plan — Kısaltılmış Linkleri Açma (2026-11-06)

**Durum:** Onaylandı (Faruk, 2026-11-06).

## Neden
- Pilot haftasında Bluesky'da 216.627 farklı kısa link var (27 kısaltıcı; dlvr.it 72 bin, bit.ly 50 bin, is.gd 29 bin). Açılmadıkça başka platformdaki uzun linkle eşleşmiyor ve OSINT listelerindeki zararlı URL'lerle karşılaştırılamıyor.
- Kısa linkler zamanla ölüyor; zararlı olanlar çabuk kapatılıyor → toplandıkları günlerde açılmalı.
- Reddit'te yalnız 10 kısa link (kapsam dışı, sayısı önemsiz); TwiBot'unkiler 2022'den, büyük ölçüde ölü.

## Yöntem — `src/resolve_shorteners.py`
- **Girdi:** `data/interim/bluesky.sqlite` → `links`, kısaltıcı host'lu linkler (`SHORTENERS`, ekip listesi). Son taranan satır numarası saklanır; her çalıştırmada yalnız yeni satırlar taranır.
- **Yalnız kısaltıcıya istek:** yönlendirme izlenmez; yanıttaki `Location` başlığı kaydedilir. Hedef site **hiç ziyaret edilmez** (zararlı sayfaya ev IP'sinden gidilmez). `Location` yine bir kısaltıcıysa en çok 5 adım devam.
- **Hız:** kısaltıcı başına saniyede en çok 2 istek, kısaltıcılar paralel (iş parçacığı). 429 → bekle, sonra yeniden. Gövde okunmaz (yalnız başlık).
- **Durum:** `acildi` (3xx + Location) · `olu` (404/410) · `yonlendirme_yok` (200; ara sayfa veya ölü sayfa) · `hata` (zaman aşımı, 5xx…; 3 denemeye kadar sonraki çalıştırmalarda yeniden).
- **Saklama:** `data/interim/short_urls.sqlite` (kısa link, hedef, adım, durum, HTTP kodu, zaman, deneme). Kişisel veri yok.
- **Çıktı:** `export` → `data/processed/kisaltici.parquet` (`url_norm`, `domain`, `hedef_url`, `hedef_domain`, `hedef_url_norm`, `adim`, `durum`, `http_kodu`, `acilma_zamani`); `url_norm` sütunları `twibot_tweets.url_sql` ile → Drive `İŞLENMİŞ/kisaltici.parquet`. Veri sözlüğüne bölüm.
- **Zamanlama:** Görev Zamanlayıcı, günde bir (Faruk kaydeder: `src/register_shortener_task.ps1`); çalıştırma `run` + `export` + Drive kopyası. Biriken pilot haftası ilk çalıştırmada (~10 saat, dlvr.it belirliyor); sonra günde ~30 bin yeni link, birkaç saat.

## Kullanım
- Co-URL: kısa linkin `url_norm`'u yerine `hedef_url_norm` (bu tabloyla birleştirerek). Kısaltıcıların kendi uyarı sayfalarına yönlenenler (ör. `bitly.com/a/warning`) kendi başına sinyal.
- OSINT eşleşmesi: `hedef_url_norm` / `hedef_domain` ↔ `url_archive.sqlite`.

## Adımlar
1. Betik + küçük örnekle deneme (her kısaltıcıdan birkaç link).
2. Kayıt betiği; Faruk görevi kaydeder.
3. İlk tam çalıştırma, `export`, Drive, veri sözlüğü §10.

## İlerleme
- ✅ 2026-11-06 Adım 1: `src/resolve_shorteners.py` (`run`, `export`, `daily`, `status`). Kuyruk 219.341 kısa link (39 alt alan adı → 23 kısaltıcı; hız sınırı ana kısaltıcı başına). İlk ~3 bin: %95 açıldı, t.ly 2/sn'de 429 veriyor (bekleyip sürüyor). `export` → `İŞLENMİŞ/kisaltici.parquet` (Drive'a kendisi kopyalıyor). Veri sözlüğü §10.
- ⏳ Adım 2: `src/register_shortener_task.ps1` yazıldı; görev kaydı otomatik izinle engellendi → Faruk çalıştırır.
