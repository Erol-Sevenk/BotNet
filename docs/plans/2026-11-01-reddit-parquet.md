# Plan — Reddit → Parquet (2026-11-01)

**Durum:** Onaylandı (2026-11-01). Colab'da çalışır (karar 9).

## Amaç
Reddit ham verisini (Arctic Shift, Nisan–Eylül 2026, 6 subreddit) TwiBot temiz katmanıyla aynı düzende Parquet'e çevirmek: takma kimlikli, sorgulanabilir, Bluesky raporu ve zayıf etiketler için hazır.

## Biçim keşfi (yerel, 3 sn)
- 74 dosya, 113 MB. Gönderi 75.037, yorum 1.075.179. Tekrar ID yok, dosyalar arası tekrar yok, dosyanın tarih aralığı dışında kayıt yok, subreddit ↔ dosya adı uyumlu.
- **SatoshiStreetBets:** yalnız pilot Eylül dosyası (71 gönderi, 23 yorum); asıl toplamada "ölü" diye çıkarılmıştı → **dışarıda**.
- Silinmiş yazar (`[deleted]`): gönderi 1.779 (%2,4), yorum 100.414 (%9,3). AutoModerator 695 / 8.548.
- Kaldırılmış metin: gönderilerin **%47,5'i** `[removed]` (35.671), yorumların %9,0'u (96.487); `[deleted]` 184 / 3.928. Moderasyon izi → ayrı sütun.
- Moderatör yorumu (`distinguished = moderator`) 18.191.
- Yorumların %98,4'ünün gönderisi, %98,7'sinin üst öğesi veride var.
- Yazar: 38.786 (gönderi), 155.404 (yorum), 12.681 ortak. Ad ↔ `author_fullname` bire bir; `author_fullname` bazı yazarlarda boş.
- Gönderi `url`'lerinin 62.632'si Reddit içi (metin gönderisi, galeri).

## Girdi
Drive `02_Veri/HAM/reddit-arcticshift/` (ham dosyalar bir kere yüklenir; aylık yenilemede yeni aylar eklenir). Not defteri her dosyanın SHA-256'sını depodaki `data/raw/MANIFEST.csv` ile karşılaştırır; farklıysa durur.

## Çıktı
Drive `İŞLENMİŞ/reddit_temiz/` (yerel diskte üretilir, `.tmp` adıyla kopyalanır, ad değiştirilir):

| Tablo | İçerik |
|---|---|
| `post.parquet` | `id` (`t3_…`), `author_id`, `created_at`, `subreddit`, `title`, `selftext`, `url`, `score`, `num_comments`, `flair`, `metin_durumu` (dolu / bos / kaldirildi / silindi), `mention_ids` |
| `comment.parquet` | `id` (`t1_…`), `author_id`, `created_at`, `subreddit`, `link_id`, `parent_id`, `body`, `score`, `moderator`, `metin_durumu`, `mention_ids` |
| `author.parquet` | `author_id`, gönderi / yorum / moderatör yorumu sayısı, ilk / son görülme, subreddit sayısı, `ad_bot_kalibi` (AutoModerator veya adı "bot" ile biten — veri kaynaklarındaki "kendini bot tanıtan" kontrol grubu; ad gittikten sonra hesaplanamaz) |
| `url.parquet` | kaynak ID, `author_id`, `created_at`, `subreddit`, `kaynak` (gönderi linki / gönderi metni / yorum), `url`, `domain`, `url_norm`, `reddit_ici`, `kisaltici`. Normalizasyon TwiBot / Bluesky ile aynı kural |
| `kontrol.json` | dosya ve manifest kontrolü, satır sayıları, metin durumu, bahis maskeleme, takma kimlik çakışması, URL sayıları |

## Gizlilik
- `author_id = 'r_' + sha256(tuz + küçük harf ad)[:12]`; tuz Reddit pilotu ve Bluesky ile aynı. Silinmiş yazar → NULL. `author_fullname` alınmaz. Çakışma kontrol dosyasında.
- **Tuz Colab gizli anahtarında** (`PSEUDONYM_SALT`, Faruk'un hesabı; değer yereldeki `data/interim/.pseudonym_salt`). Betik ortam değişkeninden okur, ekrana basmaz; SQL metnine gömülmez.
- Metindeki `u/kullanıcı` bahisleri ve `reddit.com/u|user/…` profil linkleri maskelenir (`[kullanici]`); bahsedilen hesaplar `mention_ids`'te takma kimlikle.
- Ad ↔ takma kimlik eşlemesi bu planda üretilmez (ortak Drive'a konamaz); gerektiğinde tuz + yerel ham veriyle yerelde üretilir — elle etiketleme planında.

## Adımlar
1. `src/reddit_parquet.py` + `notebooks/06_reddit_parquet.ipynb` (04/05 ile aynı yapı: klonlama, Drive bağlama, çalıştırma, kontrol, ayırma). Her çalıştırmada baştan üretir; aylık yenilemede yeni dosyalar kendiliğinden girer.
2. Yerelde sahte veriyle test (bağımsız hesapla karşılaştırma) → push.
3. Faruk: ham veriyi Drive'a yükler (yoksa), `PSEUDONYM_SALT` gizli anahtarını ekler, not defterini çalıştırır, kontrol çıktısını paylaşır.
4. Belgeler: sonuçlar bu planın ilerleme bölümüne; veri sözlüğüne Reddit bölümü ve sürüm satırı.

## Kapsam dışı
Yanıt grafiği kenarları (`parent_id` ile tek birleştirme; sonra / Erol), zayıf etiket skorları, hesap yaşı, OSINT eşleşmesi, Reddit–Bluesky Co-URL (Bluesky raporunda), aylık indirmenin Colab'a taşınması.

## İlerleme
- ✅ 2026-11-01 — 1–2. adım: `src/reddit_parquet.py` + `notebooks/06_reddit_parquet.ipynb`. Link normalizasyonu için `twibot_tweets.URL_SQL` → `url_sql()` fonksiyonuna ayrıldı (TwiBot çıktısı eskisiyle birebir aynı, regresyon testi). Sahte veri testi: takma kimlik (büyük/küçük harf), bahis ve profil linki maskeleme, metin durumu, `author` sayıları, link çıkarma (markdown, `&amp;`, `\_`), manifest uyuşmazlığında durma — bağımsız Python hesabıyla aynı. Tuz SQL metnine girmiyor (parametreli değişken). Gerçek veride yerel deneme (0,1 dk): 72 dosya manifestle eşleşti; 74.966 gönderi, 1.075.156 yorum, 181.482 yazar; çakışma 0, maskeden kalan 0. Boş `url`'li 1.773 silinmiş gönderi link tablosundan çıkarıldı (denemede yakalandı).
- ⏳ Colab çalıştırması (Faruk) → sonuçlar buraya, sözlüğe Reddit bölümü.
