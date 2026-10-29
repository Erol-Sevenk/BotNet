# Veri Sözlüğü

**Kapsam (2026-10-29):** TwiBot-22 ve TwiBot-20 temiz katmanı (kullanıcı, etiket, graf). Henüz yok: tweet'ler, Reddit, Bluesky — hazır oldukça bu belgeye bölüm olarak eklenecek.
İlgili belgeler: [EDA raporu](twibot-eda-raporu.md) (bulgular ve gerekçeler) · [veri kaynakları](veri-kaynaklari.md) (erişim, lisans) · [temizlik planı](plans/2026-10-29-twibot-temizlik.md) (kontrol sonuçları).

> TwiBot verisi ekip içinde kalır (veri sahiplerinin erişim koşulu). Çıktılarda, rapor ve sunumlarda ham satır (kullanıcı adı, açıklama, tweet) yer almaz; yalnız toplu sayılar.

## 1. Erişim

Ortak Drive klasörü `Botnet -Veri Madenciliği` → kendi Drive'ım'a **kısayol** olarak ekle. Colab'da yol:

```
/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri/İŞLENMİŞ/
  twibot22_temiz/   user.parquet · user_features.parquet · label.parquet · list.parquet · hashtag.parquet · edge/ · kontrol.json
  twibot20_temiz/   user.parquet · user_features.parquet · label.parquet · edge/ · kontrol.json
  twibot_ortak_hesap.parquet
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
| `u` | kullanıcı | `user.parquet`, `user_features.parquet`, `label.parquet` |
| `t` | tweet | henüz yok (tweet'ler sonraki adımda) |
| `l` | liste | `list.parquet` (yalnız TwiBot-22) |
| `h` | hashtag | `hashtag.parquet` (yalnız TwiBot-22) |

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

Kontrol (temizlik, `kontrol.json`): iki sette de **tekrar eden kenar, öz döngü, kullanıcı/liste/hashtag tablosunda olmayan uç yok**. Tweet uçları henüz kontrol edilemedi (tweet tablosu yok).

### 4.6 `twibot_ortak_hesap.parquet` — iki veri setinde bulunan hesaplar (29.806 satır)

| Sütun | Tür | Anlam |
|---|---|---|
| `id` | VARCHAR | Kullanıcı ID'si |
| `label_20`, `split_20` | VARCHAR | TwiBot-20'deki etiket ve split (`support` ise etiket NULL) |
| `label_22`, `split_22` | VARCHAR | TwiBot-22'deki etiket ve split |
| `etiket_celisik` | BOOLEAN | İki sette de etiketli ve etiketler farklı (659 hesap) |
| `twibot22_degerlendirme` | BOOLEAN | TwiBot-22'de `val` veya `test` split'inde |

Kullanım: TwiBot-20'de eğitip TwiBot-22'de test edersen `WHERE NOT twibot22_degerlendirme` ile bu hesapları eğitimden çıkar (194 etiketli hesap).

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

## 7. Sürüm

| Katman | Üreten | Commit |
|---|---|---|
| Ham → Parquet (`twibot22/`, `twibot20/`) | `src/twibot_to_parquet.py`, `notebooks/01_twibot_parquet.ipynb` | `4c8fc8e` |
| Temiz katman (`*_temiz/`, `twibot_ortak_hesap.parquet`) | `src/twibot_clean.py`, `notebooks/03_twibot_temizlik.ipynb` | `92f262b` |
| EDA | `notebooks/02_twibot_eda.ipynb` | `1e5aedf` |

Sorular ve düzeltmeler: Faruk.
