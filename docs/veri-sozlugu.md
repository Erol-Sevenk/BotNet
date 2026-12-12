# Veri Sözlüğü

**Kapsam (2026-11-03):** TwiBot-22 ve TwiBot-20 temiz katmanı (kullanıcı, etiket, graf, tweet), TwiBot-22 türetilmiş kenarları (Co-URL, eş zamanlı paylaşım), Reddit temiz katmanı ve türetilmiş kenarları (§7), Cresci-2017 (§8), Bluesky (§9) ve açılan kısa linkler (§10).
İlgili belgeler: [EDA raporu](twibot-eda-raporu.md) (bulgular ve gerekçeler) · [veri kaynakları](veri-kaynaklari.md) (erişim, lisans) · [temizlik planı](plans/2026-10-29-twibot-temizlik.md) (kontrol sonuçları) · [tweet planı](plans/2026-10-29-twibot-tweet.md) (tweet kontrol ve özet sayıları).

> TwiBot verisi ekip içinde kalır (veri sahiplerinin erişim koşulu). Çıktılarda, rapor ve sunumlarda ham satır (kullanıcı adı, açıklama, tweet) yer almaz; yalnız toplu sayılar.

## 1. Erişim

Ortak Drive klasörü `Botnet -Veri Madenciliği` → kendi Drive'ım'a **kısayol** olarak ekle. Colab'da yol:

```
/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri/İŞLENMİŞ/
  twibot22_temiz/   user.parquet · user_features.parquet · label.parquet · list.parquet · hashtag.parquet · edge/ · kontrol.json
                    tweet/ · tweet_url/ · tweet_kontrol/ · tweet_ozet.json · edge_turetilmis/
  twibot20_temiz/   user.parquet · user_features.parquet · label.parquet · edge/ · kontrol.json
                    tweet/ · tweet_kontrol.json
  twibot_ortak_hesap.parquet
  reddit_temiz/     post.parquet · comment.parquet · author.parquet · url.parquet · kontrol.json   (§7)
                    edge_turetilmis/   (§7.6)
                    zayif_etiket.parquet · zayif_etiket_kontrol.json   (§7.8; ⛔ modele özellik değil)
  cresci17/         user.parquet · label.parquet · tweet.parquet · crowdflower.parquet · crowdflower_cevap.parquet · kontrol.json   (§8)
  cresci17_temiz/   user.parquet · user_features.parquet · label.parquet · kontrol.json   (§8.7; dış test için bunu kullan)
  bluesky/          url_<başlangıç>_<bitiş>.parquet   (§9)
  kisaltici.parquet   (§10)
  reddit_hesap_yasi.parquet   (§7.7)
  tehdit/           metamask_url.parquet · ozet.json   (§11; Reddit + Bluesky + TwiBot-22 `threat_score`)
  altin_set/        kontrol.json · kart_listesi.json · eslesme.parquet (⛔ uzlaşmaya kadar açma) · etiket.parquet   (§7.9)
  twibot22/, twibot20/   ← temizlik öncesi Parquet (dokunma; kullanma)
```

- Klasör adı `İŞLENMİŞ` Drive'da farklı Unicode biçiminde (NFD) saklanabiliyor; yolu elle yazmak yerine aşağıdaki gibi bul.
- Drive üzerinden sorgu yavaş: önce Colab yerel diskine kopyala (TwiBot-22 ≈ 4,7 GB, birkaç dakika). `notebooks/02_twibot_eda.ipynb`'nin bağlama hücresi bunu yapıyor.

```python
import unicodedata, shutil
from pathlib import Path
import duckdb

data = Path("/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri")
nfc = lambda s: unicodedata.normalize("NFC", s)
processed = next(p for p in data.iterdir() if nfc(p.name) == nfc("İŞLENMİŞ"))
shutil.copytree(processed / "twibot22_temiz", "/content/twibot22_temiz", dirs_exist_ok=True)

T = "/content/twibot22_temiz"
con = duckdb.connect()
con.execute("SET TimeZone = 'UTC'")

# kullanıcı + özellik + etiket
users = con.sql(f"""
    SELECT * FROM '{T}/user.parquet'
    JOIN '{T}/user_features.parquet' USING (id)
    JOIN '{T}/label.parquet' USING (id)""")

# kenarlar: ilişki tipi klasör adından (hive_partitioning) gelir
edge = f"read_parquet('{T}/edge/*/*.parquet', hive_partitioning=true)"
con.sql(f"SELECT relation, count(*) FROM {edge} GROUP BY 1")

# pandas'a: .df()  (1 M satır user tablosu belleğe sığar; 170 M kenarı DuckDB'de süz, sonra .df())
```

## 2. ID'ler

| Önek | Düğüm | Tablo |
|---|---|---|
| `u` | kullanıcı | `user.parquet`, `user_features.parquet`, `label.parquet`; Cresci'de de aynı (§8) |
| `t` | tweet | `tweet/`, `tweet_url/` (§4.7–4.8); Cresci `tweet.parquet` (§8.3) |
| `l` | liste | `list.parquet` (yalnız TwiBot-22) |
| `h` | hashtag | `hashtag.parquet` (yalnız TwiBot-22) |
| `r_` | Reddit yazarı (takma kimlik) | `reddit_temiz/` (§7) |
| `t3_`, `t1_` | Reddit gönderisi, yorumu (Reddit'in kendi önekleri) | `reddit_temiz/` (§7) |
| `b_` | Bluesky yazarı (takma kimlik) | `bluesky/` (§9) |

- ID metin (`VARCHAR`), öneki dahil: `u` + Twitter kullanıcı numarası. Her ilişkinin kaynak ve hedef tipi tek ve sabit (§5).
- İki veri setinde aynı ID = aynı Twitter hesabı (29.806 ortak hesap, §4.6).

## 3. Toplama biçimi (yorumlarken bil)

| | TwiBot-22 | TwiBot-20 |
|---|---|---|
| Toplama | 2022-01-20 → 2022-03-15 (makale) | 2020 (referans tarih 2020-09-05) |
| Kullanıcı ağı | Çeşitlilik gözeten BFS: her genişletmede komşulardan (1.000 takipçi + 1.000 takip edilen) **6 kullanıcı** seçilir | BFS; EDA'ya göre etiketli her hesabın ~21 takip komşusu |
| Etiket | Zayıf denetim (weak supervision) ile; tüm 1 M hesap etiketli | Kitle kaynaklı (crowdsourcing); yalnız 11.826 hesap |
| Sonuç | Seyrek takip grafiği (medyan derece 0–1) | Etiketli hesapların derecesi ~21 sabit; çoğu kenar etiketsiz `support` hesaba |

Kaynak: Feng ve ark., TwiBot-22 (arXiv 2206.04564), Ek A.2 ve Tablo 5–7.

## 4. Tablolar

Tür kısaltmaları: `VARCHAR` metin · `BIGINT` tamsayı · `DOUBLE` ondalık · `BOOLEAN` doğru/yanlış · `TIMESTAMPTZ` zaman damgası (UTC).
**Boş %** sütunu EDA'dan: TwiBot-22 tüm hesaplar (hepsi etiketli), TwiBot-20 yalnız etiketli hesaplar; metinde NULL, sayıda 0 değeri. "insan / bot" sırasıyla.

### 4.1 `user.parquet` — hesap bilgileri (TwiBot-22 1.000.000 · TwiBot-20 229.580 satır)

| Sütun | Tür | Anlam | Boş % TwiBot-22 | Boş % TwiBot-20 | Not |
|---|---|---|---|---|---|
| `id` | VARCHAR | Kullanıcı ID'si (`u…`) | 0 | 0 | Anahtar |
| `created_at` | TIMESTAMPTZ | Hesap açılış zamanı | 0 / 0 | 0 / 0 | 2006 öncesi değerler NULL yapıldı (TwiBot-22'de 2 hesap, 1970) |
| `tarih_gecersiz` | BOOLEAN | `created_at` NULL mı | — | — | Temizlikte eklendi. TwiBot-22: 2, TwiBot-20: 96 hesap |
| `username` | VARCHAR | Kullanıcı adı (@ olmadan) | 0 | 0 | Kişisel veri: çıktıda gösterme |
| `name` | VARCHAR | Görünen ad | ≈0 | ≈0 | 92 / 41 hesapta boş |
| `description` | VARCHAR | Profil açıklaması | 7,8 / 40,6 | 9,4 / 15,7 | Boş olması bot sinyali (TwiBot-22) |
| `location` | VARCHAR | Serbest metin konum | 25,9 / 49,4 | 27,6 / 30,4 | Normalize edilmemiş |
| `url` | VARCHAR | Profildeki link (t.co kısaltması) | 44,9 / 69,1 | 39,3 / 60,4 | |
| `profile_image_url` | VARCHAR | Profil resmi adresi | ≈0 | ≈0 | `default_profile` içeriyorsa varsayılan resim |
| `verified` | BOOLEAN | Doğrulanmış hesap | 0 | 0 | ⚠️ İki sette de doğrulanmış bot yok (§6) |
| `protected` | BOOLEAN | Korumalı (gizli) hesap | 0 | 0 | TwiBot-20'de etiketli korumalı hesap yok |
| `followers_count` | BIGINT | Takipçi sayısı | 1,1 / 5,4 | 0,8 / 1,0 | Toplama anındaki değer |
| `following_count` | BIGINT | Takip edilen sayısı | 0,8 / 2,5 | 0,9 / 0,8 | 5.000 civarında yığılma (Twitter sınırı) |
| `tweet_count` | BIGINT | Toplam tweet sayısı | 1,8 / 8,9 | 1,0 / 0,5 | |
| `listed_count` | BIGINT | Hesabın eklendiği liste sayısı | 20,2 / 51,7 | 17,7 / 31,6 | |
| `entities` | VARCHAR (JSON metni) | Açıklama ve url'deki varlıklar (Twitter API) | 33,0 / 60,9 | 0 / 0 | TwiBot-20'de hep dolu: biçim farkı, karşılaştırmada kullanma. Okuma: `json_extract` |
| `pinned_tweet_id` | tweet ID | Sabitlenmiş tweet | 57,8 / 80,6 | — | Yalnız TwiBot-22 (TwiBot-20'de tamamen boştu, atıldı) |
| `withheld` | VARCHAR (JSON metni) | Ülke bazlı erişim kısıtı | ≈100 | — | Yalnız TwiBot-22, çok az dolu; TwiBot-20'de atıldı |

Temizlikte yapılanlar: metinler kırpıldı, `''` / `'None'` / `'null'` → NULL; TwiBot-20'de metin olan `verified`/`protected` (`"True "`) BOOLEAN'a çevrildi; yalnız NULL içeren sütunlar atıldı. **Eksik değer doldurulmadı** — boş olmak kendisi sinyal (EDA §2).

### 4.2 `user_features.parquet` — türetilmiş özellikler (her kullanıcı, etiketsizler dahil)

Etiket ve split bu tabloda **yok**: `label.parquet` ile `id` üzerinden birleştir (etiketin yanlışlıkla özellik olmaması için).

| Sütun | Tür | Tanım | Tek özellik AUC (train) 22 / 20 |
|---|---|---|---|
| `takipci_takip_orani` | DOUBLE | `followers_count / (following_count + 1)` | 0,78 / 0,75 |
| `hesap_yasi_gun` | BIGINT | Referans tarih − `created_at` (gün). Referans = veri setindeki en yeni açılış: TwiBot-22 2022-03-14, TwiBot-20 2020-09-05 (toplama tarihine vekil) | 0,67 / 0,63 |
| `acilis_yili` | BIGINT | `created_at` yılı | — |
| `aciklama_var` | BOOLEAN | `description` dolu | 0,66 / 0,53 |
| `konum_var` | BOOLEAN | `location` dolu | 0,63 / 0,51 |
| `link_var` | BOOLEAN | `url` dolu | 0,65 / 0,61 |
| `varsayilan_resim` | BOOLEAN | Profil resmi varsayılan | 0,57 / 0,51 |
| `kullanici_adi_uzunluk` | BIGINT | `username` uzunluğu | 0,54 / 0,54 |
| `kullanici_adi_rakam_orani` | DOUBLE | `username` içindeki rakam oranı | 0,59 / 0,55 |
| `ad_uzunluk` | BIGINT | `name` uzunluğu | 0,60 / 0,52 |
| `takip_siniri` | BOOLEAN | `following_count` 4.990–5.010 (Twitter'ın 5.000 takip sınırı; histogram tepesi bu bantta). TwiBot-22 10.466, TwiBot-20 1.533 hesap | — |

- `created_at` NULL ise `hesap_yasi_gun` ve `acilis_yili` NULL; `username`/`name` NULL ise uzunluklar NULL.
- **Ölçekleme ve log dönüşümü yapılmadı** — sayılar ağır kuyruklu (EDA §3); dönüşümü **yalnız train** üzerinde ayarla.

### 4.3 `label.parquet` — etiket ve split

| Sütun | Tür | Değerler |
|---|---|---|
| `id` | VARCHAR | Kullanıcı ID'si |
| `label` | VARCHAR | `human` · `bot` · NULL (TwiBot-20 `support`) |
| `split` | VARCHAR | `train` · `val` · `test` · `support` (yalnız TwiBot-20) |

| | train | val | test | support |
|---|---|---|---|---|
| TwiBot-22 (bot %) | 700.000 (%7,8) | 200.000 (%28,0) | 100.000 (%29,4) | — |
| TwiBot-20 (bot %) | 8.278 (%56,1) | 2.365 (%55,1) | 1.183 (%54,1) | 217.754 (etiketsiz) |

Resmi split'ler korunur (literatürle karşılaştırılabilirlik). TwiBot-22'de split'ler aynı dağılımdan değil (§6).

### 4.4 `list.parquet`, `hashtag.parquet` (yalnız TwiBot-22)

- `list.parquet`: 21.870 liste (`l…`). Makaleye göre ana alanlar: oluşturma zamanı, ad, açıklama, gizli mi, takipçi ve üye sayısı. Sütun adları ve türleri için `DESCRIBE SELECT * FROM '{T}/list.parquet'`.
- `hashtag.parquet`: makaleye göre 5.146.289 hashtag (`h…`): ID ve hashtag adı.
- Temizlikte değiştirilmedi (kopya); iç içe alanlar JSON metni.

### 4.5 `edge/` — kenarlar

| Sütun | Tür | Anlam |
|---|---|---|
| `source_id` | VARCHAR | Kaynak düğüm ID'si |
| `target_id` | VARCHAR | Hedef düğüm ID'si |
| `relation` | VARCHAR | İlişki tipi (klasör adından: `edge/relation=<tip>/`) |

Kontrol (temizlik, `kontrol.json`): iki sette de **tekrar eden kenar, öz döngü, kullanıcı/liste/hashtag tablosunda olmayan uç yok**. `post` kenarı sayısı iki sette de tweet sayısına eşit (TwiBot-22 88.217.457, TwiBot-20 33.488.192); diğer tweet uçları ayrıca kontrol edilmedi.

Tweet linklerinden türetilen Co-URL ve eş zamanlı paylaşım kenarları ayrı klasörde: §4.10.

### 4.6 `twibot_ortak_hesap.parquet` — iki veri setinde bulunan hesaplar (29.806 satır)

| Sütun | Tür | Anlam |
|---|---|---|
| `id` | VARCHAR | Kullanıcı ID'si |
| `label_20`, `split_20` | VARCHAR | TwiBot-20'deki etiket ve split (`support` ise etiket NULL) |
| `label_22`, `split_22` | VARCHAR | TwiBot-22'deki etiket ve split |
| `etiket_celisik` | BOOLEAN | İki sette de etiketli ve etiketler farklı (659 hesap) |
| `twibot22_degerlendirme` | BOOLEAN | TwiBot-22'de `val` veya `test` split'inde |

Kullanım: TwiBot-20'de eğitip TwiBot-22'de test edersen `WHERE NOT twibot22_degerlendirme` ile bu hesapları eğitimden çıkar (194 etiketli hesap).

### 4.7 `tweet/` — tweet'ler (TwiBot-22 88.217.457 · TwiBot-20 33.488.192 satır)

TwiBot-22'de kaynak dosya başına bölümlü (`tweet/kaynak=tweet_N/data.parquet`, 9 bölüm); TwiBot-20 tek dosya (`tweet/data.parquet`). Çok büyük: Colab'a kopyalamadan Drive'dan **yalnız gereken sütunları** oku (Parquet sütun bazlı okur).

```python
tweet = f"read_parquet('{T}/tweet/*/*.parquet', hive_partitioning=true)"   # TwiBot-20: '{T}/tweet/data.parquet'
con.sql(f"SELECT author_id, count(*) FILTER (retweet) FROM {tweet} GROUP BY 1")
```

| Sütun | Tür | Anlam | TwiBot-20 | Not |
|---|---|---|---|---|
| `id` | VARCHAR | Tweet ID'si (`t…`) | ✓ | Anahtar; tekrar yok |
| `author_id` | VARCHAR | Yazar (`u…`) | ✓ (`post` kenarından) | Hepsi `user.parquet`'te var |
| `created_at` | TIMESTAMPTZ | Atılma zamanı (UTC) | — | 2006-03-21 → 2022-03-15; okunamayan yok |
| `text` | VARCHAR | Tweet metni | ✓ | Kişisel veri: çıktıda gösterme. Linkler t.co kısaltması |
| `lang` | VARCHAR | Dil kodu (Twitter tahmini) | — | |
| `source` | VARCHAR | Gönderen uygulama | — | |
| `possibly_sensitive` | BOOLEAN | Hassas içerik işareti | — | |
| `conversation_id` | VARCHAR | Konuşmanın ilk tweet'i (`t…`) | — | |
| `in_reply_to_user_id` | VARCHAR | Yanıt verilen hesap (`u…`), değilse NULL | — | |
| `like_count`, `retweet_count` | BIGINT | Toplama anındaki sayılar | — | Retweet satırlarında orijinal tweet'in sayıları gelebilir (API davranışı); hesap özelliği yaparken `NOT retweet` ile süz |
| `hashtags` | VARCHAR[] | Hashtag'ler (# olmadan) | — | |
| `mention_ids` | VARCHAR[] | Bahsedilen hesaplar (`u…`) | — | Kullanıcı adları alınmadı |
| `urls` | VARCHAR[] | Genişletilmiş linkler (`expanded_url`) | — | Satır satır hali `tweet_url/` |
| `retweet` | BOOLEAN | Retweet mi | — | Metin "RT @" ile başlıyor veya `retweeted` kenarının kaynağı. %34,3 |
| `kaynak` | VARCHAR | Kaynak dosya (`tweet_0`…`tweet_8`) | — | Klasör adından (hive) |

Alınmayanlar: `geo`, medya, bahsedilen hesapların kullanıcı adları (gizlilik); tweet'lerin %5–9'unda dolu olan `referenced_tweets`, `context_annotations`, `reply_settings`, `attachments`, `quote_count`, `reply_count` (retweet / yanıt / alıntı bilgisi başka sütunlardan çıkıyor — `retweet`, `in_reply_to_user_id`, `tweet_url.ic_link`).

**TwiBot-20 tweet'lerinde yalnız `id`, `author_id`, `text` var** — zaman ve link alanı yok, Co-URL ve eş zamanlılık kurulamaz.

| | bot | insan |
|---|---|---|
| Tweet'i olan hesap (TwiBot-22) | %82,4 | %95,2 |
| Hesap başına tweet | ~60 | ~99 |
| Linkli tweet | %30,4 | %30,0 |
| Retweet | %34,0 | %34,4 |
| 2022'de atılan tweet payı | %51 | %67 |

### 4.8 `tweet_url/` — tweet × link (yalnız TwiBot-22, 27.273.703 satır)

Bir tweet'teki her link bir satır. Bölümleme `tweet/` ile aynı (`kaynak=tweet_N`).

| Sütun | Tür | Anlam |
|---|---|---|
| `tweet_id`, `author_id`, `created_at`, `retweet` | | `tweet/`'ten kopya (birleştirmeye gerek kalmasın) |
| `url` | VARCHAR | Genişletilmiş link (ham) |
| `domain` | VARCHAR | Host: küçük harf, `www.` ve port atılmış |
| `url_norm` | VARCHAR | Normalize link: şema, `#parça`, `utm_*` parametreleri ve sondaki `/` atılmış; `domain` + yol + kalan sorgu. Bluesky ile aynı kural |
| `ic_link` | BOOLEAN | twitter.com / x.com linki (alıntı, profil, fotoğraf sayfası). %30,0 |
| `kisaltici` | BOOLEAN | Bilinen kısaltıcı (bit.ly, ow.ly, buff.ly…; liste `src/twibot_tweets.py` `SHORTENERS`). %15,0. Açılmadı |

- Retweet'ler orijinalin linkini taşır (%12,5 satır) — ortak paylaşım sayarken `NOT retweet`.
- `kisaltici` sütunu şu marka kısaltıcılarını kapsamıyor: `hubs.ly`, `zpr.io`, `nyti.ms`, `etsy.me`, `instagr.am`, `mailchi.mp`. 2026-11-01'de `SHORTENERS`'a eklendiler; tablo yeniden üretilmedi. Kısaltıcıları dışarıda bırakırken `kisaltici OR domain IN (…)` kullan (`src/twibot_co_url.py` böyle yapıyor).

### 4.9 Kontrol ve özet dosyaları

- `tweet_kontrol/tweet_N.json` (TwiBot-22), `tweet_kontrol.json` (TwiBot-20): dosya başına sayılar (tekrar ID, okunamayan tarih, yazarı olmayan tweet — hepsi 0).
- `tweet_ozet.json`: bot × insan tweet/link oranları, yıl dağılımı, en çok paylaşılan domain'ler, Co-URL aday sayıları (`python src/twibot_tweets.py ozet`). Yorumu tweet planının ilerleme bölümünde.

### 4.10 `edge_turetilmis/` — Co-URL ve eş zamanlı paylaşım kenarları (yalnız TwiBot-22)

Tweet linklerinden türetilmiş **yönsüz** kullanıcı–kullanıcı kenarları. Orijinal `edge/`'den ayrı klasörde: şemada `weight` var, `edge/*/*` okuyan kod etkilenmiyor. Tanım ve gerekçe: [Co-URL planı](plans/2026-10-30-co-url.md).

```python
dedge = f"read_parquet('{T}/edge_turetilmis/*/*.parquet', hive_partitioning=true)"
con.sql(f"SELECT relation, count(*), sum(weight) FROM {dedge} WHERE weight >= 2 GROUP BY 1")
```

| Sütun | Tür | Anlam |
|---|---|---|
| `source_id`, `target_id` | VARCHAR | Kullanıcı (`u…`). Yönsüz: her çift tek satır, `source_id < target_id` (metin sırası) |
| `weight` | BIGINT | `co_url`: ortak link sayısı · `es_zamanli`: ilk paylaşımları ≤ 776 sn arayla olan ortak link sayısı |
| `relation` | VARCHAR | `co_url` · `es_zamanli` (klasör adından) |

| İlişki | Anlam | Kenar |
|---|---|---|
| `co_url` | A ve B aynı linki paylaşmış | 2.516.788 |
| `es_zamanli` | A ve B aynı linki ilk kez ≤ 776 sn (12,9 dk) arayla paylaşmış; `co_url` çiftlerinin alt kümesi | 82.256 |

Nasıl kuruldu (`src/twibot_co_url.py`; sayılar `edge_turetilmis/kontrol.json`):
- **Aday satırlar:** `tweet_url`'den iç link, kısaltıcı (ek markalar dahil), retweet ve ana sayfa linkleri (`url_norm = domain`) çıkarıldı. 27,27 M satırdan 11,51 M kaldı (%42,2).
- **Link × hesap:** her hesabın her linki ilk paylaştığı zaman. 8,83 M linkin %94,7'sini tek hesap paylaşmış. Yalnız 2–100 hesabın paylaştığı linkler kullanıldı (464.790 link, 275.906 hesap); 100'den fazla hesaplı 54 link dışarıda.
- **Koordinasyon aralığı veriden** (CooRnet yaklaşımı): linkin ilk iki hesabının ilk paylaşımları arasındaki sürenin %10'luk dilimi, 776 sn. Bu sürenin çeyrekleri 1,8 saat · 16,3 saat · 6,0 gün.
- **Ağırlık eşiği uygulanmadı:** tüm çiftler saklandı, eşik modelde seçilir.

Train etiketleriyle değerlendirme (val/test'e bakılmadı):

| Kenar | `weight` ≥ | Kenar | Bot–bot / beklenen | Kapsam bot | Kapsam insan |
|---|---|---|---|---|---|
| `co_url` | 1 | 2.516.788 | 1,5× | %13,0 | %31,4 |
| `co_url` | 2 | 115.189 | 14,8× | %2,1 | %7,1 |
| `co_url` | 3 | 41.306 | 15,8× | %1,0 | %3,4 |
| `co_url` | 5 | 16.713 | 10,0× | %0,6 | %1,6 |
| `es_zamanli` | 1 | 82.256 | 3,8× | %1,8 | %7,3 |
| `es_zamanli` | 2 | 6.355 | 17,1× | %0,3 | %0,9 |
| `es_zamanli` | 3 | 3.609 | 11,7× | %0,2 | %0,5 |
| `es_zamanli` | 5 | 2.120 | 10,0× | %0,1 | %0,3 |

- **Bot–bot / beklenen:** iki ucu train olan çiftlerde bot–bot payı ÷ (bu çiftlere bağlanan train hesaplarında bot payı)².
- **Kapsam:** en az bir komşusu olan train bot / insan oranı.
- Satır satır sayılar (train çift, bot–bot çift) Co-URL planının ilerleme bölümünde.

## 5. İlişkiler

Yön (A → B = `source_id` → `target_id`) TwiBot-22 makalesi Tablo 5'ten; sayılar temiz katmandan.

### TwiBot-22 (14 tip, 170.185.937 kenar)

| İlişki | Kaynak → hedef | Anlam | Kenar |
|---|---|---|---|
| `following` | kullanıcı → kullanıcı | A, B'yi takip ediyor | 2.626.979 |
| `followers` | kullanıcı → kullanıcı | A, B tarafından takip ediliyor (**B → A takip**) | 1.116.655 |
| `post` | kullanıcı → tweet | A, B tweet'ini attı | 88.217.457 |
| `pinned` | kullanıcı → tweet | A, B'yi sabitledi | 347.131 |
| `like` | kullanıcı → tweet | A, B'yi beğendi | 595.794 |
| `mentioned` | tweet → kullanıcı | A tweet'i B'den bahsediyor | 4.759.388 |
| `retweeted` | tweet → tweet | A, B'nin retweet'i | 1.580.643 |
| `quoted` | tweet → tweet | A, B'yi yorumla alıntılıyor | 289.476 |
| `replied_to` | tweet → tweet | A, B'ye yanıt (makalede `reply_to`) | 1.114.980 |
| `discuss` | tweet → hashtag | A, B hashtag'ini kullanıyor | 66.000.633 |
| `own` | kullanıcı → liste | A, B listesinin sahibi | 21.870 |
| `membership` | liste → kullanıcı | B, A listesinin üyesi | 1.022.587 |
| `followed` | liste → kullanıcı | B, A listesini takip ediyor | 493.556 |
| `contain` | liste → tweet | A listesi B tweet'ini içeriyor | 1.998.788 |

`membership` ve `followed`: makale "user A … list B" diye yazıyor ama veride kaynak liste, hedef kullanıcı; tablo verideki yöne göre.

**Takip grafiğini kurarken (önemli):** `following` ve `followers` aynı olgunun (takip) iki kaydı, yönleri ters.
- `followers(x, y)` = y, x'i takip ediyor → `following` yönüne çevirmek için uçları değiştir.
- **31.731** takip hem `following(x,y)` hem `followers(y,x)` olarak kayıtlı (aynı bilgi iki kez). Birleştirirken `UNION` (tekrarsız) kullan → **3.711.903** tekil yönlü takip kenarı.
- **410.823** çift karşılıklı takip (`following(x,y)` ve `followers(x,y)`: x→y ve y→x).
- Not: EDA'daki derece ve homofili sayıları iki ilişkiyi ayrı saydı; çift kayıt %0,9, sonuçları değiştirmez.

```sql
-- tekil yönlü takip grafiği: takip_eden → takip_edilen
SELECT source_id AS takip_eden, target_id AS takip_edilen FROM edge WHERE relation = 'following'
UNION
SELECT target_id, source_id FROM edge WHERE relation = 'followers'
```

### TwiBot-20 (3 tip, 33.716.171 kenar)

| İlişki | Kaynak → hedef | Anlam | Kenar |
|---|---|---|---|
| `friend` | kullanıcı → kullanıcı | A, B'yi takip ediyor (Twitter'da "friend" = takip edilen) | 117.110 |
| `follow` | kullanıcı → kullanıcı | B, A'yı takip ediyor (B, A'nın takipçisi) | 110.869 |
| `post` | kullanıcı → tweet | A, B tweet'ini attı | 33.488.192 |

- `friend` ≈ TwiBot-22 `following`, `follow` ≈ `followers`. Yön TwiBot-20 kaynağından henüz doğrulanmadı; Twitter terimlerinden ve örtüşme deseninden (TwiBot-22 ile aynı: ters yönde 502 tekrar, aynı yönde 1.208 karşılıklı çift) çıkarım.
- Etiketli kenarların çoğu etiketsiz `support` hesaplara gider (takip kenarlarının yalnız %7,4'ünün iki ucu etiketli).

## 6. Kullanım uyarıları (ayrıntı: [EDA raporu](twibot-eda-raporu.md))

1. **TwiBot-22 split kayması:** bot oranı train %7,8, val/test ~%28–29; takip kenarı olmayan bot train %23,5, test %65,4. Eşiği **val**'de seç; F1'in yanında PR-AUC raporla.
2. **Seyrek takip grafiği:** medyan derece 0–1; hesapların %23–65'i takip kenarsız → GNN bu hesaplarda yalnız kendi özelliklerine dayanır.
3. **Zayıf homofili:** bot→bot takip beklenenin 1,35–1,55 katı; takip ilişkisi tek başına zayıf sinyal (projenin Co-URL ve eş zamanlı paylaşım kenarlarının gerekçesi).
4. **TwiBot-20'de derece özelliği kullanma:** toplama biçimi gereği ~21 sabit.
5. **`verified` sızıntıya yakın:** doğrulanmış bot yok; Reddit/Bluesky'da karşılığı yok → çapraz platform modelinde kullanma; TwiBot içi modelde ayrıca raporla.
6. **TwiBot-20 + TwiBot-22 birleştirilmez:** ortak ve iki sette de etiketli 2.960 hesabın 659'unda etiket çelişkili (TwiBot-20 botlarının %95'i TwiBot-22'de insan). Çapraz deneyde §4.6'daki 194 hesabı çıkar.
7. **Tweet'ler 2006'dan 2022'ye uzanıyor** (hesapların geçmiş zaman çizelgeleri; %66'sı 2022'de). Eş zamanlı paylaşımda zaman penceresi kullan; botların çizelgesi daha geriye gidiyor (2022 payı bot %51, insan %67) — tweet zamanından türetilen özellikler bu farkı öğrenebilir.
8. **Co-URL ve eş zamanlı kenarlar (§4.10):**
   - Tek ortak link zayıf sinyal: bot–bot beklenenin 1,5 katı, takip grafiğiyle aynı düzey. Kırılma `weight ≥ 2`'de (~15×), ama bu eşikte train botlarının yalnız %2,1'i bağlı.
   - Aynı linki 13 dk içinde paylaşmak tek linkte bile 3,8×.
   - Botlar insanlardan az bağlanıyor; kenarların çoğu insan–insan.
   - Yüksek eşiklerde bot–bot çift sayısı onlarla (`es_zamanli ≥ 5`: 10), oranlar gürültülü.
   - Eşiği train/val'de seç, test'e bakma. Tweet özetindeki 5,5× farklı tanımla hesaplandı, bu tabloyla karşılaştırma.

## 7. Reddit — `reddit_temiz/`

Arctic Shift'ten 8 subreddit, Nisan–Kasım 2026 (**sabit; aylık yenileme sona erdi, karar 16**; son indirme 2026-12-03, Kasım; r/ethereum ve r/defi 2026-11-15'te aynı dönemle eklendi, [plan](plans/2026-11-15-ethereum-defi-ekleme.md); toplama: `src/reddit_pilot.py`, [asıl toplama planı](plans/2026-10-24-reddit-asil-toplama.md); dönüşüm: [Reddit → Parquet planı](plans/2026-11-01-reddit-parquet.md)). **Etiket yok:** zayıf etiket yaklaşımı `docs/veri-kaynaklari.md` → "Bot etiketleri"; Reddit'te iddia "bot" değil, "şüpheli / koordineli hesap". Tablolar tek dosya ve küçük; Drive'dan doğrudan okunabilir.

```python
R = f"{processed}/reddit_temiz"
con.sql(f"SELECT subreddit, count(*) FROM '{R}/comment.parquet' GROUP BY 1")

# yanıt kenarı: yorum yazarı → yanıtlanan gönderi/yorumun yazarı
con.sql(f"""
    WITH oge AS (SELECT id, author_id FROM '{R}/post.parquet' UNION ALL SELECT id, author_id FROM '{R}/comment.parquet')
    SELECT c.author_id AS source_id, o.author_id AS target_id, count(*) AS weight
    FROM '{R}/comment.parquet' c JOIN oge o ON o.id = c.parent_id
    WHERE c.author_id IS NOT NULL AND o.author_id IS NOT NULL AND c.author_id <> o.author_id
    GROUP BY 1, 2""")
```

| Subreddit | Gönderi | Yorum |
|---|---|---|
| Bitcoin | 21.594 | 431.770 |
| CryptoCurrency | 31.215 | 245.511 |
| CryptoMarkets | 9.321 | 58.052 |
| CryptoMoonShots | 2.818 | 7.000 |
| defi | 3.898 | 30.477 |
| ethereum | 1.499 | 30.125 |
| pennystocks | 6.782 | 108.982 |
| stocks | 19.256 | 511.276 |
| **Toplam** | **96.383** | **1.423.193** |

### 7.1 `post.parquet` — gönderiler (96.383 satır)

| Sütun | Tür | Anlam | Not |
|---|---|---|---|
| `id` | VARCHAR | Gönderi (`t3_…`) | Yorumların `link_id` / `parent_id` biçimiyle aynı; tekrar yok |
| `author_id` | VARCHAR | Yazar (`r_…`, takma kimlik) | Silinmiş yazar NULL: 2.041 (%2,1) |
| `created_at` | TIMESTAMPTZ | Paylaşım zamanı (UTC) | 2026-04-01 → 2026-11-30 |
| `subreddit` | VARCHAR | Subreddit | |
| `title` | VARCHAR | Başlık | Bahisler maskeli |
| `selftext` | VARCHAR | Metin | Yalnız `metin_durumu = 'dolu'` ise dolu; bahisler maskeli |
| `url` | VARCHAR | Gönderinin linki | Metin gönderisinde kendi Reddit adresi; yoksa NULL |
| `score`, `num_comments` | BIGINT | Puan, yorum sayısı | Toplama anındaki değer |
| `flair` | VARCHAR | Gönderi etiketi (`link_flair_text`) | Subreddit'e özgü; ~%33 boş |
| `metin_durumu` | VARCHAR | `dolu` 33.873 · `bos` 16.079 (link gönderisi) · `kaldirildi` 46.225 · `silindi` 206 | ⚠️ Gönderilerin **%48,0'ı** moderasyonla kaldırılmış |
| `mention_ids` | VARCHAR[] | Başlık, metin ve linkte bahsedilen hesaplar (`r_…`) | 453 gönderide |

### 7.2 `comment.parquet` — yorumlar (1.423.193 satır)

| Sütun | Tür | Anlam | Not |
|---|---|---|---|
| `id` | VARCHAR | Yorum (`t1_…`) | Tekrar yok |
| `author_id` | VARCHAR | Yazar (`r_…`) | Silinmiş yazar NULL: 115.233 (%8,1) |
| `created_at` | TIMESTAMPTZ | Paylaşım zamanı (UTC) | |
| `subreddit` | VARCHAR | Subreddit | |
| `link_id` | VARCHAR | Yorumun gönderisi (`t3_…`) | %98,7'si `post.parquet`'te var |
| `parent_id` | VARCHAR | Yanıtlanan öğe: gönderi (`t3_…`) veya yorum (`t1_…`) | %98,9'u veride var (gerisi dönem öncesi / başka yerde) |
| `body` | VARCHAR | Metin | Yalnız `metin_durumu = 'dolu'` ise dolu; bahisler maskeli |
| `score` | BIGINT | Puan | Toplama anındaki değer |
| `moderator` | BOOLEAN | Moderatör olarak işaretli yorum | 25.617 |
| `metin_durumu` | VARCHAR | `dolu` 1.308.031 · `kaldirildi` 110.716 (%7,8) · `silindi` 4.446 | |
| `mention_ids` | VARCHAR[] | Bahsedilen hesaplar (`r_…`) | 2.710 yorumda |

### 7.3 `author.parquet` — yazarlar (229.622 satır)

| Sütun | Tür | Anlam |
|---|---|---|
| `author_id` | VARCHAR | Yazar (`r_…`) |
| `gonderi`, `yorum`, `moderator_yorum` | BIGINT | Sayılar (veri dönemi içinde) |
| `ilk`, `son` | TIMESTAMPTZ | Veride ilk ve son görülme (hesap yaşı değil) |
| `subreddit_sayisi` | BIGINT | Paylaştığı farklı subreddit |
| `ad_bot_kalibi` | BOOLEAN | AutoModerator veya adı "bot" ile biten hesap (156). Veri kaynaklarındaki "kendini bot tanıtan" kontrol grubu |

- İki tabloda da görünen yazar: 16.301. Kasım'da ilk kez görünen: 24.572.
- ⚠️ `ad_bot_kalibi` bir etiket sinyali: **modele özellik olarak verme** (döngüsellik kuralı).

### 7.4 `url.parquet` — içerik × link (196.889 satır)

| Sütun | Tür | Anlam |
|---|---|---|
| `kaynak_id` | VARCHAR | Gönderi (`t3_…`) veya yorum (`t1_…`) |
| `author_id`, `created_at`, `subreddit` | | Kaynaktan kopya |
| `kaynak` | VARCHAR | `gonderi_linki` 94.345 · `gonderi_metni` 17.518 · `yorum` 85.039 |
| `url` | VARCHAR | Link (markdown `\` ve `&amp;` temizlenmiş, profil linkleri maskeli) |
| `domain`, `url_norm` | VARCHAR | TwiBot `tweet_url` (§4.8) ve Bluesky ile **aynı normalizasyon** (`twibot_tweets.url_sql`) |
| `reddit_ici` | BOOLEAN | reddit.com / redd.it / redditmedia.com bağlantısı (131.374; metin gönderilerinin kendi adresi dahil) |
| `kisaltici` | BOOLEAN | Kısaltıcı (373; `SHORTENERS` listesinin tamamı, ek markalar dahil) |

- İçerik başına tekil: aynı yorumdaki aynı link bir kez sayılır.
- Dış link (`NOT reddit_ici`): 35.378 tekil `url_norm`, 7.930 domain, 15.065 yazar. Kasım'da 5.783 dış link satırı, 1.716 yazar.

### 7.5 Gizlilik, kontrol ve yeniden üretim

- **Takma kimlik:** `author_id = 'r_' + sha256(tuz + küçük harf ad)` ifadesinin ilk 12 karakteri. Tuz ekipte paylaşılmaz (Faruk'un Colab gizli anahtarı); Bluesky'deki takma kimliklerle aynı tuz. Çakışma 0. `author_fullname` alınmadı.
- **Bahisler:** `u/ad` ve `reddit.com/u|user/ad` → `[kullanici]` (maskelemeden sonra kalan 0); bahsedilen hesaplar `mention_ids`'te. Metinde başka biçimde geçen adlar olabilir → metin kişisel veri, çıktıda gösterme. ⚠️ Profil subreddit'i `r/u_ad` maskelenmiyor (2026-11-20; altın set kartlarında `gold_set.py` maskeliyor); Kasım verisiyle kaynakta düzeltilecek ([plan](plans/2026-11-20-kart-maske-duzeltme.md)).
- **Kontrol (`kontrol.json`):** 128 ham dosyanın hepsi `MANIFEST.csv` özetiyle eşleşti; tekrar ID yok. r/SatoshiStreetBets (yalnız pilot ayı) dışarıda.
- **Yeniden üretim:** `notebooks/06_reddit_parquet.ipynb` (Colab; `PSEUDONYM_SALT` gizli anahtarı gerekir). Aylık yenileme: yeni ayı indir (`src/reddit_pilot.py`) → `python src/manifest.py update` → push → ham dosyaları Drive'a yükle → 06'yı çalıştır. ⚠️ 06 `reddit_temiz/` klasörünü baştan yazar: içindeki `edge_turetilmis/` (09) ve `zayif_etiket.parquet` (11) silinir → ardından 09 ve 11 de çalıştırılmalı.

### 7.6 `edge_turetilmis/` — Reddit kenarları

TwiBot-22 §4.10 ile **aynı şema ve aynı Co-URL kuralları**; Erol'un grafik kodu iki veri setinde değişmeden çalışır. Üretim: `notebooks/09_reddit_kenar.ipynb` (aylık yenilemeden sonra yeniden çalıştır), [plan](plans/2026-11-06-reddit-kenar.md). Sayılar 2026-12-03 (Nisan–Kasım, 8 subreddit; Bluesky 29 Eki–30 Kas) Colab çalıştırmasından, yerel denemeyle bire bir aynı; güncelleri `edge_turetilmis/kontrol.json`.

```python
redge = f"read_parquet('{R}/edge_turetilmis/*/*.parquet', hive_partitioning=true)"
con.sql(f"SELECT relation, count(*), sum(weight) FROM {redge} GROUP BY 1")
```

| İlişki | Yön | Anlam | Kenar | Kapsadığı yazar |
|---|---|---|---:|---:|
| `yanit` | yönlü | `source_id` yorum yazdı → yanıtlanan gönderi/yorum `target_id`'nin; `weight` = yanıt sayısı | 1.030.651 | 203.981 (%89) |
| `bahis` | yönlü | `source_id` metninde `target_id`'den bahsetti (`mention_ids`) | 1.845 | 2.137 |
| `co_url` | yönsüz, `source_id < target_id` | aynı linki paylaştılar; `weight` = ortak link | 4.445 (≥ 2: 148) | 2.090 (%0,9) |
| `es_zamanli` | yönsüz | ilk paylaşımları ≤ 449 sn arayla; `co_url` alt kümesi | 120 | 173 |
| `reddit_bluesky` | `r_…` → `b_…` | aynı linki iki platformda ≤ 24 saat arayla paylaştılar | 4.653 (≥ 2: 60) | 347 Reddit yazarı |

- **Co-URL adayları:** Reddit içi link, ana sayfa (`url_norm` = domain) ve açılmamış kısa link dışarıda; açılan kısa linkler hedef `url_norm` ile (§10). Yalnız 2–100 hesabın paylaştığı linkler (`reddit_bluesky`'de iki platformun toplamı). Koordinasyon aralığı veriden (ilk iki hesabın ilk paylaşımı arasındaki sürenin %10'luk dilimi): Reddit'te 449 sn (TwiBot'ta 776; Ekim'e kadar 442, 6 subreddit'le 335 sn'ydi, aralık veriden hesaplandığı için yeni veriyle değişir).
- **Ağırlık eşiği uygulanmadı:** tüm çiftler var; eşiği modelde seç. Reddit'te etiket olmadığı için eşik TwiBot-22 val'de seçilir veya altın setle doğrulanır. `kontrol.json` → `kenar`: eşik (1, 2, 3, 5) başına kenar ve kapsanan Reddit yazarı.
- ⚠️ `co_url` Reddit'te seyrek: dış linklerin %96'sını tek yazar paylaşmış. Ana yapı `yanit`.
- `reddit_bluesky` **son hâlinde** (karar 13): ortak dönem 2026-10-29 15:20 – 2026-11-30 (~33 gün); 425 link 24 saat içinde iki platformda. Bluesky toplaması bittiği için bundan sonraki aylık yenilemelerde değişmez (yeni Reddit ayının Bluesky karşılığı yok). Kenar "aynı linki paylaştılar" demek, "aynı kişi" değil. Kasım'da ilk kez görünen Reddit yazarları 653 kenarda. ⛔ **Modele / grafa verilmez** (karar 15): yazarların %0,15'i, bu 347 yazarda şüpheli 3.
- ⚠️ Kasım `co_url` / `es_zamanli`'yi az büyüttü: ağırlık ≥ 2 olan 148 `co_url` kenarının yalnız 2'si Kasım'ın yeni yazarlarına değiyor.
- Düğümler: `r_…` → `reddit_temiz/author.parquet`; `b_…` → `bluesky/url_*.parquet` (`author_id`).

### 7.7 `reddit_hesap_yasi.parquet` — hesap yaşı vekili (`İŞLENMİŞ/` kökünde)

Reddit genelinde (subreddit filtresi yok) yazarın ilk yorum ve ilk gönderi zamanı (Arctic Shift). Faruk'un bilgisayarında sürekli sorgulanıyor; dosya 2 saatte bir Drive'da yenilenir. Sıra: ≥2 içerikli yazarlar (çoktan aza), sonra tek içerikliler. 2026-11-06'da başladı; 2026-11-15'te r/ethereum ve r/defi ile yazar sayısı 205 bine çıktı, yeni yazarlar aynı sıraya girdi. Nisan–Ekim yazarları 2026-11-17'de bitti (205.134 tamam, 4 bulunamadı); Kasım'ın 24.508 yeni yazarı 2026-12-03'te sıraya girdi (~1.000 yazar/sa; bitene kadar dosyada eksik). [Plan](plans/2026-11-06-reddit-hesap-yasi-tum.md), `src/reddit_author_age.py`.

| Sütun | Tür | Anlam |
|---|---|---|
| `author_id` | VARCHAR | Yazar (`r_…`; `author.parquet` ile aynı) |
| `ilk_yorum`, `ilk_gonderi` | TIMESTAMPTZ | Reddit genelindeki ilk yorum / gönderi |
| `ilk_etkinlik` | TIMESTAMPTZ | İkisinin küçüğü: **hesap yaşı vekili** |
| `durum` | VARCHAR | `tamam` · `bulunamadi` (Arctic Shift'te kayıt yok) · `hata` (yeniden denenecek) |
| `sorgu_zamani` | TIMESTAMPTZ | Sorgulandığı an |

- ⚠️ Açılış tarihi değil: hesap açılıp uzun süre kullanılmamış olabilir (vekil, gerçek yaştan genç görünür).
- Tablo büyürken eksik yazar = henüz sorgulanmadı (`durum` yok); `LEFT JOIN` kullan.
- Zayıf etiket sinyali ("genç hesap + yüksek hız") olarak kullanılırsa modele özellik olarak verilmez (döngüsellik kuralı).

### 7.8 `zayif_etiket.parquet` — zayıf etiket skoru (`reddit_temiz/` içinde, 205.114 satır)

Yazar başına dört bağımsız sinyal ve skor; **skor ≥ 2 = şüpheli** (karar 4, 7; [veri kaynakları → Bot etiketleri](veri-kaynaklari.md)). Reddit'te bu bir "bot" etiketi değil, **"şüpheli / koordineli hesap"** işaretidir. Üretim: `src/reddit_weak_labels.py`, `notebooks/11_zayif_etiket.ipynb` ([plan](plans/2026-11-19-zayif-etiket.md)); aylık yenilemeden sonra yeniden çalıştır.

> ⛔ **Döngüsellik:** bu tablonun hiçbir sütunu modele özellik olarak verilmez. Sinyali üreten bilgi de verilmez: skorla etiketlenmiş bir değerlendirmede model link alan adlarını (MetaMask), Reddit genelindeki hesap yaşını (§7.7), kopya metin eşleşmesini ve `co_url` / `es_zamanli` kenarlarını görmemeli — ya da görüyorsa sonuç "sinyali yeniden üretti" diye ayrı raporlanır.

| Sütun | Tür | Tanım |
|---|---|---|
| `author_id` | VARCHAR | Yazar (`r_…`; `author.parquet` ile aynı) |
| `s_zararli_link` | BOOLEAN | MetaMask `eth-phishing-detect` kara listesindeki bir alan adına (veya üst alan adına; beyaz liste hariç) link vermiş **ya da** OSINT arşivinde birebir eşleşen URL. Kısa linkler açılmış hedefle (§10) |
| `s_genc_hizli` | BOOLEAN | Veride ilk görüldüğünde hesap yaşı (§7.7) ≤ 30 gün **ve** veride ilk–son arası günlük ≥ 5 içerik **ve** ≥ 5 içerik |
| `s_kopya_metin` | BOOLEAN | Normalize (küçük harf, harf/rakam dışı → boşluk) ≥ 80 karakterlik bir metni ≥ 3 farklı yazarla paylaşıyor; moderatör yorumları ve bot adlı hesaplar sayılmaz |
| `s_koordinasyon` | BOOLEAN | `es_zamanli` kenarı **veya** ağırlığı ≥ 2 `co_url` kenarı (§7.6) |
| `skor`, `supheli` | INTEGER, BOOLEAN | Dört sinyalin toplamı (0–4); `skor >= 2` |
| `icerik`, `yas_gun_ilkte`, `gunluk_icerik` | | Gönderi + yorum; veride ilk görüldüğünde hesap yaşı (gün; 5 yazarda NULL); günlük içerik |
| `metamask_alan_adi`, `osint_url` | BIGINT | Eşleşen farklı alan adı / URL sayısı |
| `kopya_max_yazar` | BIGINT | Yazarın kopya metinlerinden en çok yazarla paylaşılanın yazar sayısı (≥ 2 ise dolu, eşik 3) |
| `es_zamanli_kenar`, `co_url_kenar`, `co_url_max_agirlik` | BIGINT | Koordinasyon kenarları |
| `bot_adi` | BOOLEAN | `ad_bot_kalibi` (§7.3): skora **girmez**; altın setteki `otomatik_zararsiz` kontrol grubu |
| `kaldirilma_orani` | DOUBLE | İçeriğin moderasyonla kaldırılan payı: skora **girmez**, yalnız doğrulama (AutoMod'un hesap yaşı kuralları nedeniyle `s_genc_hizli`'den bağımsız değil) |

**Nisan–Ekim sayıları (2026-11-19):**

| | Yazar | Kaldırılma oranı / taban (≥ 5 içerik) |
|---|---:|---:|
| `s_zararli_link` | 186 (MetaMask 186, OSINT 0; 29 alan adı) | 1,98× |
| `s_genc_hizli` | 453 | 5,35× |
| `s_kopya_metin` | 323 | 1,79× |
| `s_koordinasyon` | 252 (`es_zamanli` 159, `co_url` ≥ 2: 131) | 1,21× |
| **şüpheli (skor ≥ 2)** | **91** (skor 1: 1.032) | 1,94× |
| `bot_adi` | 140 (1'inde sinyal var) | 0,65× |

- **Örtüşme az ve tek yönlü:** 91 şüphelinin 79'u `s_zararli_link` + `s_kopya_metin`. Kara listedeki linklerin çoğu üç alan adı ailesinde (`switcher.finance`/`.fi` 87 yazar, `flips.fi` 63, `covert.exchange` 15), büyük kısmı r/defi yorumlarında, Haziran–Temmuz'da yoğun → büyük olasılıkla tek kampanya: aynı şablon metin + kara listedeki link (metinden linkler silinince de örtüşme sürüyor; iki ayrı davranış). Şüpheli kümesi bu kampanyaya baskın; altın sette alan adı ailesi başına üst sınır konur.
- **Doğrulama:** kaldırılma oranı her sinyalde tabanın üstünde (en çok `s_genc_hizli`; ama orada AutoMod'un yaş kuralları da etkili). Kampanya hesapları moderasyonla kaldırılmamış (%2,4 ≈ taban) → kaldırılma tek başına zayıf bir doğrulama.
- **Eşik duyarlılığı** (`zayif_etiket_kontrol.json` → `esik_duyarlilik`): yaş ≤ 90 gün → 589; günlük ≥ 10 → 111; kopya ≥ 5 yazar → 172; `co_url` ≥ 1 → 1.850, ≥ 3 → 189.
- ⚠️ **2026-12-03'ten beri Drive'da yok:** 06'nın Kasım çalıştırması `reddit_temiz/`'i baştan yazdı; 11, Kasım yazarlarının hesap yaşı bitince yeni MetaMask commit'iyle (`6284ea8`) yeniden çalışır. Beklenen değişim: `s_zararli_link` 186 → 180 yazar (listeden 3 alan adı çıktı, 3 yeni eşleşti; §11). Yukarıdaki sayılar ve altın set sonuçları (§7.9) 19 Kasım sürümünden. OSINT arşivi Kasım'ı tam kapsar ama beklenen eşleşme yine ~0 ([veri kaynakları §5](veri-kaynaklari.md)).

### 7.9 `altin_set/` — elle etiketlenmiş Reddit hesapları (`İŞLENMİŞ/` kökünde)

Bağımsız etiketçilerin (2026-11-29'dan beri ana turda dört LLM) etiketlediği ~300 hesap: zayıf etiketin ve modelin Reddit'teki **ölçümü** için; eğitim etiketi değil. Üretim: `src/gold_set.py`, `notebooks/12_altin_set.ipynb` ([plan](plans/2026-11-19-altin-set-defteri.md), [kılavuz](etiketleme-kilavuzu.md)). Nisan–Ekim verisiyle sabit (aylık yenileme seti değiştirmez).

| Dosya | Ne zaman | İçerik |
|---|---|---|
| `kontrol.json`, `kart_listesi.json` | örneklemde | katman büyüklükleri (Y 53 · S 4 × 35 · R 100 = 293), tohum, maskeleme sayıları, `kartlar_yeniden` (kartlar yeniden üretildiyse tarih, neden, sayılar); kart numaraları (ana / deneme) |
| `eslesme.parquet` | örneklemde | `kart_no`, `author_id`, `katman`, `alt_katman`, `agirlik`, `deneme`. ⛔ **Uzlaşma bitene kadar açma** (kör etiketleme) |
| `sayfalar.json` | örneklemde | kayıt sayfalarının Google Sheets kimlikleri |
| `llm_<model>_deneme.csv`, `llm_<model>_ana.csv` | LLM etiketçilerden sonra | model başına etiketler (`kart_no`, `etiket`, `guven`, `not`, `model`); `<model>` = `claude`, `gemini`, `glm`, `qwen`. Eski `llm_deneme.csv` = Gemini denemesi (2026-11-20) |
| `uyum_deneme_llm.json` | deneme | model başına Faruk ve insan 2 ile Cohen's kappa; Faruk–insan 2. Ana tura giriş: Faruk–model ikili kappa ≥ 0,6 |
| `llm_ana_oylar.csv`, `uyum_ana_llm.json` | ana tur | kart başına model etiketleri, `oy` (en çok oy alan etiketin oy sayısı), `cogunluk` (yarıdan fazla oy; yoksa boş); Fleiss kappa (5 sınıf, ikili), çift kappa, çoğunluksuz kartlar |
| `uyum_deneme.json` | deneme | insan etiketçiler (Faruk–insan 2): Cohen's kappa (5 sınıf, ikili), karışıklık, anlaşmazlıklar |
| `etiket.parquet` | uzlaşmadan sonra | `kart_no`, `author_id`, `etiket_<model>`, `guven_<model>`, `oy`, `cogunluk`, `son_etiket` (çoğunluk; yoksa Faruk'un uzlaşma kararı), `katman`, `alt_katman`, `agirlik`, `kilavuz_surumu` |
| `sonuc.json` | uzlaşmadan sonra | ağırlıklı precision (sinyal başına, şüpheli kuralı; `karar_yok` hariç), `tam_uyum` (bütün modellerin aynı etiketi verdiği kartlar), R'de şüpheli prevalansı (Wilson) |

- **Katmanlar:** Y = skor ≥ 2 (site ailesi başına ≤ 20; kampanya baskın olmasın), S = skor 1 (sinyal başına 35), R = ≥ 5 içerik, skor 0, bot adı değil. `agirlik` = katman büyüklüğü / seçilen: oran tahminlerinde kullan, ham oranı tek başına raporlama.
- **Etiketler:** `dolandirici`, `koordineli`, `otomatik_zararsiz`, `normal`, `karar_yok`; "şüpheli" = `dolandirici` ∪ `koordineli`.
- **Sonuç (2026-11-29, `sonuc.json`):** son etiket normal 181 · koordineli 97 · dolandirici 9 · karar_yok 5 · otomatik_zararsiz 1. Şüpheli kuralı (`supheli`, skor ≥ 2) precision **0,906** (53 kart; Wilson 0,797–0,959). Sinyal başına ağırlıklı precision: `s_kopya_metin` 0,855 · `s_zararli_link` 0,712 · `s_koordinasyon` 0,248 · `s_genc_hizli` 0,153 → son ikisi tek başına zayıf. Rastgele katman: 0 / 99 şüpheli (üst sınır %3,7) → skor 0 olanlarda kaçan şüpheli az. Üç LLM'in aynı etiketi verdiği 250 kartta şüpheli kuralı 0,917.
- ⚠️ Kartta aynı metni / linki paylaşan hesaplardan örnek gösterildi → `s_kopya_metin` ve `s_koordinasyon` precision'ı iyimser olabilir. Örneklemi etiketçilerden biri çekti; eşleme dosyası uzlaşmaya kadar açılmadı.
- Kartlar: `06_Etiketleme/kartlar/` (`02_Veri` dışında, yalnız etiketçilerle paylaşılır); kişisel veri içerir, rapora ve sunuma girmez. LLM paketleri `06_Etiketleme/llm/` (düz metin, aynı içerik), cevaplar `llm/cevap/<model>/<paket>.csv` (+ `kayit.jsonl`: model, tarih, token).
- **Etiketçiler (2026-11-29):** ana turda Claude, Gemini, GLM, Qwen; insan etiketçi yok ([plan](plans/2026-11-29-llm-dort-etiketci.md); önceki: [Faruk + Gemini](plans/2026-11-20-llm-etiketci.md)). İnsanla ölçülen tek uyum 30 deneme kartı (Faruk + insan 2). Son etiket çoğunluk; çoğunluksuz kartlara Faruk karar verir → sonuçlar tüm set ve tam uyum kartları için ayrı. ⚠️ Raporda yöntem sınırı olarak yaz.

## 8. Cresci-2017 — `cresci17/`

Cresci ve ark. 2017 ("The paradigm-shift of social spambots", doi 10.1145/3041021.3055135): 9 grup, 14.368 Twitter hesabı, 12,2 M tweet. Yazarın paylaştığı **tam sürüm** (Botometer kopyasında genuine tweet'leri kesikti; [tam veri planı](plans/2026-11-02-cresci-tam-veri.md)). Dönüşüm: `src/cresci_to_parquet.py`, [Cresci planı](plans/2026-11-02-cresci-17.md). Bulgular ve gerekçeler: [Cresci EDA raporu](cresci-eda-raporu.md).

> **Kullanım şartı:** makaleye atıf; ham veri **yeniden dağıtılamaz** → ham zip yalnız Faruk'ta, ekipte yalnız bu Parquet. Ham satır (kullanıcı adı, açıklama, tweet) çıktıya, rapora, sunuma girmez.

> **Rol (karar 10, `kararlar.md`, 2026-11-04):** **dış test seti + literatür karşılaştırması.** Model Cresci'de eğitilmez: TwiBot-22'de eğitilen model burada yeniden eğitilmeden, yalnız bütün gruplarda dolu profil özellikleriyle test edilir; TwiBot-20/22 ile ortak hesaplar test kümesinden çıkarılır. Etiket toplama izlerinden okunabiliyor (§8.5) — Cresci skorunu raporlamadan önce o bölümü oku.

```python
shutil.copytree(processed / "cresci17", "/content/cresci17", dirs_exist_ok=True)   # tweet.parquet 0,95 GB; diğerleri < 3 MB
C = "/content/cresci17"
con.execute(f"CREATE VIEW c_user AS SELECT * FROM '{C}/user.parquet' JOIN '{C}/label.parquet' USING (id)")
con.sql("SELECT grup, label, count(*) FROM c_user GROUP BY ALL ORDER BY 1")
```

| Grup | Etiket | Hesap | Tweet | Tweet tarihleri | Toplama (`crawled_at`) | `test_set_1` / `_2` |
|---|---|---|---|---|---|---|
| genuine_accounts | human | 3.474 | 8.377.522 | 2007-03 → 2015-05 | 2015-05 | 1.000 / 490 |
| social_spambots_1 | bot | 991 | 1.610.034 | 2009-03 → 2014-11 | 2014-04 → 06 | 991 / — |
| social_spambots_2 | bot | 3.457 | 428.542 | 2012-06 → 2014-11 | 2014-05 | — |
| social_spambots_3 | bot | 464 | 1.418.557 | 2009-03 → 2014-11 | 2014-05 | — / 464 |
| traditional_spambots_1 | bot | 1.000 | 145.094 | 2007-07 → 2010-11 | 2010-11 | — |
| traditional_spambots_2 | bot | 100 | — | — | 2014-05 | — |
| traditional_spambots_3 | bot | 403 | — | — | 2016-03 | — |
| traditional_spambots_4 | bot | 1.128 | — | — | 2016-03 | — |
| fake_followers | bot | 3.351 | 196.027 | 2007-12 → 2013-05 | **yok** | — |
| **Toplam** | %75,8 bot | **14.368** | **12.175.776** | | | |

- Hesapların tweet'li oranı: genuine %97,7, fake followers %95,6, diğer tweet'li gruplar %100. traditional #2–#4'te tweet dosyası yok.
- **Yayımlanan tabloyla farklar (MIB veri seti sayfası, 2026-11-05):** sayfa traditional #2–#4 için tweet sayısı veriyor (74.957 / 5.794.931 / 133.311), ama paylaşılan zip'te bu üç grubun yalnız `users.csv`'si var. traditional #3 sayfada 433 hesap, zip'te 403. Tweet sayısı social #1'de 1.610.176 → 1.610.034 (−142), social #3'te 1.418.626 → 1.418.557 (−69); genuine, social #2, traditional #1 ve fake followers bire bir aynı. Dış test profil özellikleriyle yapıldığı için etkisi düşük; traditional #2–#4 tweet'li bir deneyde kullanılamaz.
- `test_set_1` (1.000 genuine + 991 social #1) ve `test_set_2` (490 genuine + 464 social #3) makalenin resmî test kümeleri; `test_set_2`'deki 490 genuine'ın hepsi `test_set_1`'de de var.
- **ID'ler TwiBot'la aynı biçimde** (`u` + Twitter kullanıcı numarası, `t` + tweet numarası): aynı ID = aynı hesap. TwiBot-22 ile 124, TwiBot-20 ile 18 ortak hesap (§8.5).

### 8.1 `user.parquet` — hesap bilgileri (14.368 satır)

TwiBot `user.parquet`'teki karşılığı olan alanlar aynı adla (`username`, `following_count`, `tweet_count`…). Sayılar toplama anındaki değer. Boş oranı tümü için; grup başına desen çok farklı (§8.5).

| Sütun | Tür | Anlam | Not |
|---|---|---|---|
| `id` | VARCHAR | Hesap (`u…`) | Tekrar yok |
| `created_at` | TIMESTAMPTZ | Hesap açılışı | traditional #1'de ham değer Java milisaniyesi (`…000L`), doğru çevrildi; okunamayan 0 |
| `username`, `name` | VARCHAR | Kullanıcı adı, görünen ad | Kişisel veri, çıktıda gösterme |
| `description`, `location`, `url` | VARCHAR | Profil metni, konum, link | Boş %40 / %47 / %75; social #2'de ~%100 boş |
| `profile_image_url`, `profile_background_image_url` | VARCHAR | Görsel adresleri | |
| `profile_banner_url` | VARCHAR | Banner | Boş %66 (genuine %9, social #1/#3 ve fake followers %91–98) |
| `verified` | BOOLEAN | Twitter onayı | Yalnız 11 genuine hesap. Makaledeki "verified genuine" bu değil |
| `protected`, `geo_enabled` | BOOLEAN | Gizli hesap, konum açık | |
| `followers_count`, `following_count`, `tweet_count`, `listed_count`, `favourites_count` | BIGINT | Sayaçlar | ⚠️ `favourites_count` tek başına AUC 0,99 (§8.5) |
| `lang`, `default_profile`, `default_profile_image`, `is_translator`, `profile_use_background_image`, `profile_background_tile`, `profile_*_color` (5 renk) | | Profil ayarları | **traditional #1'de %100 boş** (%7,0'lık boş oranın tamamı bu grup) |
| `time_zone`, `utc_offset` | VARCHAR, BIGINT | Saat dilimi | Boş %63 |
| `crawled_at`, `updated` | TIMESTAMP | Toplama ve güncelleme anı (yerel saat) | ⛔ Modelde kullanma (§8.5). `crawled_at` fake followers'ta tamamen boş |

### 8.2 `label.parquet` — etiket (14.368 satır)

| Sütun | Tür | Anlam |
|---|---|---|
| `id` | VARCHAR | Hesap (`u…`) |
| `label` | VARCHAR | `human` (genuine) · `bot` (diğer 8 grup; fake followers dahil, literatürdeki yaygın kullanım) |
| `grup` | VARCHAR | Kaynak grup (yukarıdaki tablo). Grup bazında analiz ve leave-one-group-out için |
| `test_set_1`, `test_set_2` | BOOLEAN | Makalenin test kümeleri |

TwiBot'taki gibi `split` yok; bölme deneye göre yapılır.

### 8.3 `tweet.parquet` — tweet'ler (12.175.776 satır, 0,95 GB)

| Sütun | Tür | Anlam | Not |
|---|---|---|---|
| `id`, `author_id` | VARCHAR | Tweet (`t…`), yazar (`u…`) | Yazarı `user.parquet`'te olmayan 0 |
| `created_at` | TIMESTAMPTZ | Paylaşım zamanı | 2007-03 → 2015-05 (LLM öncesi) |
| `text` | VARCHAR | Metin | Boş %0,4. Satır sonları silinmiş (eski dökümlerde de yoktu; kalsa genuine'ı ele verirdi) |
| `source` | VARCHAR | Paylaşım uygulaması (HTML `<a>` etiketiyle) | Güçlü ama veri setine özgü (social #3'te %92 TweetAdder) |
| `in_reply_to_status_id`, `in_reply_to_user_id` | VARCHAR | Yanıtlanan tweet / hesap | Hedef çoğunlukla veri dışında |
| `retweeted_status_id` | VARCHAR | Retweet edilen tweet | fake followers ve traditional #1'de yok |
| `retweet` | BOOLEAN | Retweet mi | `retweeted_status_id` dolu **veya** metin `RT @` ile başlıyor; ID'si olmayan gruplarda tek yol |
| `retweet_count`, `favorite_count`, `reply_count` | BIGINT | Etkileşim sayaçları | ⛔ Grup başına farklı doldurulmuş: `reply_count` yalnız fake followers'ta sıfır dışı, traditional #1'de retweet/favori fiilen hep 0 |
| `num_hashtags`, `num_urls`, `num_mentions` | BIGINT | Sayılar | Açık link alanı yok → Co-URL çıkarılamaz |
| `possibly_sensitive` | BOOLEAN | Hassas içerik | Boş %75 (grup başına %54–100) |
| `truncated` | BOOLEAN | Kesik tweet | Yalnız traditional #1'de (%0,5) |
| `konumlu` | BOOLEAN | `geo` veya `place` dolu | Ham konum değeri alınmadı |
| `grup` | VARCHAR | Yazarın grubu | `label.parquet`'le birleştirmeden süzmek için |

- **Bozuk bayt:** tweet dosyalarındaki geçersiz UTF-8 baytları `U+FFFD` (�) oldu; kurtarılamaz. U+FFFD'li tweet: social #2'de 7.470 (%1,7), social #3'te 1.881, genuine'da 161. ⛔ Özellik yapma.
- **Retweet hedefi:** fake followers / traditional #1'de retweet edilen hesap yalnız metindeki `RT @kullanıcı`'dan bulunur → `user.parquet.username` ile (küçük harf) eşleştir.

### 8.4 `crowdflower.parquet`, `crowdflower_cevap.parquet` — insan etiketleyiciler

Makalenin kitle kaynaklı deneyi: 4.428 hesap (genuine 1.500, social #1/#2/#3: 500/500/397, traditional #3: 403, traditional #4: 1.128), hesap başına 3 cevap (13.284). Etiketleyici kimliği, IP, şehir, serbest yorum **alınmadı**.

| Sütun | Tür | Anlam |
|---|---|---|
| `crowdflower_id` | VARCHAR | Görev kimliği |
| `id` | VARCHAR | Hesap (`u…`); 3 hesap `user.parquet`'te yok |
| `class` | VARCHAR | Etiketleyici kararı (toplu tabloda çoğunluk): `genuine` · `spambot` · `unable` |
| `class_confidence` / `trust` | DOUBLE | Toplu güven (0,33–1) / cevabın güven puanı |
| `ground_truth_class` | VARCHAR | Gerçek sınıf: `genuine` · `spambot` |
| `account_type`, `dataset` | VARCHAR | Grup (`social spambots #1`…) |
| `trusted_answers` | BIGINT | Güvenilir cevap sayısı (hep 3; yalnız toplu tabloda) |

Doğru tanınma: genuine %84,5, social #1 %7,8, #2 %17,2, #3 %51,1, traditional #3 %93,8, #4 %89,3 — "insanlar sosyal spambot'ları ayıramıyor" bulgusunun karşılaştırma tabanı.

### 8.5 Kullanım uyarıları (ayrıntı: [Cresci EDA raporu](cresci-eda-raporu.md))

1. **Etiket toplama izlerinden okunuyor (kısayol; Hays ve ark. 2023, arXiv 2301.07015).** Her grup ayrı dönemde, ayrı yöntemle toplanmış. Derinlik 3 karar ağacı, dengeli doğruluk, tüm botlar × genuine: toplama tarihi **1,00** · yalnız NULL göstergeleri **0,88** · profil sayaçları **0,98** · `favourites_count` hariç **0,94**. Cresci içi skorlar **üst sınır**; bu tabloyla birlikte raporla.
2. **Kullanma:** `crawled_at`, `updated` ve bunlardan türeyenler (toplama anına göre hesap yaşı dahil); NULL göstergeleri ("alan boş mu"); tweet etkileşim sayaçları (`retweet_count`, `favorite_count`, `reply_count`); U+FFFD sayısı; `verified`.
3. **Yalnız bütün gruplarda dolu alanlar:** traditional #1'de 13 profil sütunu, social #2'de açıklama / konum / link / saat dilimi, fake followers'ta `crawled_at` boş. Bir alanı kullanacaksan önce grup başına boş oranına bak (`notebooks/08_cresci_eda.ipynb` 2. bölüm).
4. **`favourites_count`:** genuine'ın %0,9'unda sıfır, bot gruplarında %36–100. Davranış mı toplama mı ayırt edilemiyor → modeli **ile ve olmadan** iki sürüm raporla.
5. **TwiBot ile çakışma:** TwiBot-22 ile 124 ortak hesap, 20'sinde etiket çelişkisi (Cresci botlarının 29'undan 19'u TwiBot-22'de insan); TwiBot-20 ile 18 (2'si etiketli, çelişki yok). TwiBot'ta eğitip Cresci'de test ederken ortak hesapları **test kümesinden çıkar** (`twibot22_temiz/user.parquet` ve `twibot20_temiz/user.parquet` ID'leriyle `NOT IN`). Cresci, TwiBot-20 ve TwiBot-22 tek eğitim kümesinde birleştirilmez.
6. **Graf yok denecek kadar seyrek:** takip kenarı yok; veri içi yanıt 1.923, retweet 2.987, bahsetme 4.482 tekil çift; %96'dan fazlası aynı etiketli, çoğu aynı grup içinde → kenar grup üyeliğini kodlar; Cresci'de GNN / Co-URL anlamlı test değil.
7. **Dönem:** tweet'ler 2007–2015 (Twitter API v1.1); TwiBot-22 (2022) ile özellik dağılımları farklı. Ortak özelliklerde ölçekten bağımsız dönüşüm (log, oran) tercih et.

### 8.6 Kontrol ve yeniden üretim

- **Kontrol (`kontrol.json`):** zip SHA-256'sı `MANIFEST.csv` ile eşleşti; alan sayısı uymayan satır 0; tekrar ID 0; okunamayan tarih 0; Python `csv` ve DuckDB satır sayıları eşit. Genuine `tweets.csv` MySQL dökümü (`bicim: mysql_dokumu`); 437.586 tweet'in metnindeki satır sonu silindi.
- **Yeniden üretim:** `notebooks/07_cresci_parquet.ipynb` — **yalnız Faruk** (ham zip `MyDrive/cresci-2017-ham/`, ortak `HAM/`'da değil). EDA: `notebooks/08_cresci_eda.ipynb` (herkes; `İŞLENMİŞ/cresci17` yeter), sonuçlar `İŞLENMİŞ/eda/cresci/cresci_eda_sonuclar.json`.

### 8.7 `cresci17_temiz/` — dış test katmanı

TwiBot temiz katmanıyla aynı biçim: TwiBot-22'de eğitilen modeli Cresci'de **yeniden eğitmeden** çalıştırmak için. Üreten: `src/cresci_clean.py`, `notebooks/10_cresci_temizlik.ipynb` ([plan](plans/2026-11-19-cresci-temizlik.md)).

```python
C = processed / "cresci17_temiz"
test = con.sql(f"""SELECT * FROM '{C}/user.parquet' JOIN '{C}/user_features.parquet' USING (id)
                   JOIN '{C}/label.parquet' USING (id) WHERE dis_test""")
```

- **`user.parquet`** (14.368 satır): §8.1'deki sütunlar, TwiBot kurallarıyla (§4.1; metin kırpma, `''`/`'None'`/`'null'` → NULL, 2006 öncesi tarih → NULL + `tarih_gecersiz`). **`crawled_at`, `updated` yok** (etiketi tek başına veriyor). Gerçek veride NULL'a çevrilen değer ve geçersiz tarih çıkmadı.
- **`user_features.parquet`**: §4.2'deki 11 özellik, aynı formülle. Referans tarih 2015-11-30 (Cresci'deki en yeni açılış); TwiBot-22'nin 2022-03-14'ünden farklı → `hesap_yasi_gun` iki veri setinde aynı ölçekte değil.
- **`label.parquet`**: §8.2'deki sütunlar + `twibot22_ortak`, `twibot20_ortak` (aynı ID TwiBot `user.parquet`'te var; etiketsiz destek hesapları dahil) ve **`dis_test`** (ikisinde de yok). 124 + 18 − 8 (ikisinde de) = **134 hesap çıkarılır, 14.234 dış test** (genuine 102, traditional #4 20, diğer gruplar 0–4).
- **Ortak özellik kümesi** (`kontrol.json` → `ozellik_kumesi`):

| Liste | Özellikler | Kullanım |
|---|---|---|
| `ana` | `followers_count`, `following_count`, `tweet_count`, `listed_count` (user) · `takipci_takip_orani`, `takip_siniri`, `varsayilan_resim`, `kullanici_adi_uzunluk`, `kullanici_adi_rakam_orani`, `ad_uzunluk` (features) | Dış testin ana sonucu. Kaynak sütun her grupta ≥ %90 dolu (betik kontrol eder) |
| `kisayol_riskli` | `hesap_yasi_gun`, `acilis_yili`, `aciklama_var`, `konum_var`, `link_var` | Açılış dönemi grubun toplandığı dönemi, boşluk göstergeleri toplama biçimini taşıyor (social #2'de açıklama / konum / link ~%100 boş). Eklenirse sonuç **ayrı** raporlanır |

  `favourites_count` TwiBot-22'de yok; yalnız Cresci içi literatür karşılaştırmasında ile/olmadan iki sürüm (§8.5).
- **Kısayol tablosu** (`kontrol.json` → `kisayol_derinlik3_dengeli`; derinlik 3 ağaç, 5 katlı ÇD, dengeli doğruluk, `dis_test` hesapları): `ana` ile tüm botlar × genuine **0,907** (ana + riskli 0,919); grup bazında social #3 0,844 ile traditional #2 0,992 arası. Toplama alanları ve `favourites_count` olmadan da sığ bir ağaç Cresci'yi büyük ölçüde ayırıyor → Cresci dış test skoru bu tabloyla birlikte raporlanır.

## 9. Bluesky — `bluesky/`

Jetstream v2'den (herkese açık firehose) **yalnız linkli gönderilerin linkleri**: gönderi metni, takip ve yanıt bilgisi yok. Toplama Faruk'un bilgisayarında 2026-10-29 15:20 – 2026-12-01 00:00 UTC arasında çalıştı ve **bitti** (karar 13; `src/bluesky_pilot.py run`); dosyalar `export` ile üretilip Drive'a kondu, veri seti artık değişmez. Kaynak, saklanan alanlar ve kurallar: [veri kaynakları §7](veri-kaynaklari.md). Pilot bulguları: [Bluesky pilot raporu](bluesky-pilot-raporu.md).

> **Rol (karar 2, 6 → 15):** platformlar arası Co-URL kenarı (Reddit ↔ Bluesky aynı link, 24 saat içinde) için toplandı; kenar kuruldu ama çok seyrek çıktığı için **modele ve grafa girmez**, raporda olumsuz bulgu olarak verilir. Bluesky içi Co-URL kurulmaz. Etiket yok. Moderasyon işaretli hesapların (takendown, throttled) satırları dosyada **yok** (karar 8); kendi silinen gönderi ve hesaplar toplama sırasında silindi.

| Dosya | Pencere (UTC) | Satır | Gönderi | Yazar | Boyut |
|---|---|---:|---:|---:|---:|
| `url_2026-10-29_2026-11-05.parquet` | 2026-10-29 15:20 → 2026-11-05 16:00 (pilot) | 6.043.149 | 5.496.907 | 487.729 | 460 MB |
| `url_2026-11-05_2026-11-18.parquet` | 2026-11-05 16:00 → 2026-11-18 00:00 | 10.433.540 | 9.479.915 | 605.935 | 794 MB |
| `url_2026-11-18_2026-12-01.parquet` | 2026-11-18 00:00 → 2026-12-01 00:00 | 12.303.072 | 11.162.950 | 602.595 | 913 MB |
| **Toplam** | | **28.779.761** | **26.139.765** | **890.707** (tekil) | 2,17 GB |

- Pilot dosyası 2026-12-02'de bitişteki moderasyon / silme durumuyla yeniden üretildi (önce 6.564.021 satır; 520.872 satır sonradan işaretlenen ya da kendini silen hesaplardandı). Üç dosya aynı kuralla: toplamada 1.652.032 satır moderasyon işaretli 180.136 hesaba ait olduğu için dışarıda.

```python
shutil.copytree(processed / "bluesky", "/content/bluesky", dirs_exist_ok=True)
B = "read_parquet('/content/bluesky/url_*.parquet')"   # dönemler üst üste binmez; birleşik okunabilir

# platformlar arası: aynı url_norm, iki platformda 24 saat içinde (yaygın domain'leri ayrıca süz)
R = f"{processed}/reddit_temiz"
con.sql(f"""
    SELECT b.url_norm, b.author_id AS bluesky_author, r.author_id AS reddit_author,
           epoch(b.created_at) - epoch(r.created_at) AS fark_sn
    FROM {B} b JOIN '{R}/url.parquet' r USING (url_norm)
    WHERE NOT r.reddit_ici AND NOT b.kisaltici AND abs(epoch(b.created_at) - epoch(r.created_at)) <= 86400""")
```

### 9.1 `url_*.parquet` — gönderi × link

| Sütun | Tür | Anlam | Not |
|---|---|---|---|
| `post_id` | VARCHAR | Gönderi (DID/rkey'in tuzlu hash'i, 16 karakter) | Bir gönderide birden çok link → aynı `post_id` birden çok satırda (gönderi başına 1,10) |
| `author_id` | VARCHAR | Yazar (`b_…`, takma kimlik) | Reddit `r_…` ile aynı tuz, farklı önek; **iki platform arasında hesap eşleştirmesi yok** |
| `created_at` | TIMESTAMPTZ | Jetstream'in olayı gördüğü an (UTC) | **Zaman için bunu kullan** |
| `posted_at` | TIMESTAMPTZ | Gönderinin kendi `createdAt`'i (istemci saati) | ⚠️ %12,1'i `created_at`'ten 1 günden fazla eski (geriye tarihlenmiş/içe aktarılmış; 60.502'si 2024 öncesi) |
| `lang` | VARCHAR | Dil(ler), virgülle | Boş %36,1; en 12,3 M · ja 1,46 M · es 639 bin · fr 603 bin · de 571 bin |
| `crypto` | BOOLEAN | Metinde veya linkte kripto kalıbı (`CRYPTO_RE`) | 201.489 satır (%0,7). Kelime/cashtag kalıbı, yanlış pozitifi var; metin saklanmadığı için yeniden hesaplanamaz |
| `url` | VARCHAR | Link (facet + dış bağlantı önizlemesi) | bsky.app / bsky.social / go.bsky.app iç linkleri toplamada atıldı |
| `domain`, `url_norm` | VARCHAR | TwiBot `tweet_url` (§4.8) ve Reddit `url.parquet` (§7.4) ile **aynı normalizasyon** (`twibot_tweets.url_sql`) | 18,33 M farklı `url_norm`, 526 bin domain |
| `kisaltici` | BOOLEAN | Kısaltıcı (`twibot_tweets.SHORTENERS`) | 1.197.821 satır (%4,2); dlvr.it 320 bin, bit.ly 247 bin, is.gd 233 bin |

- Sayılar üç dosyanın toplamı (2026-12-03).
- ≥2 farklı yazarın paylaştığı `url_norm`: 1.353.746 (Bluesky içi Co-URL kenarı kurulmayacak, karar 15).
- Hesap bilgisi (açılış tarihi, takipçi) dosyada yok; yalnız kripto bayraklı yazarlar için yerelde toplu sayı var (pilot raporu §5).

### 9.2 Kullanım uyarıları

1. **Yalnız linkli gönderiler:** linksiz gönderi, yanıt, alıntı, beğeni, repost ve takip yok → Bluesky'de yanıt/takip grafiği kurulamaz; yalnız ortak link kenarı.
2. **Hesap eşleştirmesi yok:** Reddit yazarı ile Bluesky yazarı arasındaki kenar "aynı linki paylaştılar" demek, "aynı kişi" değil.
3. **Kısaltıcılar ayrı tabloda açıldı (§10):** `kisaltici` satırını `kisaltici.parquet` hedefiyle eşle; açılmayanları (%0,9) kenar dışında bırak. Kenar tabloları (§7.6) bunu kendisi yapıyor.
4. **Gizlilik:** URL'ler kişisel sayfa içerebilir; çıktıda tekil link/hesap gösterme, toplu sayı ver.

## 10. Açılan kısa linkler — `kisaltici.parquet`

Bluesky'daki kısa linklerin (bit.ly, dlvr.it…) hedefleri. Faruk'un bilgisayarında her gün açıldı; Bluesky toplaması bitince son tur 2026-12-01'de çalıştı ve görev kapatıldı (**son hâli**: 935.236 kısa link, 926.939 açıldı; ölü 1.354, yönlendirme yok 5.691, hata 1.252) ([plan](plans/2026-11-06-kisaltici-acma.md), `src/resolve_shorteners.py`). **Yalnız kısaltıcı sunucusuna istek atıldı**; hedef site ziyaret edilmedi.

| Sütun | Tür | Anlam |
|---|---|---|
| `url_norm`, `domain` | VARCHAR | Kısa link ve kısaltıcı (§9 `url_norm` ile birleştir) |
| `hedef_url` | VARCHAR | Kısaltıcının yönlendirdiği adres (kısaltıcı zinciri en çok 5 adım izlendi) |
| `hedef_domain`, `hedef_url_norm` | VARCHAR | Hedefin normalize hâli (`twibot_tweets.url_sql`) |
| `adim` | BIGINT | Kısaltıcı adımı (genelde 1) |
| `durum` | VARCHAR | `acildi` · `olu` (404/410) · `yonlendirme_yok` (ara/ölü sayfa) · `hata` (yeniden denenir) |
| `http_kodu` | INTEGER | Son yanıtın kodu |
| `acilma_zamani` | TIMESTAMPTZ | Açıldığı an |

- Kullanım: Co-URL ve OSINT eşleşmesinde `coalesce(hedef_url_norm, url_norm)`. Kenar tabloları (§7.6) bunu kendisi yapıyor.
- Kısaltıcının kendi uyarı sayfasına yönlenen link (ör. `bitly.com/a/warning`) kendi başına zararlı sinyali.
- Reddit kısa linkleri (373) bu tabloda yok; kuyruk yalnız Bluesky'den beslendi → Reddit'te açılmamış kısa linkler kenar dışında.

## 11. Tehdit — `tehdit/` (`İŞLENMİŞ/` kökünde)

Üç platformdaki linklerin MetaMask `eth-phishing-detect` kara listesiyle eşleşmesi; Murat'ın `urls.threat_score` sütununun kaynağı. Üretim: `src/metamask_tehdit.py` (ortak modül `src/metamask.py`), `notebooks/13_metamask_tehdit.ipynb` ([plan](plans/2026-11-29-metamask-tehdit.md)). OSINT beslemeleri eşleşme vermediği için kaynak yalnız MetaMask ([veri kaynakları §5](veri-kaynaklari.md)).

| Dosya | İçerik |
|---|---|
| `metamask_url.parquet` | **Yalnız eşleşen linkler.** `platform` (`reddit` · `bluesky` · `twibot22`), `url_norm`, `domain`, `eslesen_alan_adi` (eşleşen kara liste girdisi), `threat_score` (= 1), `kaynak` (`metamask:<commit kısa>`) |
| `ozet.json` | MetaMask commit, SHA-256, liste boyutları; platform başına `satir`, `eslesen_link`, `eslesen_alan_adi`, `eslesen_yazar`; TwiBot-22'de eşleşen yazarların split başına bot oranı ve taban; Bluesky'de eşleşen linklerin `crypto` bayrağıyla örtüşmesi |

- **Kullanım:** `url_norm` + `platform` ile eşle; tabloda olmayan link = `threat_score` 0.
- **Eşleşme kuralı:** linkin alan adı ya da üst alan adı kara listede ve hiçbiri beyaz listede değil. `fuzzylist` (benzer yazım) kullanılmaz.
- **Girdiler:** Reddit `url.parquet` (`reddit_ici` hariç), `bluesky/url_*.parquet`, TwiBot-22 `tweet_url/` (`ic_link` hariç). Reddit ve Bluesky kısa linkleri `kisaltici.parquet` hedefiyle eşlenir (§10); TwiBot kısa linkleri açılmadı (%15) → o eşleşmeler kaçar, sayılar alt sınırdır.
- ⛔ **Döngüsellik:** Reddit zayıf etiketinin zararlı-link sinyali (§7.8) de MetaMask'tan → Reddit'te `threat_score` modele özellik olarak verilmez (yalnız RAG / rapor). TwiBot-22'de döngüsellik yok ama sinyal de yok (aşağıda).
- **Sayılar (2026-12-03, commit `6284ea8`; Reddit Nisan–Kasım, Bluesky üç dosya):** Reddit 35 link · 29 alan adı · 180 yazar · Bluesky 302 · 38 · 67 · TwiBot-22 128 · 29 · 82. Önceki (2026-11-29, `86642e9`): Reddit 35 · 29 · 186, Bluesky 54 · 15 · 15 (yalnız pilot), TwiBot-22 137 · 32 · 104.
- Liste sürümler arasında değişiyor (girdi silinebiliyor): `86642e9` → `6284ea8` arasında Reddit'te 3 alan adı listeden çıktı, 3 yeni eşleşti; TwiBot'ta 2 çıktı. Reddit eşleşmeleri Temmuz'da en yüksek (70 yazar), Kasım'da 4 yazar.
- ⚠️ **Yalnız Reddit'te anlamlı.** TwiBot-22'de sinyal yok (eşleşen yazarların bot oranı train %8,2 / taban %5,6; val %19,0 / %25,8; test %33,3 / %24,7, 12 yazar) ve en sık eşleşmeler haber / spor siteleri (büyük olasılıkla sonradan el değiştirip listeye girmiş; listede ekleme tarihi yok → eski linkler için yanlış pozitif). Bluesky'de en sık `2.vu` (112 satır, kısaltıcı / barındırma alan adı bütünüyle listede); eşleşenlerin %3,4'ü `crypto` bayraklı (taban %0,7). → TwiBot ve Bluesky'de `threat_score`'u modele özellik olarak verme; RAG / raporda "MetaMask eşleşmesi" olarak, bu sınırla göster.
- Sabit commit'e bağlı (`src/metamask.py`, `6284ea8`; aylık yenileme sona erdiği için yükseltilmez, karar 16). Aynı yolda dosya varsa defter üzerine yazmaz: önce Drive'da elle sil.

## 12. RAG küme raporları — `rag/` (`İŞLENMİŞ/` kökünde)

Küme başına LLM ön değerlendirmesi: kod sayıları hesaplar ve etiketsiz bir kanıt paketi kurar, model (Vertex `google/gemini-4-argon`) yorumlar, doğrulayıcı denetler. Üretim: `src/rag_kanit.py` + `notebooks/16_rag_kanit.ipynb` (kanıt tabloları), `veritabani/scripts/rag.py` (paket, istem, doğrulayıcı), `rag_kosu.py` (koşu), `rag_degerlendir.py` (TwiBot değerlendirmesi) ([plan](plans/2026-12-11-rag.md)).

| Dosya | Satır | İçerik |
|---|---|---|
| `kume_tehdit_reddit.parquet` | 178 | Reddit kartlı küme başına MetaMask özeti (tam küme, pilot değil): `cluster_id`, `n_hesap`, `kara_link`, `kara_hesap`, `kara_hesap_orani`, `riskli_alan_adlari` (JSON metni: alan adı → hesap sayısı) |
| `kume_karti_t22.parquet` | 759 | TwiBot-22 koordinasyon kümesi kartı (82 sütun; hesap özelliklerinin `ort_`/`med_`'i, `ic_kenar`, `es_zamanli_kenar`, `yogunluk`, saat dağılımı `ort_h00–23`, alan adları, MetaMask). **Etiket yok.** |
| `kume_degerlendirme_t22.parquet` | 759 | Yalnız değerlendirme için: `n_val_test_etiketli`, `val_test_bot_orani`, `n_train_etiketli`, `train_bot_orani`. **LLM'e verilmez.** |
| `kume_rapor.parquet` | 448 | `kume`, `kaynak` (`reddit` · `t22`), `seviye` (düşük · orta · yüksek), `dogrulama` (`gecti` · `basarisiz` · `hata`), `deneme` (1–2), `hatalar`, `rapor` (JSON: `topluluk`, `lehine[{iddia, kaynak}]`, `aleyhine[…]`, `seviye`, `gerekce`), `paket` (JSON: modele giden kanıt), `model` |

- **`kara_hesap`** = kara listeli bir alan adına en az bir link paylaşmış hesap (hesabın kendisi listede değil). **`kara_link`** = eşleşen **tekil** URL sayısı; Murat'ın paneli satır (paylaşım) sayıyor, iki sayı farklı olabilir.
- **Kapsam:** Reddit 178 kartlı kümenin tamamı; TwiBot-22'de ≥ 3 val/test etiketli 270 küme (etiket yalnız küme seçiminde kullanılır).
- ⛔ **Pakete girmeyenler:** etiket, zayıf etiket, bot skoru (`yasak_alan_kontrol` + test). TwiBot'ta tweet metni ve kullanıcı adı yok (veri sahiplerinin erişim koşulu); Reddit pasajları yalnız `secim = 'kume_rastgele'` hesaplardan, 280 karakter.
- **Sürümler:** Reddit raporları paket/istem **v2.2** (graf alanları ve `tek_icerik_orani` lehine kaynak olamaz; kara listeli hesap payı < %10 → en fazla orta); TwiBot raporları v2.1 (istemi v2.2'de değişmedi). v2.1 Reddit çıktısı yerelde `kume_rapor_v21.parquet` (yalnız karşılaştırma).
- **Sonuçlar (2026-12-12):** 448/448 doğrulamadan geçti. Seviye Reddit 164 / 13 / 1, TwiBot 185 / 68 / 17. TwiBot: seviye ile val/test bot oranı Spearman ρ = +0,25 [GA95 +0,13, +0,37] (metin tekrarı +0,00, train etiket oranı +0,19, rastgele −0,07); düşük ↔ diğerleri ayrışıyor, orta ↔ yüksek ayrışmıyor. Reddit bağımsız kör hakem (22 küme): seviye uyumu 21/22.
- ⚠️ **Sınırlar:** `seviye` bir ön değerlendirmedir, bot hükmü değil; modele özellik olarak verme (Reddit'te MetaMask döngüselliği, §11). Bilinen küçük hatalar: bazı raporlar `kara_hesap`'ı "payda" diye anıyor (istemdeki ifadeden), `ilk_gorulme_gun_medyan`'ı yönü belirsiz yorumluyor; az hesapla sınırlı yoğun link sinyalini düşük okuyabiliyor (rd_k5_11).

## 13. Sürüm

| Katman | Üreten | Commit |
|---|---|---|
| Ham → Parquet (`twibot22/`, `twibot20/`) | `src/twibot_to_parquet.py`, `notebooks/01_twibot_parquet.ipynb` | `4c8fc8e` |
| Temiz katman (`*_temiz/`, `twibot_ortak_hesap.parquet`) | `src/twibot_clean.py`, `notebooks/03_twibot_temizlik.ipynb` | `92f262b` |
| EDA | `notebooks/02_twibot_eda.ipynb` | `1e5aedf` |
| Tweet'ler (`tweet/`, `tweet_url/`, `tweet_ozet.json`) | `src/twibot_tweets.py`, `notebooks/04_twibot_tweet.ipynb` | `722df25`, `26f4f4c` |
| Türetilmiş kenarlar (`edge_turetilmis/`) | `src/twibot_co_url.py`, `notebooks/05_twibot_co_url.ipynb` | `7c91c28` |
| Reddit temiz katmanı (`reddit_temiz/`) | `src/reddit_parquet.py`, `notebooks/06_reddit_parquet.ipynb` | `0395603` |
| Cresci-2017 (`cresci17/`) | `src/cresci_to_parquet.py`, `notebooks/07_cresci_parquet.ipynb` | `79b9c36` |
| Cresci EDA | `notebooks/08_cresci_eda.ipynb` | `90dee5f` |
| Cresci dış test katmanı (`cresci17_temiz/`) | `src/cresci_clean.py`, `notebooks/10_cresci_temizlik.ipynb` | `aca6519` |
| Reddit zayıf etiket skoru (`reddit_temiz/zayif_etiket.parquet`) | `src/reddit_weak_labels.py`, `notebooks/11_zayif_etiket.ipynb` | `97d218b` |
| MetaMask tehdit (`tehdit/`) | `src/metamask_tehdit.py`, `src/metamask.py`, `notebooks/13_metamask_tehdit.ipynb` | `943af49` (MetaMask `6284ea8`) |
| Altın set (`altin_set/`) | `src/gold_set.py`, `notebooks/12_altin_set.ipynb` | bu sürüm |
| Bluesky (`bluesky/`) | `src/bluesky_pilot.py export` (yalnız Faruk; kaynak yerel) | `f164240` |
| Reddit kenarları (`reddit_temiz/edge_turetilmis/`) | `src/reddit_edges.py`, `notebooks/09_reddit_kenar.ipynb` | `9751e73` |
| Açılan kısa linkler (`kisaltici.parquet`) | `src/resolve_shorteners.py` (Faruk'un bilgisayarında günlük) | `9751e73` |
| Hesap yaşı vekili (`reddit_hesap_yasi.parquet`) | `src/reddit_author_age.py` (Faruk'un bilgisayarında sürekli) | bu sürüm |
| RAG kanıt tabloları (`rag/kume_*`) | `src/rag_kanit.py`, `notebooks/16_rag_kanit.ipynb` | `585d932` |
| RAG raporları (`rag/kume_rapor.parquet`) | `veritabani/scripts/rag.py`, `rag_kosu.py` (yerel, Vertex) | bu sürüm |

Sorular ve düzeltmeler: Faruk.
