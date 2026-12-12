# veritabani/ — Veritabanı ve RAG katmanı

Sosyal Ağ Madenciliği / Botnet projesinin veri tabanı kısmı (sorumlu: Murat Enes Ulusoy).
Faruk'un temizlediği veriyi (Drive `02_Veri/İŞLENMİŞ`) ve Erol'un graf çıktılarını
(`02_Veri/GRAF_CIKTI`) tek bir şemada birleştirir, PostgreSQL + pgvector'e yükler ve
üzerinde hibrit arama ile küme raporu (RAG) çalıştırır.

> Bu repoda **yalnız kod** var. Veri (parquet, altın set, tehdit listesi) Drive'da durur;
> TwiBot verisi kullanım koşulları gereği ekip dışına çıkamaz. Şifreler `.env` dosyasındadır.

## Mimari: iki katman

| Katman | Nerede | Ne işe yarar |
|---|---|---|
| **1. Analitik (DuckDB)** | Colab, `02_Veri/ORTAK_SEMA/ortak_sema.duckdb` | Tüm veri setlerini (Reddit, Bluesky, TwiBot-20/22, Cresci-17) kopyalamadan, parquet üzerinde `actors`, `contents`, `urls`, `interactions`, `graph_scores` görünümleriyle sorgular |
| **2. Servis / RAG (PostgreSQL + pgvector)** | Docker, yerel | Pilot hesapları, graf skorlarını, 384 boyutlu vektörleri, tehdit skorunu ve altın seti tutar; hibrit arama ve küme raporu buradan çalışır |

## Klasörler

```
db/        docker-compose.yml (PostgreSQL 16 + pgvector), init.sql (şema)
colab/     DuckDB ortak şema (v1 notebook, v2, v2.1, güncel görünüm SQL'i) ve pilot üreten Colab kodları
scripts/   parquet -> PostgreSQL yükleme, vektörleme, hibrit arama
```

### colab/ — ortak şemanın sürümleri (v1 → v2 → v2.1)

Ortak şema (`ortak_sema.duckdb`) Drive'daki parquet dosyalarına bakan **görünümlerden** (VIEW) oluşur; veri kopyalanmaz.
Görünümler üç adımda gelişti:

| Sürüm | Tarih | Dosya | Ne değişti, neden |
|---|---|---|---|
| **v1** | 19–22 Kasım | `ortak_sema_v1_ilk_kurulum.ipynb` | **İlk kurulum.** Reddit ve X veri setlerinin keşfi; `actors`, `contents`, `urls`, `interactions`, `graph_scores` görünümleri; PostgreSQL'e gidecek Reddit pilotunun (`pg_pilot/`) üretimi; ilk TwiBot-22 pilotu (20–100 hesaplık en büyük 4 küme). Tarihî kayıt olarak saklanır, her hücrenin üstünde ne yaptığı ve sonradan neyin değiştiği yazıyor. |
| **v2** | 29 Kasım | `ortak_sema_v2.py` | **Doğruluk düzeltmeleri** (veri sözlüğüne göre): v1'de Reddit'te zayıf etikette şüpheli olmayan hesaplar `is_bot=FALSE` ("insan") oluyordu → artık yalnız 91 şüpheli TRUE, diğerleri NULL. TwiBot için resmi `split` sütunu. Kısa linkler (`bit.ly` vb.) `kisaltici.parquet` ile hedef adrese açılıyor. Co-URL kenarlarından site içi linkler, retweet'ler ve açılamamış kısa linkler çıkarıldı. TwiBot-22 pilotu Erol'un 13 şüpheli kümesinden yeniden üretildi. |
| **v2.1** | 29 Kasım | `ortak_sema_v2_1_hafiflet.py` | **Performans.** v2'de `actors` görünümünün Bluesky kolu her sorguda 490 MB'lık dosyayı, `urls` görünümünün kısa link kolu da `kisaltici.parquet`'i baştan grupluyordu; Colab'da sorgular takılıyordu. İkisi önceden hesaplanıp küçük ara tablolara (`ORTAK_SEMA/ara/`) bağlandı; sorgular saniyelere indi. Bluesky'ye yeni dosya gelince yeniden çalıştırılmalı. |

| Dosya | Açıklama |
|---|---|
| `ortak_sema_gorunumler.sql` | Görünümlerin **şu anki** SQL tanımları (v2.1), DuckDB dosyasından çıkarıldı. `contents` görünümünün tanımı yalnız burada (v1 notebook'una kaydedilmemişti). |
| `ortak_sema_v1_ilk_kurulum.ipynb` | v1 notebook'u (çıktıları temizlenmiş, hücre açıklamalı) |
| `ortak_sema_v2.py` | v2 görünümleri |
| `ortak_sema_v2_1_hafiflet.py` | v2.1 ara tablolar |
| `t22_pilot_uret.py` | 13 şüpheli TwiBot-22 kümesinden pilot paketi (`t22_pilot_v2/`). Dosyaları önce Colab diskine kopyalar (Drive'dan rastgele okuma çok yavaş) |
| `pilot_paket_indir.py` | Pilotu ve Erol'un ek dosyalarını pilot hesaplara süzüp tek zip olarak indirir |

**Sıfırdan kurulum sırası (DuckDB):** `ortak_sema_gorunumler.sql` içindeki tanımları çalıştır (ya da önce `ortak_sema_v2.py`, sonra `ortak_sema_v2_1_hafiflet.py`). Ardından `pg_pilot/` için v1 notebook'unun 8. hücresini, TwiBot-22 pilotu için `t22_pilot_uret.py`'yi çalıştır. v1 notebook'unun geri kalanı keşif ve tarihçedir.

### scripts/

| Dosya | Açıklama |
|---|---|
| `pg_ortak.py` | Ortak yardımcılar: `.env`'den bağlantı, NaN/NaT → NULL dönüşümü (pandas NaN'ı psycopg2 `'NaN'` sayısı olarak yazıyordu) |
| `yukle.py` | Reddit pilotunu (`pg_pilot/*.parquet`) ilk kez yükler |
| `db_duzelt.py` | Tek seferlik düzeltme: NaN → NULL, Reddit'te yanlışlıkla "insan" yazılan 240 hesabı NULL yapma, küme özetlerinde kaybolan küme kimliğini geri getirme, `split` sütunu |
| `skor_guncelle.py` | Erol'un graf skorlarını (`graf_skorlari_reddit.parquet`) `actors` tablosuna UPDATE eder; boşlar NULL kalır |
| `t22_yukle.py` | TwiBot-22 pilotunu (`t22_pilot_v2/`) yükler; eski pilotu siler |
| `kume_ozet_yukle.py` | Küme özetleri, şüpheli TwiBot kümeleri, Reddit küme kartı (Kasım koşusunda 178 küme) ve alan adı bileşenleri. Kart, skorlar ve bileşenler aynı Leiden koşusundan **birlikte** yüklenmeli |
| `ek_yukle.py` | TwiBot-22 bot skoru (`actors.bot_score`), hesap içerik özellikleri (`actor_features_t22`), mention/retweet/reply/quote kenarları |
| `tehdit_yukle.py` | Faruk'un MetaMask kara listesi eşleşmelerini `urls.threat_score`'a yazar (url_norm + platform). Zayıf etiketle döngüsel olduğu için **modele özellik değil**, yalnız RAG/rapor |
| `altin_yukle.py` | Altın seti (293 kart) `altin_set` tablosuna yükler. Etiket = Claude + Gemini + GLM çoğunluğu, 30 deneme kartında insan referansı. Belirsiz kartlar `belirsiz` ile işaretli; oranlar `agirlik` ile hesaplanır |
| `vektorle.py` | Vektörü boş içerikleri all-MiniLM-L6-v2 (384 boyut) ile vektörler (CUDA varsa GPU) |
| `hibrit_ara.py` | RAG: anahtar kelime (tsvector) + anlam (pgvector) aramasını RRF ile birleştirir; `kume` komutu küme kartı, alan adları, kara liste ve içerik örneklerinden **etiketsiz** kanıt paketi çıkarıp yerel LLM'e (Ollama) Türkçe rapor yazdırır. Paketin esası kümenin tamamı (`tam_kume`: küme kartı + boyut); veritabanından hesaplanan sayılar taraflı pilot alt kümesinden geldiği için ayrı `pilot_alt_kumesi` bölümünde, kapsama oranıyla verilir; içerik örnekleri yalnız rastgele küme örnekleminden gelir |
| `rastgele_yukle.py` | Taraflı olmayan **rastgele küme örneklemi** (Faruk, 11 Aralık): kartı olan 178 kümenin her birinden, pilot dışından, sabit tohumla (20261211) 10 hesap = 1.780 hesap; içerikleri, linkleri ve kenarlarıyla. `actors.secim` = `pilot` / `kume_rastgele` |
| `rapor_yukle.py` | Faruk'un RAG küme raporlarını (`rag/kume_rapor.parquet`, 448 rapor: Reddit 178, TwiBot-22 270) `kume_rapor` tablosuna yükler: seviye (düşük / orta / yüksek), doğrulama, rapor JSON'u (topluluk, lehine / aleyhine kanıt + kaynağı, gerekçe) ve modele giden kanıt paketi. Panelde **LLM ön değerlendirmesi** sayfasında gösterilir; seviye bot hükmü değildir, modele özellik olarak verilmez |
| `ekran_ciktilari.py` | Sunum için güncel tablo çıktılarını üretir |

## Kurulum

1. `veritabani/.env.example` dosyasını `veritabani/.env` adıyla kopyala, şifreyi yaz.
2. Veritabanını başlat:
   ```bash
   cd db && docker compose up -d
   ```
3. `pip install pandas pyarrow psycopg2-binary sentence-transformers torch`
4. Drive'dan veri dosyalarını `veritabani/` klasörüne indir (`pg_pilot/`, `t22_pilot_v2/`, `graf_skorlari_reddit.parquet`,
   `kume_ozet_reddit.parquet`, `supheli_kumeler_t22.parquet`, `kume_karti_reddit.parquet`,
   `alan_adi_bilesen_reddit.parquet`, `tehdit/`, `altin_set/`). Bunlar `.gitignore` ile dışarıda tutulur.

## Çalıştırma sırası (`veritabani/` klasöründen)

```bash
py scripts/yukle.py            # Reddit pilotu
py scripts/db_duzelt.py        # (eski kurulum için) NaN ve etiket düzeltmesi
py scripts/skor_guncelle.py    # graf skorları
py scripts/t22_yukle.py        # TwiBot-22 pilotu
py scripts/kume_ozet_yukle.py  # küme özetleri + küme kartı + alan adı bileşenleri
py scripts/ek_yukle.py         # bot skoru, içerik özellikleri, etkileşim kenarları
py scripts/tehdit_yukle.py     # MetaMask tehdit skoru
py scripts/altin_yukle.py      # altın set
py scripts/rastgele_yukle.py   # rastgele küme örneklemi (sonra tehdit_yukle.py + vektorle.py)
py scripts/vektorle.py         # vektörleme
py scripts/rapor_yukle.py      # RAG küme raporları (Faruk, rag/kume_rapor.parquet)
```

## RAG kullanımı

```bash
py scripts/hibrit_ara.py kumeler                                   # kümeleri listele (tam boyut + pilot)
py scripts/hibrit_ara.py ara "free airdrop claim wallet" --kaynak reddit_live
py scripts/hibrit_ara.py kume rd_k5_1 --llm                        # Ollama ile küme raporu (kimlikler koşuya özel, önce kumeler)
```
LLM yerel çalışır (Ollama, önerilen model `qwen2.5:7b`); hiçbir metin harici API'ye gönderilmez.
Zayıf etiket ve gerçek etiketler LLM'e verilmez (döngüsellik).

Takımın asıl raporları Faruk'un RAG hattından gelir (12 Aralık, `google/gemini-4-argon`, 448/448 doğrulamadan geçti):
Reddit'te `rd_k5_1` yüksek, 13 küme orta, 164 küme düşük; TwiBot-22'de 17 / 68 / 185. Ayrıntı: `docs/veri-sozlugu.md` §12.

## Güncel durum (11 Aralık 2026, Kasım güncellemesi)

| Tablo | reddit_live | twibot22 |
|---|---|---|
| actors | 331 pilot (90 zayıf etiket şüpheli) + 1.780 rastgele küme örneklemi | 167 (112 bot, 13 şüpheli küme) |
| contents (hepsi vektörlü) | 42.085 | 3.305 |
| urls (kara listede) | 44.144 (197) | 12.215 (0) |
| altin_set | 293 kart | — |
| kume_rapor (LLM ön değerlendirmesi) | 178 küme | 270 küme |

## Bilinen sınırlar
- Reddit etiketleri zayıf etiket: 90 şüpheli dışındakiler "insan" değil, **bilinmiyor** (NULL).
- `cluster_id` tek Leiden koşusuna aittir; yeni koşuda değişir, dört graf dosyası birlikte yeniden yüklenmeli ve eski kimlikler silinmeli.
- Veritabanındaki Reddit hesapları **taraflı bir pilottur** (şüpheli ve altın set ağırlıklı; 90 şüphelinin hepsi pilotta). Pilottan hesaplanan küme sayıları kümeyi temsil etmez: `rd_k5_1` grafta 356 hesap / 48 şüpheli iken pilotta 54 hesap / 48 şüpheli. Küme oranları için `cluster_summaries_reddit` / `cluster_cards_reddit` (tam küme) kullanılmalı. Taraflı olmayan örnek gerekiyorsa `secim = 'kume_rastgele'` hesaplarını kullanın (küme başına 10).
- `threat_score` yalnız rapor içindir; Reddit zayıf etiketinin zararlı link sinyali de MetaMask'tan geldiği için modele verilmez.
- Altın set etiketi "gerçek" değil, "LLM + insan konsensüsü"dür; belirsiz kartlar ayrı raporlanmalıdır.
