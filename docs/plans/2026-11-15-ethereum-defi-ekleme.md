# Plan: r/ethereum ve r/defi'nin Reddit veri setine eklenmesi

**Durum:** Onaylandı (Faruk, 2026-11-15). Dayanak: `docs/plans/2026-11-10-subreddit-olcum.md` (ölçüm sonuçları ve karar kuralı). Asıl toplama planına ek: `docs/plans/2026-10-24-reddit-asil-toplama.md`.

## Kapsam
İki subreddit, mevcut 6 ile aynı dönem (2026-04-01 → 2026-11-01), gönderi + yorum. Beklenen hacim (`time_series`, `data/interim/subreddit_olcum/hacim.json`): ethereum 1.376 gönderi / 26.972 yorum, defi 3.616 / 29.239; toplam ~61 bin kayıt, 28 dosya.

## Adımlar
1. **Kod:** `reddit_pilot.SUBREDDITS`'e `ethereum` ve `defi` eklenir; `subreddit_olcum.ADAYLAR`'dan çıkarılır. Başka kod değişmez (`reddit_parquet` ve aylık yenileme listeyi buradan alır).
2. **İndirme:** HesapYasi görevi durdurulur, `python src/reddit_pilot.py 2026-04-01 2026-11-01 ethereum defi` çalışır, görev yeniden başlatılır. Tahmin ~30 dakika.
3. **Kayıt:** `python src/manifest.py update`; dosya sayıları `hacim.json` ile karşılaştırılır; commit.
4. **Drive:** 28 dosya `HAM/reddit-arcticshift/`'e G: üzerinden kopyalanır, SHA-256 ile doğrulanır.
5. **Colab (Faruk):** 06 (114 dosyayla), ardından 09. Sayılar yerel çalıştırmayla karşılaştırılır.
6. **Belgeler:** veri sözlüğü §7 sayıları, `kararlar.md` madde 12, `veri-kaynaklari.md` Reddit bölümü, asıl toplama planına ek not, ölçüm planında karar satırı. Erol'a bildirim taslağı (Faruk gönderir).

## Yan etkiler
- **Hesap yaşı:** betik kuyruğu ham klasörden kurduğu için yeni yazarlar kendiliğinden sıraya girer; kod değişikliği yok. Bitiş birkaç saat uzar (yeni yazar sayısı indirmeden sonra belli olur).
- **Kısa linkler:** yeni subreddit'lerin kısa linklerinin gece görevinin kuyruğuna girip girmediği uygulamada kontrol edilir. Giriyorsa 09, o tur bittikten sonra çalıştırılır.
- **Aralık yenilemesi:** Kasım verisi (2026-12-02 sonrası) 8 subreddit'le iner.
- **Erol:** yazar ve kenar sayıları artar; takma kimlikler aynı tuzla üretildiği için mevcut ID'ler değişmez.

## Sınır
Kazanç 7 günlük örnekte ölçüldü (en fazla 10 çift). 7 aylık gerçek katkı 09'un önce/sonra sayılarıyla raporlanır (önce: `co_url` 3.537 çift).

## İlerleme
- ✅ 2026-11-15 — **1 Kod:** `reddit_pilot.SUBREDDITS` 8 subreddit; `subreddit_olcum.ADAYLAR`'dan ikisi çıkarıldı.
- ✅ 2026-11-15 — **2 İndirme:** 28 dosya, hata ve boş dosya yok. ethereum 1.376 gönderi / 26.991 yorum, defi 3.616 / 29.280; `time_series` ile gönderi bire bir, yorum +19 / +41. HesapYasi görevi indirme süresince durduruldu, 18:00 UTC'de yeniden başladı.
- ✅ 2026-11-15 — **3 MANIFEST** güncellendi (+28 satır).
- ✅ 2026-11-15 — **4 Drive:** 28 dosya `HAM/reddit-arcticshift/`'e kopyalandı (86 → 114), SHA-256 farkı 0.
- ✅ 2026-11-15 — **Yerel deneme** (`reddit_parquet` + `reddit_edges`, geçici klasör; Drive'a yazılmadı). 112 dosya kullanıldı (SatoshiStreetBets 2 dosya dışarıda), manifest farkı 0, tekrar ID 0, takma kimlik çakışması 0.

  | | 6 subreddit | 8 subreddit | Fark |
  |---|---:|---:|---:|
  | Gönderi | 82.659 | 87.651 | +4.992 |
  | Yorum | 1.199.444 | 1.255.715 | +56.271 |
  | Yazar | 199.052 | 205.114 | +6.062 (%3,0) |
  | Co-URL adayı link | 26.417 | 29.684 | +3.267 |
  | `yanit` kenarı | 864.702 | 894.463 | +29.761 |
  | `bahis` kenarı | 1.202 | 1.670 | +468 |
  | `co_url` çifti (≥1) / yazar | 3.537 / 1.682 | 3.911 / 1.850 | +374 (%10,6) / +168 |
  | `co_url` çifti (≥2) | 108 | 136 | +28 |
  | `es_zamanli` | 87 | 110 | +23 |
  | `reddit_bluesky` kenarı / Reddit yazarı | 1.274 / 79 | 1.365 / 84 | +91 / +5 |
  | Bluesky'yle ortak link (24 sa) | 65 | 68 | +3 |

  - Koordinasyon aralığı 335 → 442 sn (veriden hesaplanıyor); `es_zamanli` artışının bir kısmı eşiğin genişlemesinden.
  - 1.000 yeni yazar başına ~62 `co_url` çifti; 6 subreddit'in tabanı 17,8. 7 günlük ölçümün yönü tam veride de tutuyor.
- ✅ 2026-11-15 — **Hesap yaşı:** kuyruk 205.138 yazara çıktı (+6.061), 49.556 sırada.
- ✅ 2026-11-15 — **Kısa linkler:** gece görevinin kuyruğu yalnız Bluesky linklerinden kuruluyor (`resolve_shorteners.scan`); Reddit'ten beslenmiyor. 09 için bekleme gerekmez.
- ✅ 2026-11-15 — **6 Belgeler:** veri sözlüğü §7 (yerel deneme sayıları), `kararlar.md` madde 12, `veri-kaynaklari.md`, asıl toplama planına ek not.
- ✅ 2026-11-16 — **5 Colab (Faruk):** push edildi (`417ce3c`), 06 (1,5 dk) ve 09 (0,9 dk) çalıştı. Tablodaki bütün sayılar yerel denemeyle bire bir aynı; 112 dosya, manifest farkı 0, tekrar ID 0, takma kimlik çakışması 0, koordinasyon aralığı 442 sn. Çıktılar Drive `İŞLENMİŞ/reddit_temiz/`'de.
- ⏳ Erol'a bildirim (Faruk gönderir).
