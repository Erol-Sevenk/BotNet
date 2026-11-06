# Plan — Reddit Kenar Tabloları (2026-11-06)

**Durum:** Onaylandı (Faruk, 2026-11-06: "Reddit için de kenar tablosu üretelim"). İlişki listesi 2026-11-06 önerisinden.

## Amaç
TwiBot-22 `edge_turetilmis/` (veri sözlüğü §4.10) ile **aynı şema ve aynı kurallarla** Reddit kenarları: Erol'un grafik kodu iki veri setinde değişmeden çalışsın, her ekip üyesi kenarı ayrı birleştirmelerle kurmasın.

## Çıktı — `İŞLENMİŞ/reddit_temiz/edge_turetilmis/`
`relation=<ad>/data.parquet`: `source_id`, `target_id`, `weight` (+ `kontrol.json`). Hive bölümlü, TwiBot'taki gibi okunur.

| İlişki | Yön | Tanım | Ağırlık |
|---|---|---|---|
| `yanit` | yönlü | yorum yazarı → yanıtlanan gönderi/yorumun yazarı | yanıt sayısı |
| `bahis` | yönlü | yazar → metinde bahsettiği hesap (`mention_ids`) | bahis sayısı |
| `co_url` | yönsüz (`source_id < target_id`) | iki yazar aynı linki paylaşmış | ortak link sayısı |
| `es_zamanli` | yönsüz | ilk paylaşımlar koordinasyon aralığı içinde | o ortak link sayısı (`co_url` alt kümesi) |
| `reddit_bluesky` | `r_…` → `b_…` | aynı linki iki platformda ≤ 24 saat arayla paylaşmış | o ortak link sayısı |

## Kurallar (TwiBot Co-URL planıyla aynı)
- Kendine kenar ve silinmiş yazar (NULL) yok.
- Co-URL adayları: Reddit içi link (`reddit_ici`), ana sayfa (`url_norm = domain`) dışarıda. Kısa linkler `İŞLENMİŞ/kisaltici.parquet`'te açıldıysa **hedef** `url_norm` ile, açılmadıysa dışarıda.
- Link × hesap: hesabın linki ilk paylaşma zamanı; yalnız **2 ≤ k ≤ 100** hesabın paylaştığı linkler (`reddit_bluesky`'de k iki platformun toplamı).
- Koordinasyon aralığı veriden: ilk iki hesabın ilk paylaşımı arasındaki sürenin %10'luk dilimi (TwiBot'ta 776 sn).
- **Ağırlık eşiği uygulanmaz:** tüm çiftler saklanır, eşik modelde seçilir. Reddit'te etiket yok → eşik TwiBot-22 val'de seçilir ya da altın setle doğrulanır; `kontrol.json` eşik başına kenar ve kapsam sayılarını verir.

## Uygulama
- `src/reddit_edges.py <İŞLENMİŞ> <yerel çalışma klasörü>` (DuckDB; girdiler `reddit_temiz/`, varsa `bluesky/` ve `kisaltici.parquet`). Her çalıştırmada yeniden hesaplar (aylık yenileme).
- `notebooks/09_reddit_kenar.ipynb` (Colab, karar 9), 05'in kalıbı.
- Veri sözlüğü §7.6.

## Sınırlar
- `reddit_bluesky` dönemi: Bluesky 2026-10-29'dan itibaren, Reddit şimdilik 2026-10-31'e kadar → ilk sürümde yalnız ~2,5 günlük ortak dönem. Aralık başında (Reddit Kasım + Bluesky Kasım) yeniden çalıştırılır.
- Hesap eşleştirmesi yok: `reddit_bluesky` "aynı linki paylaştılar" demek.

## İlerleme
- ✅ 2026-11-06 `src/reddit_edges.py` + `notebooks/09_reddit_kenar.ipynb`; Drive verisinin yerel kopyasında denendi (birkaç sn): yanit 864.702 kenar (yazarların %88'i), bahis 1.202, co_url 3.537 (%0,8), es_zamanli 87 (aralık 335 sn), reddit_bluesky 1.274 (65 link, 79 Reddit yazarı). Veri sözlüğü §7.6.
- ✅ 2026-11-06 09 Colab'da çalıştı (0,6 dk): tüm sayılar yerel denemeyle bire bir aynı; çıktı Drive `reddit_temiz/edge_turetilmis/`. Eşik ≥2'de `yanit` 92.737 kenar (%19 yazar), `co_url` 108, `reddit_bluesky` 2 → Reddit tarafında ana yapı yanıt kenarı.
- ⏳ Aralık başında (Reddit + Bluesky Kasım, kısa linkler açılmış hâlde) 09 yeniden.
