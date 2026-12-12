# Veri Kaynakları Envanteri

**Son güncelleme:** 2026-10-22 · **Plan:** [plans/2026-10-22-veri-toplama.md](plans/2026-10-22-veri-toplama.md)

Durum etiketleri: ✅ resmî kaynaktan doğrulandı · ⚠️ ikincil kaynak / doğrulanacak · ⏳ başvuru bekleniyor

## 1. Özet Tablo

| Kaynak | Platform | Rol | Etiket | Grafik | Erişim | Maliyet | Durum |
|---|---|---|---|---|---|---|---|
| TwiBot-22 | X | Ana eğitim + değerlendirme (karar 11) | Bot/insan | Var (14 ilişki tipi) | Google grubu `twibot_access` + Drive | 0 $ | ✅ erişim verildi |
| TwiBot-20 | X | Geliştirme/prototip + yayımlanmış sonuçlarla karşılaştırma (karar 11) | Bot/insan | Var (follower/following) | Google grubu `twibot_access` + Drive | 0 $ | ✅ erişim verildi |
| Cresci-2017 | X | Dış test + literatür karşılaştırması (karar 10) | Bot/insan (alt gruplar) | Tweet alanlarından kısmen (seyrek, grup içi) | Yazarın paylaşımı (MIB sayfası) | 0 $ | ✅ tam sürüm işlendi |
| Arctic Shift | Reddit | Tarihsel kripto/finans verisi | Yok (zayıf etiket türetilecek) | Yanıt ağacından kurulacak | Ücretsiz, anahtarsız | 0 $ | ✅ |
| Reddit Data API | Reddit | Canlı veri | Yok | Yanıt ağacından | OAuth uygulaması, manuel onay | 0 $ (ticari olmayan) | ❌ reddedildi (22.10.2026) |
| X API (pay-per-use) | X | Opsiyonel canlı demo | Yok | Pahalı (bkz. §4) | Developer Console, ön ödemeli kredi | bkz. §4 | ✅ fiyatlar |
| VirusTotal Public API | OSINT | URL/domain itibarı | — | — | Ücretsiz hesap | 0 $ | ✅ |
| AbuseIPDB | OSINT | IP itibarı | — | — | Ücretsiz hesap | 0 $ | ✅ |
| URLhaus / OpenPhish / PhishTank | OSINT | Etiketli zararlı URL (doğruluk verisi) | Zararlı URL | — | Ücretsiz feed | 0 $ | ⚠️ |
| SNAP soc-RedditHyperlinks | Reddit | Opsiyonel topluluk tespiti benchmark'ı | Yok | Subreddit→subreddit | Doğrudan indirme | 0 $ | — |
| Bluesky Jetstream | Bluesky | Platformlar arası Co-URL kenarı (karar 2, 6) — pilot; kenar seyrek, modele girmez (karar 15) | Yok (moderasyon işareti yan sinyal) | Ortak link (Co-URL) | Herkese açık, anahtarsız | 0 $ | ✅ pilot bitti (bkz. §7) |

## 2. X (Twitter) Veri Setleri

### Erişim (TwiBot-20 ve TwiBot-22) ✅
- 2026-10-23: Başvuru onaylandı. Önce Google grubu https://groups.google.com/g/twibot_access 'a katılma isteği → onaydan sonra Drive klasörleri açılır (bağlantılar onay e-postasında).
- Grupta yalnız Faruk (gmail hesabı) üye. Onay e-postası **ekip içi paylaşıma izin veriyor** → ortak proje klasörüne kopya ([plan](plans/2026-10-24-twibot-yukleme.md)):
  - `Botnet -Veri Madenciliği/02_Veri/HAM/Twibot22/`, `Twibot20/`: kaynak klasörlerin sunucu tarafı kopyası (sabit sürüm) + `HAM/MANIFEST.csv` (md5, kaynaktaki değiştirilme tarihi). Salt-okunur kabul edilir. Kopyaların sahibi Faruk (kota onun 5 TB'ından).
  - Ekip üyeleri ortak klasörü kendi Drive'ım'a kısayol olarak ekler; Colab'ı kendi hesabıyla kullanır (Colab yalnız çalıştıran hesabın Drive'ını bağlar).
  - Veri ekip dışına çıkmaz.
- Kaynak Drive'daki TwiBot-20 dosyaları: `TwiBot-20-Format22.zip` (2,35 GB, TwiBot-22 şemasında → tek okuyucu iki veri setine), `Twibot-20.zip` (1,68 GB, orijinal), `data.zip` (1,99 GB) ve `Twibot20_processed_data.zip` (1,09 GB) — son ikisinde ⦸ simgesi (kopya/indirme kısıtı olabilir).

### TwiBot-22 ✅
- **Erişim (başvuru öncesi bilgi):** Doğrudan indirme yok. README: *"Please apply for access by contacting shangbin at cs.washington.edu"*. Başvuruda kurumsal e-posta, kurum, danışman ve kullanım amacı belirtilmeli. Onaydan sonra Google Drive klasörü paylaşılıyor. Soru için GitHub issue tercih ediliyor; ikinci iletişim: Zhaoxuan Tan.
- **Dosyalar** ✅ (Drive, 2026-10-24): `tweet_0..8.json`, `user.json`, `list.json`, `hashtag.json`, `label.csv`, `split.csv`, `edge.csv`, `readme.md`.
- **Şema** ✅ (readme.md):
  - `tweet_i.json`, `user.json`, `list.json`, `hashtag.json`: alanlar Twitter API'den dönenle birebir aynı.
  - `label.csv`: `id`, `label` ∈ {`human`, `bot`}. `split.csv`: `id`, `split` ∈ {`train`, `valid`, `test`}.
  - `edge.csv`: `source_id`, `target_id`, ilişki tipi. 14 tip: pinned, following, own, post, followers, membership, retweeted, like, followed, quoted, discuss, replied, mentioned, contain.
  - Biçim ✅ (dosya başlarından, 2026-10-24):
    - **JSON dosyalarının hepsi tek satırlık tek bir dizi** (`[{...}, {...}]`, ilk 2 MB'ta satır sonu yok) → satır satır okunamaz, `ijson.items(f, "item")` ile akış.
    - **`edge.csv` sütun sırası readme'den farklı:** `source_id,relation,target_id`.
    - **ID önekleri:** kullanıcı `u…`, tweet `t…`, liste `l…`, hashtag `h0, h1, …` (sıra numarası). `label.csv`/`split.csv` `u…` kullanır.
    - **Önek tutarsızlığı:** varlık kendi `id`'sinde önekli (`"id": "t1497…"`, `"id": "u1217…"`), ama içerideki referanslar **öneksiz tamsayı**: tweet `author_id`, `in_reply_to_user_id`, `entities.user_mentions[].id`, liste `owner_id`. Birleştirmede `"u" + str(author_id)` gerekir.
    - Tweet alanları API v2 + v1.1 karışık: `author_id`, `conversation_id`, `public_metrics`, `referenced_tweets`, `lang`, `possibly_sensitive`, `source`; `entities` v1.1 biçiminde (`user_mentions`, `urls[].expanded_url`, `media`) → URL/OSINT için `expanded_url` hazır.
    - Kullanıcı: `created_at`, `description`, `entities`, `location`, `name`, `username`, `pinned_tweet_id`, `profile_image_url`, `protected`, `public_metrics`, `verified`, `withheld`.
  - Tam dosyadan ✅ (Parquet dönüşümü, 2026-10-26):
    - `split` değerleri readme'deki gibi `valid` değil **`val`**; ilişki adı `replied` değil **`replied_to`**.
    - Etiket: 139.943 bot (%14,0) / 860.057 insan. Split 700 bin / 200 bin / 100 bin; **bot oranı split'e göre çok farklı:** train %7,8 · val %28,0 · test %29,4 → eşik/sınıf ağırlığı val'de ayarlanmalı, train dağılımına güvenilmemeli.
    - Kenar sayıları: post 88.217.457 · discuss 66.000.633 · mentioned 4.759.388 · following 2.626.979 · contain 1.998.788 · retweeted 1.580.643 · followers 1.116.655 · replied_to 1.114.980 · membership 1.022.587 · like 595.794 · followed 493.556 · pinned 347.131 · quoted 289.476 · own 21.870 (= liste sayısı).
  - Hâlâ açık ⚠️: her ilişkinin kaynak/hedef varlık tipi (tam `edge.csv` taraması → EDA). Readme `edge.csv` için var olmayan `node.json`'a atıf yapıyor (eski tek dosya düzeni).
- **Ölçek** ✅ (NeurIPS ek materyali): 1.000.000 kullanıcı, 88.217.457 tweet, 170.185.937 ilişki, 14 ilişki tipi.
- **Boyut** ✅ (Drive): toplam ≈ 105 GB. `tweet_0..8.json` ≈ 97 GB (her biri 9,3–11,7 GB), `edge.csv` 6,19 GB, `user.json` 746 MB, `hashtag.json` 255 MB, `label.csv` 20,6 MB, `split.csv` 19,5 MB, `list.json` 4,7 MB. Kaynakta `edge.csv` 10.04.2025, `tweet_0.json` 27.01.2025'te güncellenmiş → sürüm MANIFEST'te kayıtlı. Önce tweet'siz çekirdek (~7 GB); tweet'ler Colab diskine tek tek kopyalanıp işlenir.
- **Lisans** ⚠️: CC BY-NC-ND 4.0 (ikincil kaynak; readme lisans belirtmiyor → GitHub LICENSE/makaleden doğrula). Ticari olmayan kullanım + atıf. **Ekip içi paylaşım: onay e-postasında izin verildi ✅.**
- **Başvuru:** 22.10.2026 gönderildi, 23.10.2026 onaylandı.
- **Kaynak:** https://github.com/LuoUndergradXJTU/TwiBot-22

### TwiBot-20 ✅
- **Rol:** TwiBot-22'nin küçük kardeşi. Grafik/GNN kodu önce burada geliştirilir ve hata ayıklanır, sonra TwiBot-22'de çalıştırılır. Yayımlanmış sonuçlarla (BotRGCN vb.) karşılaştırma.
- **Ölçek** ✅ (Parquet dönüşümü, 2026-10-29): 229.580 kullanıcı; etiketli 11.826 (train 8.278 · val 2.365 · test 1.183), kalan 217.754 `support` split'inde etiketsiz komşu (yalnız grafik için). Bot oranı dengeli: train %56 · val %55 · test %54 (TwiBot-22'nin tersine).
- **Kenarlar** ✅: 33.716.171 / 3 tip — post 33.488.192 · `friend` 117.110 (takip ettikleri) · `follow` 110.869 (takipçileri). Adlar TwiBot-22'den farklı (`following`/`followers`) → grafikte eşlenmeli.
- **Dosyalar** ✅: Format22 zip'inde `user.json` yok; kullanıcılar tweet'lerle birlikte `node.json`'da (5,77 GB). `created_at` Twitter v1.1 biçiminde (`Tue Apr 21 01:24:56 +0000 2009 `, sonda boşluk); 96 kullanıcıda yok. `user_info.pt` (yazarların hazır tensörü) kullanılmıyor.
- **Boyut** ✅: zip 2,35 GB; Parquet çekirdeği 0,21 GB (`İŞLENMİŞ/twibot20/`).
- **Kurallar:** TwiBot-20 ile TwiBot-22 birleştirilmez (farklı dönem ve etiketleme); her biri kendi split'iyle değerlendirilir. Çapraz deney (20'de eğit → 22'de test) yapılırsa önce kullanıcı ID çakışması kontrol edilir (sızıntı).
- **Kaynak:** https://github.com/BunsenFeng/TwiBot-20

### Cresci-2017 ✅
- **Rol** (karar 10, 2026-11-04): dış test seti + literatür karşılaştırması; Cresci'de eğitim yok. Gerekçe: [Cresci EDA raporu](cresci-eda-raporu.md) (etiket toplama izlerinden okunabiliyor).
- **Erişim:** Botometer Bot Repository (`cresci-2017.csv.zip`, 466 MB). Koşul ✅: *"provided for academic research only"* ve Twitter içeriği Developer Agreement'ın "Content redistribution" bölümüne tabi. ⚠️ Bu kopyada `genuine_accounts/tweets.csv` yarıda kesik (2,84 M tweet; genuine'ın %31'i tweet'li) → kullanılmıyor.
- **Tam sürüm** ✅ (2026-11-02): yazara (Stefano Cresci, CNR-IIT) e-posta → cevapta http://mib.projects.iit.cnr.it/dataset.html (şifreli paylaşım; şifre Faruk'un e-postasında, repoya yazılmaz). `datasets_full.csv.zip` 877 MB; yalnız genuine tweet dosyası farklı (8.377.522 tweet, genuine'ın %97,7'si tweet'li), dosya MySQL dökümü (başlıksız). Ayrıntı: [plan](plans/2026-11-02-cresci-tam-veri.md).
- **Kullanım şartları** (MIB sayfası): bulgularda ilgili makaleye atıf (Cresci ve ark. 2017, WWW '17 Companion, doi 10.1145/3041021.3055135); **veri yeniden dağıtılamaz** → ham zip yalnız Faruk'ta, ekiple yalnız işlenmiş Parquet (`İŞLENMİŞ/cresci17/`) paylaşılır (Faruk kararı 2026-11-02).
- **Ölçek** ✅: 14.368 hesap — genuine 3.474 / 8,38 M tweet; social spambots #1–#3: 991 / 3.457 / 464; traditional spambots #1–#4: 1.000 / 100 / 403 / 1.128; fake followers 3.351.
- **Eksik** ⚠️ (MIB sayfasıyla karşılaştırma, 2026-11-05): traditional #2–#4'ün tweet'leri zip'te yok (sayfada 74.957 / 5.794.931 / 133.311); traditional #3 sayfada 433 hesap, zip'te 403. Ayrıntı: veri sözlüğü §8.
- **Grafik:** Takip (follow) kenarı beklenmiyor; retweet/yanıt ilişkisi tweet alanlarından çıkarılacak. Proje formundaki "takip etkileşimlerini içerir" ifadesi indirmeden sonra doğrulanıp gerekirse düzeltilecek.
- **Yedekler:** Cresci-2015, MGTAB.

### Cresci-2015 (kapsam dışı, karar 17)
- **Kaynak:** Cresci ve ark. 2015, "Fame for sale: efficient detection of fake Twitter followers" (Decision Support Systems 80). MIB sayfasında "Second dataset", SQL ve CSV sürümü; Cresci-17 ile **aynı şartlar** (atıf + yeniden dağıtılamaz) ✅ (sayfa, 2026-11-05).
- **Gruplar:** TFP ve E13 %100 insan; INT, FSF, TWT %100 sahte takipçi (sayfa). Hesap sayıları makaleye göre TFP 469 · E13 1.481 · INT 1.337 · FSF 1.169 · TWT 845 (toplam 5.301) ⚠️ indirince doğrulanacak.
- **Cresci-17 ile örtüşme** ⚠️: INT + FSF + TWT = 3.351 = Cresci-17 `fake_followers` → bot tarafı büyük olasılıkla zaten elimizde; yeni olan ~1.950 insan hesabı (E13 İtalyan seçim etiketinden). ID eşleşmesiyle doğrulanacak.
- **Grafik:** Cresci ailesinde takipçi/takip kenarı olan tek set. TwiBot-22 karşılaştırma tablosunda GNN'ler yalnız Cresci-15, TwiBot-20 ve TwiBot-22'de çalıştırılmış; Cresci-15'te F1 doymuş (GCN 97,2 · GAT 97,6 · BotRGCN 97,3) → modelleri birbirinden ayırmıyor.
- TwiBot-22 deposu bu setin 4 dosyalı (split'li) işlenmiş kopyasını Drive'da veriyor, ama her setin lisansına uyulmasını şart koşuyor; kullanılırsa kaynak MIB olmalı.

## 3. Reddit

### Hedef subreddit'ler (öneri)
- **Kripto:** r/CryptoCurrency, r/Bitcoin, r/CryptoMarkets, r/SatoshiStreetBets (pump/scam yoğun)
- **Borsa/finans:** r/wallstreetbets, r/stocks, r/investing, r/pennystocks (pump & dump yoğun)
- **Pilot (Adım 5):** r/CryptoCurrency + r/SatoshiStreetBets + r/pennystocks, 1 ay — büyük + dolandırıcılık yoğun karışım.
- **Toplanan (2026-11-15):** r/CryptoCurrency, r/Bitcoin, r/CryptoMarkets, r/CryptoMoonShots, r/stocks, r/pennystocks, r/ethereum, r/defi; Nisan–Kasım 2026; aylık yenileme sona erdi (karar 16). Son ikisi ölçümle eklendi (`docs/kararlar.md` madde 12).

### Arctic Shift (tarihsel) ✅
- Pushshift'in topluluk halefi. Repo: https://github.com/ArthurHeitmann/arctic_shift
- **Aylık dump'lar:** Academic Torrents üzerinde, 2023-04 → 2026-09 arası her ay ayrı torrent (`.zst`); tüm Reddit'i kapsar, ayı filtrelemek gerekir. Kümülatif paket (2005-06 → 2025-12) ~3,8 TB — **indirilmeyecek**.
- **Subreddit/kullanıcı bazlı indirme:** Download tool (https://arctic-shift.photon-reddit.com/download-tool) ve sınırlı API — pilot için tercih edilen yol.
- Uptime garantisi yok; dosyalar sıkıştırılmış halde (`.zst`) akışla işlenmeli, açılmamalı.

### Reddit Data API (canlı) ⏳ ⚠️
- Resmî wiki sayfası doğrudan okunamadı (403); bilgiler ikincil kaynaklardan:
  - Ticari olmayan / akademik kullanım ücretsiz.
  - Hız sınırı: OAuth istemcisi başına ~100 istek/dk (10 dk ortalaması). Bir kaynak 60/dk diyor — uygulama onaylanınca konsoldan teyit.
  - Yeni uygulamalar manuel onaydan geçiyor, 2–4 hafta.
  - Ticari kullanım / limit üstü araştırma ayrı sözleşme gerektiriyor.
- Kütüphane: PRAW.

### SNAP soc-RedditHyperlinks ✅
- Subreddit → subreddit bağlantı ağı. 55.863 düğüm, 858.490 yönlü kenar, Ocak 2014 – Nisan 2017.
- Dosyalar: `soc-redditHyperlinks-body.tsv` (~319 MB), `soc-redditHyperlinks-title.tsv` (~369 MB).
- Sütunlar (dosyadaki adlar): SOURCE_SUBREDDIT, TARGET_SUBREDDIT, POST_ID, TIMESTAMP, LINK_SENTIMENT (−1 olumsuz / +1 nötr-olumlu), PROPERTIES (86 metin özelliği). İndirildi: 2026-10-22.
- Kullanıcı düzeyinde değil, bot etiketi yok → yalnız Louvain/modülerlik benchmark'ı ve kripto/finans subreddit'lerinin komşuluk haritası.
- Atıf: Kumar, Hamilton, Leskovec, Jurafsky (2018), "Community Interaction and Conflict on the Web", WWW.

### Bot etiketleri (zayıf etiket) ⚠️
- Hazır, yaygın kabul görmüş Reddit bot veri seti yok. Asıl başarı metrikleri X verisinde (TwiBot-22, TwiBot-20, Cresci-17) ölçülecek; Reddit'te iddia "bot" değil **"şüpheli / koordineli hesap"**.
- **Eski kaynaklar 2026 verisine uymuyor:** r/BotDefense Temmuz 2023'te API değişiklikleri nedeniyle kapandı (ban listesi 144.926 hesap, 2023'e kadar); Reddit 2017 şeffaflık raporu 2015–2017 propaganda hesapları. En fazla yan kontrol olarak kullanılabilir.
- **Zayıf etiket = bağımsız sinyaller**, en az ikisi uyuşan hesap "şüpheli":
  | Sinyal | Gösterdiği | Kaynak |
  |---|---|---|
  | Kripto oltalama alan adına / OSINT arşivindeki URL'ye link vermiş | Dolandırıcılık | MetaMask `eth-phishing-detect` + `url_archive.sqlite` (+ kısaltıcı açma); OSINT eşleşmesi pratikte 0 (§5) |
  | Genç hesap + yüksek gönderi hızı | Toplu açılmış hesap | `src/reddit_author_age.py` |
  | Çok hesapta neredeyse aynı metin | Kopyala-yapıştır kampanyası | Ham veri |
  | Kısa Δt içinde aynı linki paylaşan grup | Koordinasyon | Co-URL (`src/graph/`) |
  | Kendini bot olarak tanıtan ("I am a bot", AutoModerator) | Zararsız bilinen bot | Kontrol grubu |
- **Altın set:** ekipçe ~300 hesap elle etiketlenir (100 yüksek skor, 100 orta, 100 rastgele), yazılı kılavuz, hesap başına 2 kişi, Cohen's kappa; Reddit sonuçları precision@k ile raporlanır.
- **Döngüsellik kuralı:** etiketi üreten sinyal modele özellik olarak verilmez (ör. etiket OSINT eşleşmesiyse model URL bilgisini görmez).
- Askıya alınma/silinme sinyali güçlü olurdu; Reddit API reddedildiği için erişim yolu doğrulanacak.
- Ekip onayı 2026-10-25, danışman onayı 2026-10-28 (`docs/kararlar.md`). Elle etiketleme o hafta görevli üyede.
- **Uygulama (2026-11-19):** `reddit_temiz/zayif_etiket.parquet` (veri sözlüğü §7.8, [plan](plans/2026-11-19-zayif-etiket.md)). Nisan–Ekim: 91 şüpheli (skor ≥ 2), 1.032 tek sinyalli.

## 4. X API Canlı Veri — Maliyet Hesabı ✅

### Resmî fiyatlar (docs.x.com, 2026-10-22 itibarıyla)
| Kalem | Fiyat |
|---|---|
| Post okuma | 0,005 $ / dönen post |
| Kullanıcı okuma | 0,010 $ / dönen kullanıcı |
| Takipçi / takip edilen okuma | 0,010 $ / dönen kayıt |
| Like/Mute/Block okuma | 0,001 $ / kayıt |
| Counts: Recent / All | 0,005 $ / 0,010 $ |

- **Model:** Ön ödemeli kredi, abonelik yok, aylık minimum yok. Ücretsiz katman yok.
- **Faturalama:** Yalnızca veri döndüren başarılı istekler ücretlenir. Aynı post aynı UTC gününde tekrar dönerse bir kez ücretlenir; ertesi gün tekrar çekilirse yeniden ücretlenir → **veriyi bir kez çek, sakla**.
- **Aylık tavan:** 3 milyon post okuma (üstü Enterprise).
- **Promosyon:** Kart kaydı + ilk alımdan sonra 20 $ kredi; ilk otomatik yüklemede 50 $'a kadar eşleştirme. Hesaba katılmadı.
- **Belirsizlik:** Genişletilen nesnelerin (`expansions=author_id` ile gelen kullanıcılar) ayrıca ücretlenip ücretlenmediği dokümanda yazmıyor → aşağıdaki hesaplarda **en kötü durum** (ücretlenir) alındı. Full-archive aramanın fiyatı farklı olabilir; kullanmıyoruz.
- **Hız sınırı:** Recent search 450 istek / 15 dk (uygulama), istek başına 100 post → darboğaz değil. Recent search yalnız son 7 günü kapsar.

### Senaryolar (kripto/finans anahtar kelime + cashtag araması)
Varsayım: her 2 posttan 1'i farklı yazar (benzersiz yazar oranı 0,5).

| Senaryo | İçerik | Hesap | Alt sınır | Üst sınır |
|---|---|---|---|---|
| **S1 – Demo** | 5.000 post + yazarları | 5.000×0,005 + 2.500×0,010 | **25 $** | **50 $** |
| **S2 – Pilot analiz** | 20.000 post + yazarlar + 200 şüpheli hesabın son 100 postu | 20.000×0,005 + 10.000×0,010 + 20.000×0,005 | 200 $ | **300 $** |
| **S3 – Takip grafiği** | 200 hesabın ortalama 5.000 takipçisi | 1.000.000×0,010 | **10.000 $** | — |

**Öneri:** S1. Developer Console'da harcama limitini **50 $** olarak ayarla. Grafik analizi TwiBot-22 üzerinde yapılır; X canlı verisi yalnız demo/OSINT URL akışı için kullanılır. S3 bütçe dışı.

**Kaynaklar:** https://docs.x.com/x-api/getting-started/pricing · https://docs.x.com/x-api/fundamentals/post-cap · https://docs.x.com/x-api/fundamentals/rate-limits

## 5. OSINT

| Servis | Ücretsiz limit | Kısıt | Durum |
|---|---|---|---|
| VirusTotal Public API | 4 istek/dk, 500 istek/gün | Ticari ürün/hizmette kullanılamaz; limit aşmak için çoklu hesap yasak | ✅ |
| AbuseIPDB | 1.000 kontrol/gün (webmaster hesabı 3.000) | APIv2 kullanılmalı | ✅ |
| URLhaus (abuse.ch) | CSV/JSON dump (son 30 gün / aktif / 90 gün), 5 dk'da bir üretilir | **Ücretsiz Auth-Key gerekli** (auth.abuse.ch); fair use; ticari kullanım ücretli abonelik isteyebilir; 5 dk'dan sık çekme | ✅ |
| OpenPhish Community | `feed.txt` (yalnız URL listesi), 12 saatte bir güncellenir | Anahtarsız; Terms of Use geçerli | ✅ |
| OpenPhish Academic | Gerçek zamanlı feed + metadata + 30 günlük arşiv, 60 gün erişim (uzatılabilir) | Akademik e-postadan başvuru; kontenjan sınırlı, tek başvuru; yalnız onaylanırsa yanıt | ✅ |
| PhishTank | `online-valid` (CSV/JSON/XML), saatlik güncelleme | Anahtarsız günde birkaç indirme; **2020'den beri yeni kayıt kapalı** (ikincil kaynak) → app key alınamıyor | ✅ / ⚠️ |
| MetaMask `eth-phishing-detect` | `src/config.json`: kripto oltalama alan adı kara listesi (121.602, commit `86642e9`) + beyaz liste (59) + benzer yazım listesi; geçmişi kapsar | GitHub, anahtarsız; lisans **DBAD Public License 1.2** (serbest kullanım, atıf: MetaMask/eth-phishing-detect). Commit `86642e9`'a sabit (2026-11-19), SHA-256 `src/reddit_weak_labels.py`'de. **Artık üç platformda (Reddit, Bluesky, TwiBot-22) `threat_score` kaynağı** ([plan](plans/2026-11-29-metamask-tehdit.md)) | ✅ |

**Zayıf etiket için OSINT beslemeleri işe yaramıyor (ölçüm 2026-11-19, [zayıf etiket planı](plans/2026-11-19-zayif-etiket.md)):** URLhaus / OpenPhish / PhishTank ile Reddit (22–31 Ekim örtüşmesi dahil) birebir eşleşme 0; Bluesky'nin aynı dönemdeki 4,4 M tekil linkinden 9. Beslemeler kripto değil (PhishTank hedefleri Allegro, IRS, Amazon; URLhaus'un %19'u IP) ve yalnız o an açık adresleri veriyor. Kripto dolandırıcılık sinyalinin kaynağı MetaMask listesi (Reddit'te 29 alan adı, 186 yazar).

**Not:** Feed'ler anlık görüntüdür; tarihli dosya adıyla saklanır (`feed_YYYY-AA-GG.txt`). Düzenli çekim: `src/collect_feeds.py` (günde 2 kez, Görev Zamanlayıcı — `src/register_feed_task.ps1`) → `data/interim/url_archive.sqlite` (`urls`: url, source, listed_at, first_seen, last_seen, threat, tags; `runs`: çalıştırma kaydı). Zamanlar UTC. İlk çalıştırma 22.10.2026: URLhaus 35.330, OpenPhish 300, PhishTank 58.519 URL. Toplayıcı yalnız Faruk'un bilgisayarında çalışır (ekipte tek arşiv); her çalıştırmanın sonunda `url_archive.sqlite` ve `vt_domains.sqlite` (VirusTotal önbelleği → kota tasarrufu) tutarlı anlık görüntü olarak Drive'a kopyalanır: `02_Veri/HAM/osint-feeds/` (`.env` → `DRIVE_EXPORT_DIR`, Drive for Desktop).

**Sonuç:** Günlük 500 VirusTotal sorgusu darboğaz. Akış: URL'leri genişlet → domain bazında tekilleştir → önce ücretsiz feed'lerle (URLhaus vb.) eşle → yalnız kalan şüpheli adayları VirusTotal'a gönder → sonuçları önbellekle.

## 6. Depolama Kuralları
- Ortak Drive `raw/` salt-okunur, tek doğru kaynak; `MANIFEST.csv` (dosya, boyut, SHA-256, kaynak, indirme tarihi).
- Yerel çalışma kopyası; `data/processed/` betiklerle yeniden üretilir, Drive'a elle yüklenmez.
- Colab: zip'i Drive'dan Colab yerel diskine kopyala, orada aç. Faruk'un Drive kotası 5 TB; paylaşılan dosyalar kotaya sayılmaz, kopyalar sayılır.
- TwiBot verisi ortak klasörde `02_Veri/HAM/` altında (bkz. §2 Erişim); MANIFEST'i `HAM/MANIFEST.csv` (SHA-256 yerine Drive md5).
- API anahtarları `.env` dosyasında; Drive'a ve git'e girmez.
- Reddit kullanıcı adları işlenmiş veride takma adlaştırılır (KVKK).

## 7. Bluesky (pilot) ✅

Plan: [plans/2026-10-29-bluesky-pilot.md](plans/2026-10-29-bluesky-pilot.md) · Rapor: [bluesky-pilot-raporu.md](bluesky-pilot-raporu.md) · Kod: `src/bluesky_pilot.py`

### Erişim
- **Jetstream v2** (`wss://jetstream.us-east.bsky.network`): AT Protocol firehose'unun JSON hâli; herkese açık, hesap ve anahtar gerekmez. Yalnız `app.bsky.feed.post` commit'leri + hesap olayları dinlendi.
- `cursor=<seq>` ile kopmadan sonra boşluksuz devam; geri sarma penceresi ≥24 saat (72 saatte okunamadı).
- Trafik ~5 GB/gün (filtre sunucuda değil, istemcide). Geri sararken hız gerçek zamanın 3 katıyla sınırlı (ev hattını doldurmasın).
- Profil sayıları: public AppView `app.bsky.actor.getProfiles` (anahtarsız, 25 hesap/istek, 1 istek/sn), yalnız kripto bayraklı yazarlar.
- Toplama penceresi: **2026-10-29 15:20 – 2026-11-05 16:00 UTC**, Faruk'un bilgisayarında Görev Zamanlayıcı ile (görev bitişte devre dışı bırakıldı).

### Saklanan alanlar
- `links` (yalnız linkli gönderiler): `post_key` (DID/rkey'in tuzlu hash'i), `url`, `author` (`b_…`, Reddit'teki tuzla aynı takma kimlik), `posted` (istemci saati), `seen` (Jetstream zamanı), `lang`, `crypto` (bayrak). **Gönderi metni saklanmaz.**
- Yerelde kalanlar: `dids` (yalnız kripto yazarların gerçek DID'i), `profiles` (takma kimlikle profil sayıları), `moderation` (moderasyon işaretli hesaplar), `minutes` (kapsama ölçümü). Veritabanı `data/interim/bluesky.sqlite` (~2,2 GB), git'e ve Drive'a girmez.
- Drive `İŞLENMİŞ/bluesky/url_<başlangıç>_<bitiş>.parquet` (`export`): pencere içindeki `links` satırları + ekipteki link normalizasyonu, **moderasyon işaretli hesapların satırları hariç** (karar 8). Sütunlar: veri sözlüğü §9. Ham veri (SQLite) yalnız yerelde; Colab'da yeniden üretilemez.

### Kurallara uyum
- Silinen gönderi → satırları silindi; `deleted`/`deactivated` hesap → tüm satırları silindi (kullanıcının kendi kararı); moderasyon → yerelde işaret, dışarıda yalnız toplu sayı (karar 8).
- Kimlik: DID ve kullanıcı adı ortak veriye girmez; raporlarda yalnız toplu sayılar, tekil hesap/gönderi örneği yok.
- Bluesky geliştirici yönergeleri (firehose verisinde silmelere uyma, kullanıcıyı yeniden tanımlamama) → yukarıdaki iki madde. Sürekli toplamaya geçilirse aynı kurallar geçerli.
