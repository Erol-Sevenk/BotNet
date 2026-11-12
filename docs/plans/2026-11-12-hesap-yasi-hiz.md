# Hesap yaşı betiğini hızlandırma (2026-11-12)

Onay: Faruk, 2026-11-12.

## Sorun

`src/reddit_author_age.py` yazar başına ~20 sn sürüyor (11-10'dan beri; önce 3–4 sn).
Betiğin kendi temposu yazar başına ~2 sn (2 istek, aralarında `MIN_INTERVAL` = 1 sn).

Ölçüm (16 örnek istek, 2026-11-12 ~12:15 UTC, arka plandaki görev çalışırken):

- Başarılı istek 0,2–2,4 sn.
- 7/16 istek `422 {"error":"Timeout. Maybe slow down a bit"}` ile ~0,5 sn'de döndü;
  retler rastgele dağılıyor (bir saniye sonraki istek geçebiliyor).
- `reddit_pilot.get` bu hatada 15, 30, 45 … sn bekliyor → ret oranı %30–40'ta istek başına
  ortalama 10–20 sn bekleme. Yazar başına sürenin çoğu bu.
- `pythonw` altında stdout olmadığı için "bekleniyor" satırları hiçbir yere yazılmıyordu.

## Değişiklik

1. `reddit_pilot.get`'e iki isteğe bağlı parametre: `backoff` (deneme no → bekleme sn;
   varsayılan `15 * (deneme + 1)`, yani bugünkü davranış) ve `on_retry` (varsayılan: bugünkü
   `print`). Yalnız sunucu "timeout"/5xx dalları `backoff` kullanır; 429 (`X-RateLimit-Reset`)
   ve ağ hatası (30, 60, … sn) dalları değişmez. Aylık indirme (`reddit_pilot.py`) etkilenmez.
2. `reddit_author_age.py`: `backoff = 3 · 2^deneme` (3, 6, 12, 24 … sn; 8 denemede en çok ~12 dk),
   yeniden denemeleri sayar; 1000 yazarlık ilerleme satırına "tekrar: N" eklenir.
3. `MIN_INTERVAL` (saniyede en çok 1 istek) ve paralel istek yokluğu değişmez.

## Doğrulama

- Görev durdurulup yeniden başlatılır (önbellek sayesinde kaldığı yerden sürer).
- İlk saatlerde `reddit_authors.sqlite` saatlik sorgu sayısı (bugün sabah 165–180/sa,
  öğleden sonra 100–120/sa) ve ilk 1000 yazar satırı (sn/yazar, tekrar sayısı) kontrol edilir.
- Hata kaydı (`error`) veya 429 artarsa eski ayara (varsayılan backoff) dönülür.

Beklenen: ~20 → ~8–10 sn/yazar; ≥2 içerikliler (~14 bin kalan) ~16 Kasım yerine ~14 Kasım.

## Sonuç

Uygulandı (`6222608`), görev 2026-11-12 12:28 UTC'de yeniden başladı. İlk saat: 317 yazar
(~11 sn/yazar; önce sabah 165–180/sa, öğleden sonra 100–120/sa), hata 0. ≥2 içerikliler
(~13,5 bin kalan) ~2026-11-14'te biter. İlk 1000 yazar satırındaki "tekrar" sayısı ileride bakılacak.
