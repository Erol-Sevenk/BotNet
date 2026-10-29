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
- ✅ 2026-10-29 **1. adım biçim keşfi** (`cd9679f`, Colab; dosya başına 2.000 tweet, ilk ve son dosya):
  - TwiBot-22: 9 dosya `tweet_0…8.json`, 104,4 GB (10–12,5 GB). İlk ve son dosya aynı şema. `id` `t…` metin; `author_id`, `conversation_id`, `in_reply_to_user_id` **öneksiz tamsayı**. `created_at` ISO (`9999-99-99 99:99:99+99:99`). `entities.urls[].expanded_url` tweet'lerin %24–27'sinde; `entities.media` %17–22 (Twitter fotoğraf sayfaları); `user_mentions` %69–77 (id + kullanıcı adı); `hashtags` %16–22; `geo` ≤%2. **Hep boş:** `referenced_tweets`, `attachments`, `context_annotations`, `reply_settings`, `withheld`, `quote_count`, `reply_count` → retweet bilgisi tweet kaydında yok.
  - TwiBot-20: `node.json`'da önce 229.580 kullanıcı, sonra tweet'ler; tweet'lerde **yalnız `id` ve `text`** (zaman, yazar, link alanı yok; metindeki linkler t.co).
  - **Tasarım kararları (onay 2026-10-29):** TwiBot-20'de URL tablosu yok (t.co her paylaşımda farklı → eşleşmez; zaman yok → eş zamanlılık yok); tweet tablosu yalnız id + yazar (`post` kenarından) + metin. TwiBot-22'de öneksiz ID'lere `u`/`t` eklenir; `retweet` = metin "RT @" ile başlıyor veya `retweeted` kenarının kaynağı (retweet'ler orijinalin linkini taşır → Co-URL'de ayrılmalı); bahsedilen hesapların kullanıcı adları, `geo`, medya alınmaz; hep boş alanlar yalnız kontrol dosyasında sayılır. Çıktılar kaynak dosya başına bölümlü: `tweet/kaynak=tweet_N/`, `tweet_url/kaynak=tweet_N/`, `tweet_kontrol/tweet_N.json`.
- ✅ 2026-10-29 **2–3. adım kodu:** `src/twibot_tweets.py` (`tw22`, `tw20`) + `notebooks/04_twibot_tweet.ipynb` (dönüşüm sürümü). Sahte veriyle: iki dosya, yeniden çalıştırmada atlama, retweet bayrağı (metin + kenar), öneklendirme, URL normalizasyonu (şema/`www`/port/`utm_*`/`#`/sondaki `/`; iç link ve kısaltıcı bayrakları), TwiBot-20 yazar eşlemesi doğrulandı. DuckDB 2.0'ın lambda değişikliği nedeniyle liste kavrama yazımı kullanıldı.
- ✅ 2026-10-30 **Colab'da gerçek çalıştırma** (TwiBot-22 41 dk, TwiBot-20 1 dk):
  - TwiBot-22: **88.217.457 tweet** (8 dosya × 10 M + 8,2 M). Tekrar ID, okunamayan `created_at`, kullanıcı tablosunda olmayan yazar: **0**. Retweet 30,3 M (%34,3); linkli tweet 25,2 M (%28,6); URL satırı 27,3 M — iç link 8,18 M (%30,0), kısaltıcı 4,09 M (%15,0), retweet'ten 3,42 M (%12,5). `created_at` 2006-03-21 (Twitter'ın ilk tweet'i) → 2022-03-15: hesapların geçmiş zaman çizelgeleri de var, eş zamanlılık için zaman penceresi şart.
  - Örneklemde boş sanılan alanlar tweet'lerin bir kısmında dolu: `context_annotations`, `reply_settings`, `quote_count`, `reply_count` 7,67 M (%8,7); `referenced_tweets` 4,69 M (%5,3); `attachments` 1,74 M; `withheld` 1.684. Tabloya alınmadı: retweet zaten metinden ("RT @"), yanıt `in_reply_to_user_id`'den, alıntı iç linkten (`ic_link`) görülüyor — yeniden dönüştürmeye gerek yok.
  - TwiBot-20: **33.488.192 tweet**, hepsinin yazarı `post` kenarından bulundu; tekrar ID ve boş metin 0.
- ✅ 2026-10-30 **4. adım kodu:** `twibot_tweets.py ozet` → `twibot22_temiz/tweet_ozet.json` (sınıf başına tweet/link/retweet oranı, yıl dağılımı, ≥100 hesabın paylaştığı ilk 40 domain, Co-URL adayları: iç link/kısaltıcı/retweet dışı linkte hesap sayısı dağılımı, bot–bot/bot–insan/insan–insan çiftleri, en çok çift üreten domain'ler, k 2–100 linklerden tekil hesap çiftleri). Not defterine özet hücresi eklendi. ⏳ Colab'da çalıştırma (Faruk).
