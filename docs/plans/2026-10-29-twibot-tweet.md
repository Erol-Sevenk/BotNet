# Plan — TwiBot Tweet'leri (2026-10-29)

**Durum:** Onaylandı (2026-10-29). Üst plan: [2026-10-24-twibot-yukleme.md](2026-10-24-twibot-yukleme.md) 7. adım. Sözlük: [../veri-sozlugu.md](../veri-sozlugu.md).

## Amaç
Tweet tablosu ve tweet'lerdeki linklerin URL tablosu — Co-URL ve eş zamanlı paylaşım kenarlarının hammaddesi.

## Adımlar
1. **Biçim keşfi** (`notebooks/04_twibot_tweet.ipynb`, kısa hücre): TwiBot-22 `tweet_*.json` dosya listesi ve boyutları; ilk kayıtların alan yolları, türleri ve doluluk oranı (değer yok). TwiBot-20 tweet'leri (`node.json`, `t…` kayıtları): zaman ve genişletilmiş link (`entities.urls.expanded_url`) var mı — yoksa TwiBot-20'de Co-URL çok sınırlı.
2. **Tweet → Parquet** (`src/twibot_tweets.py`): dosya dosya Colab yerel diskine kopyala → Parquet → sil (~100 GB ham diske sığsın); düşerse kaldığı dosyadan devam. Çıktı `İŞLENMİŞ/twibot22_temiz/tweet/`. Sütunlar keşifte kesinleşir (tahmin: `id`, `author_id`, `created_at`, `text`, `lang`, `conversation_id`, `in_reply_to_user_id`, `referenced_tweets`, sayılar, `possibly_sensitive`, `source`).
3. **URL tablosu** (`tweet_url.parquet`): tweet ID, yazar, zaman, genişletilmiş link, domain, normalize link (küçük harf, `www`/`utm_*`/sondaki `/` atılır — Bluesky planıyla aynı); twitter.com/x.com iç linkleri bayrakla.
4. **Özet sayılar:** tweet sayısı, linkli tweet oranı, en çok paylaşılan domain'ler, bot × insan link paylaşım oranı, kısaltıcı payı → Co-URL kenarının tanımı (dışlanacak yaygın domain'ler).
5. **Veri sözlüğüne tweet bölümü.**

## Kapsam dışı
Co-URL / eş zamanlı paylaşım kenarlarını üretmek (4. adımın sayılarından sonra ayrı plan); kısaltılmış linkleri açmak (OSINT füzyon planı).

## Gizlilik
Tweet metni yalnız ekip Drive'ında; not defteri çıktısında ve raporlarda yalnız sayılar.

## Süre
1. adım birkaç dakika; dönüşüm keşiften sonra belli olur (tahmin Colab'da 1–3 saat).

## İlerleme
