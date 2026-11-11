# Bluesky toplayıcı: geri sarmada kopma düzeltmesi (2026-11-11, onaylı)

## Sorun
2026-11-11 ~07:00 UTC'den beri toplayıcı geri sararken 10–15 sn'de bir `ConnectionClosedError: no close frame`
ile kopuyor. Ölçüm (salt-okuma, aynı cursor, us-east):

| okuma | sonuç |
|---|---|
| sınırsız | 60 sn kopmadı, 29.208 olay, 15 dk açık kapandı |
| olay başına 20 ms (~50 olay/sn, toplayıcının 3× sınırına yakın) | 23 sn'de koptu |
| canlı (cursor'suz), us-east ve us-west | ikisi de 90 sn kopmadı |

→ Sunucu geri sarmada yavaş okuyanı kesiyor; sebep `REPLAY_SPEED = 3` sınırı.

us-west'e geçiş elendi: `seq` sunucuya özel (aynı anda us-east 27,06 milyar, us-west 28,00 milyar),
kayıtlı cursor us-west'te HTTP 400; geçiş için cursor'ın elle eşlenmesi gerekir, yazılım da aynı.

## Değişiklik (`src/bluesky_pilot.py`, `run()`)
- Geri sarma sırasında bağlantı koparsa sonraki bağlantılarda sınır kapanır (sınırsız okuma).
- Canlıya yetişince sınır yeniden açılır → uzun açıklarda ilk deneme yine ev hattını korur.
- Log'a bir kez "geri sarma sınırı kapatıldı" yazılır.

## Uygulama
1. Kod değişikliği.
2. `VeriMadenciligi-BlueskyPilot` görevini durdur → başlat (kayıtlı seq'ten devam; tekrarlar zararsız).
3. Doğrulama: log'da kopmaların bitmesi, `status`'ta son olay dakikasının canlıya yetişmesi.

## Sonuç
Görev 09:00:41 UTC'de yeniden başlatıldı. Sınırlı geri sarma 13 sn'de koptu → "geri sarma sınırı kapatıldı"
→ yeni bağlantı 3 sn'de canlıya yetişti → sınır yeniden açık. 09:01 UTC `status`: son olay dakikası 09:01,
son 24 saat kapsama %100,0. us-east'te kalındı.
