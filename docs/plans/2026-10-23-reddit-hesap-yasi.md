# Plan — Reddit Hesap Yaşı Vekil Özelliği (2026-10-23)

**Durum:** Onaylandı (2026-10-23)

## Bağlam
- Reddit API talebi reddedildi → hesap açılış tarihi alınamıyor.
- Arctic Shift `/api/users/search` hesap yaşı vermiyor ve istatistikleri bayat (yorum: 2025-03-25, gönderi: 2025-08-26 güncellemesi); yeni hesaplar boş dönüyor.
- `/api/{comments,posts}/search?author=<ad>&sort=asc&limit=1` güncel ve çalışıyor (~1,5 sn/istek).

## Karar
- Vekil özellik: `first_seen = min(ilk yorum, ilk gönderi)` (Reddit genelinde, subreddit filtresi yok).
- Yalnız seçili yazarlar için toplanır (dış link paylaşanlar, şüpheli topluluklar, PageRank üst dilimi); tüm yazarlar için günler sürer.

## Uygulama
- `src/reddit_author_age.py`: girdi yazar listesi (CSV `author` sütunu) veya ham veriden en aktif N yazar; `reddit_pilot.get` ile istek (bekle-tekrar dene hazır); sonuç `data/interim/reddit_authors.sqlite`'ta önbellek, yarıda kalırsa kaldığı yerden devam.
- Önbellekte gerçek kullanıcı adları var → yalnız `data/interim/` (git'e girmez); işlenmiş çıktılara takma kimlikle aktarılır.
