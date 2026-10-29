# TwiBot EDA Raporu (2026-10-29)

Kaynak: `notebooks/02_twibot_eda.ipynb` (plan: [plans/2026-10-29-twibot-eda.md](plans/2026-10-29-twibot-eda.md)), Drive `İŞLENMİŞ/twibot22`, `İŞLENMİŞ/twibot20` Parquet'leri. Tüm sayılar `İŞLENMİŞ/eda/twibot_eda_sonuclar.json`'da; grafikler `docs/img/twibot-eda/`.
Yalnız toplu sayılar; ham satır yok.

## Özet: model ve graf için 6 sonuç

1. **TwiBot-22 split'leri aynı dağılımdan değil.** Bot oranı train'de %7,8, val'de %28,0, test'te %29,4; takip kenarı olmayan bot oranı train'de %23,5, test'te %65,4. Eşik ve kalibrasyon train'e göre ayarlanırsa test'te kayar → eşiği **val** üzerinde seç, metrik olarak F1'in yanında PR-AUC raporla.
2. **Takip grafiği seyrek.** TwiBot-22'de 1 M kullanıcıya 3,74 M takip kenarı; medyan takip derecesi 0–1, etiketli kullanıcıların %23–65'i takip kenarsız. GNN bu kullanıcılar için yalnız kendi özelliklerine dayanır.
3. **Homofili zayıf.** Bot→bot takip kenarı beklenenin yalnız 1,35–1,55 katı (TwiBot-22), 1,05–1,18 katı (TwiBot-20); diğer kombinasyonlar ≈ 1. Takip ilişkisi tek başına güçlü bir bot sinyali değil → projenin asıl kenarları (Co-URL, eş zamanlı paylaşım) bu boşluğu doldurmak için gerekli.
4. **TwiBot-20'de derece bilgi taşımaz.** Her etiketli kullanıcının ~21 komşusu var (veri setinin toplama biçimi); takip kenarlarının %92,6'sının en az bir ucu etiketsiz `support` hesap. Derece özelliği TwiBot-20'de kullanılmamalı.
5. **`verified` sızıntıya yakın.** İki veri setinde de doğrulanmış bot yok (TwiBot-20 insanların %56,6'sı, TwiBot-22 %11,1'i doğrulanmış). TwiBot-20'de en güçlü tek özellik bu (AUC 0,78). Etiketleme sürecinin yan ürünü olabilir; Reddit ve Bluesky'da karşılığı yok → **çapraz platform modelinde kullanılmaz**, TwiBot içi modelde ayrı raporlanır.
6. **İki veri setinin etiketleri çelişiyor.** Ortak 29.806 hesaptan 2.960'ı ikisinde de etiketli; TwiBot-20'de bot olan 688 hesabın **653'ü (%95) TwiBot-22'de insan**. İki veri seti birleştirilip tek eğitim seti yapılmaz; ortak hesaplar birinden çıkarılır.

## 1. Etiket ve split

![Split başına bot oranı](img/twibot-eda/1_split_bot_orani.png)

| | train | val | test | support |
|---|---|---|---|---|
| TwiBot-22 hesap (bot %) | 700.000 (%7,8) | 200.000 (%28,0) | 100.000 (%29,4) | — |
| TwiBot-20 hesap (bot %) | 8.278 (%56,1) | 2.365 (%55,1) | 1.183 (%54,1) | 217.754 (etiketsiz) |

- TwiBot-22 toplamda %14 bot, dengesiz; TwiBot-20 dengeli ama küçük.
- TwiBot-20 `support` hesapları yalnız graf bağlamı için (komşu); etiket yok.

## 2. Eksik değerler (etiketli hesaplar, % boş — NULL, `''`, sayıda 0)

| Sütun | TwiBot-22 insan | TwiBot-22 bot | TwiBot-20 insan | TwiBot-20 bot |
|---|---|---|---|---|
| description | 7,8 | 40,6 | 9,4 | 15,7 |
| location | 25,9 | 49,4 | 27,6 | 30,4 |
| url | 44,9 | 69,1 | 39,3 | 60,4 |
| listed_count = 0 | 20,2 | 51,7 | 17,7 | 31,6 |
| followers_count = 0 | 1,1 | 5,4 | 0,8 | 1,0 |
| tweet_count = 0 | 1,8 | 8,9 | 1,0 | 0,5 |
| pinned_tweet_id | 57,8 | 80,6 | 100 | 100 |
| entities | 33,0 | 60,9 | 0 | 0 |
| withheld | 100 | 100 | 100 | 100 |

- **Boşluk kendisi bir sinyal:** TwiBot-22 botlarında açıklama 5 kat daha sık boş. Eksik değer doldurulmadan önce "var mı" bayrağı olarak tutulmalı.
- `withheld` tabloda %100 görünüyor ama yuvarlama: TwiBot-22'de az sayıda dolu değer var (temizlikte atılmadı); TwiBot-20'de tamamen boş → atıldı. TwiBot-20'de `pinned_tweet_id` hep boş (atıldı), `entities` hep dolu: dönüşüm biçimi farkı, karşılaştırmada kullanılmaz.
- TwiBot-20 metin alanları sonda boşluklu ve bayraklar metin (`"True "`): analizde kırpılarak okundu.

## 3. Kullanıcı özellikleri: bot × insan

![TwiBot-22 sayısal dağılımlar](img/twibot-eda/3_twibot22_sayisal_dagilim.png)

**Medyanlar**

| | TwiBot-22 insan | TwiBot-22 bot | TwiBot-20 insan | TwiBot-20 bot |
|---|---|---|---|---|
| takipçi | 1.294 | 79 | 27.322 | 724 |
| takip | 749 | 202 | 614 | 839 |
| tweet | 4.340 | 237 | 6.577 | 1.971 |
| liste | 14 | 0 | 212 | 4 |
| takipçi / takip | 1,16 | 0,34 | 21,0 | 0,76 |
| hesap yaşı (gün) | 3.074 | 1.680 | 3.385 | 2.436 |

**İkili özellikler (%)**

| | TwiBot-22 insan | TwiBot-22 bot | TwiBot-20 insan | TwiBot-20 bot |
|---|---|---|---|---|
| doğrulanmış | 11,1 | 0,0 | 56,6 | 0,0 |
| korumalı | 2,2 | 8,0 | 0,0 | 0,0 |
| açıklama var | 92,2 | 59,4 | 90,6 | 84,3 |
| konum var | 74,1 | 50,6 | 72,4 | 69,6 |
| link var | 55,1 | 30,9 | 60,7 | 39,6 |
| varsayılan profil resmi | 1,7 | 13,0 | 1,2 | 3,6 |

- **TwiBot-20 insanları ünlü hesaplar:** medyan 27 bin takipçi, 212 liste, yarısından fazlası doğrulanmış. Sıradan kullanıcıyı temsil etmez; TwiBot-22 daha gerçekçi.
- TwiBot-22 botları her ölçüde "küçük": az takipçi, az tweet, genç hesap; tweet sayısı 0 olan botlarda belirgin bir tepe var.
- Takip sayısında ~5.000 civarında bir yığılma var (log ≈ 3,7): Twitter'ın takip sınırı. Bu sınıra dayanmış hesaplar ayrı bir bayrak olabilir.

![Açılış yılı](img/twibot-eda/3_acilis_yili.png)

- TwiBot-22 botlarının açılışı 2020–2021'de yoğunlaşıyor (bot hesapların %18'i 2021'de açılmış); insanlarda tepe 2009.
- TwiBot-22'de 2 hesabın açılış tarihi 1970 (varsayılan tarih, aslında eksik); temiz katmanda NULL + `tarih_gecersiz`.

**Tek özellik AUC'si (train; 0,5 = bilgi yok)**

![Tek özellik AUC](img/twibot-eda/3_tek_ozellik_auc.png)

- TwiBot-22: takipçi 0,82 · tweet 0,79 · takipçi/takip 0,78 · liste 0,78 · takip 0,69 · hesap yaşı 0,67.
- TwiBot-20: doğrulanmış 0,78 · takipçi/takip 0,75 · takipçi 0,73 · liste 0,73.
- Kullanıcı adı uzunluğu ve rakam oranı zayıf (0,54–0,59). Tek başına hiçbir özellik 0,85'i geçmiyor; birleşik model gerekli.
- Takip sayısının yönü iki sette ters (TwiBot-22'de bot ↓, TwiBot-20'de bot ↑): veri setine özgü, genellenmez.

## 4. Graf yapısı

**İlişki tipleri (TwiBot-22, 170,2 M kenar)**

| İlişki | Kaynak → hedef | Kenar |
|---|---|---|
| post | kullanıcı → tweet | 88.217.457 |
| discuss | tweet → hashtag | 66.000.633 |
| mentioned | tweet → kullanıcı | 4.759.388 |
| following | kullanıcı → kullanıcı | 2.626.979 |
| contain | liste → tweet | 1.998.788 |
| retweeted | tweet → tweet | 1.580.643 |
| followers | kullanıcı → kullanıcı | 1.116.655 |
| replied_to | tweet → tweet | 1.114.980 |
| membership | liste → kullanıcı | 1.022.587 |
| like | kullanıcı → tweet | 595.794 |
| followed | liste → kullanıcı | 493.556 |
| pinned | kullanıcı → tweet | 347.131 |
| quoted | tweet → tweet | 289.476 |
| own | kullanıcı → liste | 21.870 |

TwiBot-20: post 33.488.192 · friend 117.110 · follow 110.869 (kullanıcı → kullanıcı).

- Her ilişkinin kaynak/hedef düğüm tipi tek: ID öneki (u/t/l/h) düğüm tipini kesin belirliyor.
- Kullanıcı–kullanıcı kenarlarının çoğu dolaylı (mention, retweet → tweet üzerinden). Co-URL ve etkileşim kenarları tweet tablosundan türetilecek (yükleme planı 7. adım).

**Takip derecesi (following + followers)**

![Derece CCDF](img/twibot-eda/4_derece_ccdf.png)

| TwiBot-22 | Kenarsız % | Medyan | p90 | En çok |
|---|---|---|---|---|
| train insan / bot | 25,2 / 23,5 | 1 / 1 | 10 / 3 | 2.229 / 1.169 |
| val insan / bot | 37,0 / 47,2 | 1 / 1 | 5 / 3 | 129 / 86 |
| test insan / bot | 44,6 / 65,4 | 1 / 0 | 20 / 11 | 1.727 / 1.358 |

- TwiBot-22'de derece ağır kuyruklu; botların kuyruğu insanlardan kısa.
- TwiBot-20'de her etiketli hesabın medyan ve p90 derecesi 21: veri seti etiketli hesap başına ~20 komşu örneklemiş. Kenarsız hesap %0–0,4.

**Homofili** (iki ucu etiketli takip kenarları; oran = gözlenen / rastgele eşleşmede beklenen)

| | bot→bot | bot→insan | insan→bot | insan→insan |
|---|---|---|---|---|
| TwiBot-22 following | 1,55 | 0,98 | 0,94 | 1,00 |
| TwiBot-22 followers | 1,35 | 0,95 | 0,97 | 1,00 |
| TwiBot-20 follow | 1,05 | 0,88 | 0,92 | 1,19 |
| TwiBot-20 friend | 1,18 | 0,94 | 0,75 | 1,08 |

- TwiBot-22'de tüm takip kenarlarının iki ucu etiketli (3.743.634); TwiBot-20'de yalnız %7,4'ü (16.908 / 227.979).
- Botlar birbirini rastgeleden biraz daha sık takip ediyor, ama etki küçük. Takip grafiği üzerinden komşu etiketi yaymak (label propagation) tek başına zayıf kalır.

## 5. TwiBot-20 ↔ TwiBot-22 kesişimi

- Ortak hesap: **29.806**. Bunların 26.846'sı TwiBot-20'de etiketsiz (`support`).
- İki sette de etiketli 2.960 hesap:

| TwiBot-20 \ TwiBot-22 | insan | bot |
|---|---|---|
| insan | 2.266 | 6 |
| bot | **653** | 35 |

- Uyum %77,7, ama bot sınıfında çöküyor: TwiBot-20 botlarının %95'i TwiBot-22'de insan. Olası nedenler: iki setin farklı etiketleme süreci, 2020–2022 arasında hesapların değişmesi.
- **Sızıntı:** TwiBot-20'nin etiketli hesaplarından 194'ü TwiBot-22'nin val/test split'inde. TwiBot-20'de eğitip TwiBot-22'de test edilirse bu hesaplar çıkarılmalı.

## Kararlar için öneriler

| Öneri | Kime |
|---|---|
| Ana deney TwiBot-22 resmi split'iyle; eşik val'de; PR-AUC + F1 | Erol |
| TwiBot-20 yalnız ikincil karşılaştırma; derece özelliği kullanılmaz | Erol |
| `verified` çapraz platform modelinde kullanılmaz (Reddit/Bluesky karşılığı yok) | Ekip |
| Eksik alanlar "var mı" bayrağı olarak kalır; tamamen boş sütunlar atılır; 1970 tarihleri NULL | ✅ temiz katman ([plan](plans/2026-10-29-twibot-temizlik.md)) |
| İki veri seti birleştirilmez; ortak hesaplar ayrı işaretlenir | Faruk (veri sözlüğü) |

Sonraki adım: veri sözlüğü (`docs/veri-sozlugu.md`), sonra tweet'lerden URL tablosu ve Co-URL kenarları.
