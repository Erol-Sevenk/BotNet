# Cresci-2017 EDA Raporu (2026-11-02)

Kaynak: `notebooks/08_cresci_eda.ipynb` (planlar: [plans/2026-11-02-cresci-17.md](plans/2026-11-02-cresci-17.md) 2. adım, [plans/2026-11-02-cresci-tam-veri.md](plans/2026-11-02-cresci-tam-veri.md)), Drive `İŞLENMİŞ/cresci17` Parquet'i (yazarın paylaştığı tam veri). Tüm sayılar `İŞLENMİŞ/eda/cresci/cresci_eda_sonuclar.json`'da; grafikler `docs/img/cresci-eda/`.
Yalnız toplu sayılar; ham satır yok. Sayılar yerel çalıştırmadan; Colab çalıştırması (2026-11-03) 4. bölüm dışında bire bir aynı, 7. bölüm (TwiBot çakışması) yalnız Colab'dan.

## Özet: model için 8 sonuç

1. **Toplama tarihi etiketi tek başına veriyor.** Her grup ayrı bir dönemde toplanmış: genuine 2015-05, social spambots 2014-04/06, traditional #1 2010-11, traditional #3–#4 2016-03; fake followers'ta toplama tarihi hiç yok. Yalnız `crawled_at` + `updated` ile derinliği 1 olan ağaç **her görevde %100** doğru. Toplama anına göre hesaplanan **hesap yaşı da bu yüzden kirli** → `crawled_at`, `updated` ve bunlardan türeyen özellikler kullanılmaz.
2. **Eksik değer deseni grubu ele veriyor.** traditional #1'de 13 profil sütunu (`lang`, `default_profile`, renkler…) tamamen boş, social #2'de açıklama / konum / link / saat dilimi %99,6–100 boş, fake followers'ta `crawled_at` yok. Yalnız NULL göstergeleriyle derinlik 3 ağaç: tüm botlar × genuine dengeli doğruluk **0,88**; traditional #1 ve fake followers'ta **1,00**. → NULL göstergeleri özellik yapılmaz; yalnız bütün gruplarda dolu alanlar kullanılır.
3. **`favourites_count` tek başına AUC 0,99.** Genuine'ın yalnız %0,9'unda sıfır, bot gruplarında %36–100 (traditional #4 %100, social #2 %98,8). Davranış farkı da olabilir, toplama farkı da; ayırt edilemiyor. Bu özellik çıkarılınca profil ağacı 0,98 → 0,94.
4. **Sığ ağaç her şeyi ayırıyor (Hays ve ark. 2023 kısayolu doğrulandı).** Yalnız profil özellikleriyle derinlik 1 ağaç (`favourites_count ≤ 4,5`) tüm botlar × genuine'da dengeli doğruluk **0,97**; makalenin "insanların bile ayıramadığı" social spambot'larında derinlik 3 ağaç **0,95–0,995**. Cresci'deki yüksek skorlar bot davranışını değil toplama biçimini ölçüyor olabilir → Cresci sonuçları **üst sınır** olarak, bu tabloyla birlikte raporlanmalı.
5. **İnsanlar ayıramıyor, ağaç ayırıyor.** CrowdFlower etiketleyicileri social #1'i yalnız **%7,8**, social #2'yi **%17,2**, social #3'ü **%51,1** doğru tanımış (traditional %89–94, genuine %84,5) — makalenin bulgusu tekrar üretildi. Aynı hesapları 3 düğümlük ağacın neredeyse kusursuz ayırması, ayrımın içerikten değil toplama izlerinden geldiğini destekliyor (4. ile birlikte okunmalı).
6. **Tweet alanları gruptan gruba farklı doldurulmuş.** `reply_count` yalnız fake followers'ta sıfır dışı (%8,4); traditional #1'de `retweet_count` / `favorite_count` fiilen hep 0; fake followers ve traditional #1'de retweet ID'si yok. Bozuk bayt (U+FFFD) social #2 tweet'lerinin %1,7'sinde, genuine'da %0,002. Kaynak uygulama: social #3'te %91,7 TweetAdder, social #2'de %88,5 Web Client, genuine'da %41,9 iPhone. → Tweet sayaçları ve U+FFFD özellik yapılmaz; kaynak uygulama gerçek sinyal ama veri setine özgü.
7. **Hesaplar arası kenar çok seyrek ve grup içinde.** 14.368 hesapta yanıt 1.923, retweet 2.987, bahsetme 4.482 tekil çift. Bunların %96'sından fazlası aynı etiketli, büyük kısmı **aynı grup** içinde (genuine↔genuine, social #1↔social #1); traditional #2–#4 ve fake followers'ta neredeyse hiç kenar yok. Graf, grup üyeliğini kodlar → Cresci'de GNN anlamlı bir test değil; Co-URL de yok (açık link alanı yok).
8. **TwiBot-22 ile 124 ortak hesap, 20'sinde etiket çelişkisi.** 95'i genuine (TwiBot-22'de 94'ü insan), 29'u Cresci botu; bu 29 botun 19'u TwiBot-22'de **insan** etiketli (traditional #4'te 20'nin 10'u). TwiBot-20 ile 18 ortak hesap, yalnız 2'si etiketli, çelişki yok. → TwiBot-22'de eğitilen model Cresci'de test edilirken ortak hesaplar test kümesinden çıkarılır.

**Karar (ekip toplantısı 2026-11-04, `kararlar.md` 10):** Cresci-17'nin rolü "ana temel model" yerine **"dış test seti + literatür karşılaştırması"**. Model TwiBot-22'de kurulur; Cresci'de yalnız ortak, bütün gruplarda dolu profil özellikleriyle test edilir ve 4. maddedeki kısayol tablosu yanında verilir.

## 1. Gruplar, toplama dönemi, test kümeleri

![Toplama dönemi](img/cresci-eda/1_toplama_donemi.png)

| Grup | Etiket | Hesap | Tweet'li % | Tweet | Hesap başına medyan tweet | Toplama | test_set_1 / 2 |
|---|---|---|---|---|---|---|---|
| genuine | insan | 3.474 | 97,7 | 8.377.522 | 3.175 | 2015-05-01 → 05-02 | 1.000 / 490 |
| social #1 | bot | 991 | 100 | 1.610.034 | 1.387 | 2014-04-19 → 06-09 | 991 / — |
| social #2 | bot | 3.457 | 100 | 428.542 | 106 | 2014-05-01 → 05-05 | — |
| social #3 | bot | 464 | 100 | 1.418.557 | 3.223 | 2014-05-05 | — / 464 |
| traditional #1 | bot | 1.000 | 100 | 145.094 | 16 | 2010-11-07 | — |
| traditional #2 | bot | 100 | 0 | — | — | 2014-05-05 | — |
| traditional #3 | bot | 403 | 0 | — | — | 2016-03-15 | — |
| traditional #4 | bot | 1.128 | 0 | — | — | 2016-03-15 | — |
| fake followers | bot | 3.351 | 95,6 | 196.027 | 23 | **yok** | — |

- Toplam %75,8 bot. Hesap açılışları 2007–2015; tweet'ler 2007-03 → 2015-05 (LLM öncesi).
- `test_set_1` = 1.000 genuine + 991 social #1; `test_set_2` = 490 genuine + 464 social #3. **`test_set_2`'deki 490 genuine'ın hepsi `test_set_1`'de de var.**
- Makaledeki "verified" genuine, Twitter onayı değil (doğrulanmış hesap oranı %0,3); TwiBot'taki `verified` sızıntısı burada yok.

## 2. Eksik değer deseni

![Grup başına NULL oranı](img/cresci-eda/2_bos_kullanici.png)

- traditional #1 farklı bir kaynaktan (Yang ve ark.) ve farklı şemayla gelmiş: 13 sütun %100 boş.
- social #2 profillerinin neredeyse hepsi boş (açıklama, konum, link, saat dilimi, banner).
- `profile_banner_url`: genuine %9 boş, social #1/#3, fake followers %91–98 boş → derinlik 1 eksiklik ağacının ilk bölmesi.
- Tweet tablosunda `possibly_sensitive` %54–100, retweet ID'si %73–100 boş; grup başına değişiyor.

## 3. Profil özellikleri

![Sayaç dağılımları](img/cresci-eda/3_sayisal_dagilim.png)

Medyan (grup başına):

| | genuine | social #1 | social #2 | social #3 | trad. #1 | trad. #2 | trad. #3 | trad. #4 | fake foll. |
|---|---|---|---|---|---|---|---|---|---|
| followers | 341 | 234 | 5 | 825 | 199 | 84 | 43 | 332 | 12 |
| following | 319 | 313 | 39 | 1.596 | 956 | 80 | 56 | 282 | 305 |
| tweet_count | 6.609 | 138 | 56 | 11.648 | 16 | 773 | 6.545 | 31 | 23 |
| favourites (sıfır %) | 1.286 (0,9) | 0 (91,5) | 0 (98,8) | 1 (36,4) | 0 (89,8) | 0 (99,0) | 1 (46,2) | 0 (100) | 0 (89,3) |
| hesap yaşı (gün)* | 1.191 | 872 | 69 | 785 | 427 | 77 | 536 | 2.492 | — |

\* Toplama anına göre; 1. sonuç nedeniyle kirli.

![Tek özellik AUC](img/cresci-eda/3_tek_ozellik_auc.png)

- Tüm botlar × genuine: `favourites_count` 0,99, `tweet_count` 0,93, `banner_var` 0,88, takipçi/takip oranı 0,86.
- Grup bazında `favourites_count` her bot grubunda 0,97–0,995. social #3 ve traditional #3'te `tweet_count` zayıf (0,56–0,59): bu gruplar çok tweet atıyor.

## 4. Kısayol kontrolü (Hays ve ark. 2023, arXiv 2301.07015)

![Derinlik 3 ağaç](img/cresci-eda/4_kisayol_agac.png)

Derinlik 3 karar ağacı, 5 katlı tabakalı çapraz doğrulama, dengeli doğruluk:

| Görev (× genuine) | profil | profil (favori hariç) | toplama tarihi | yalnız eksiklik |
|---|---|---|---|---|
| tüm botlar | 0,98 | 0,94 | 1,00 | 0,88 |
| social #1 | 0,97 | 0,95 | 1,00 | 0,93 |
| social #2 | 0,995 | 0,99 | 1,00 | 0,99 |
| social #3 | 0,955 | 0,93 | 1,00 | 0,93 |
| traditional #1 | 0,99 | 0,99 | 1,00 | 1,00 |
| traditional #2 | 0,99 | 0,99 | 1,00 | 0,96 |
| traditional #3 | 0,955 | 0,91 | 1,00 | 0,78 |
| traditional #4 | 0,998 | 0,99 | 1,00 | 0,87 |
| fake followers | 1,00 | 1,00 | 1,00 | 1,00 |

Colab çalıştırmasında bazı hücreler ±0,005 farklı (ör. social #3 profil 0,96); ağaçta eşit kazançlı bölmelerin sırası sklearn sürümüne göre değişiyor. Sonuçlar değişmiyor.

Derinlik 1'in ilk bölmesi: profilde 8/9 görevde `favourites_count`, fake followers'ta hesap yaşı (tarihi olmadığı için −1); toplamada `updated` (traditional #3'te `crawled_at`); eksiklikte tüm botlar ve social gruplarında `profile_banner_url`, traditional #1'de renk sütunları, #2'de `location`, #3–#4'te `url`, fake followers'ta `crawled_at`.

## 5. Tweet davranışı

| Grup | Retweet % | Yanıt % | Linkli % | Hashtag'li % | Bahsetmeli % | Konumlu % | U+FFFD % | Kaynak uygulama (farklı) |
|---|---|---|---|---|---|---|---|---|
| genuine | 27,0 | 28,2 | 13,3 | 15,2 | 58,2 | 4,13 | 0,002 | 1.557 |
| social #1 | 2,3 | 0,7 | 6,0 | 6,2 | 3,2 | 0,18 | 0 | 333 |
| social #2 | 3,7 | 35,8 | 4,1 | 7,4 | 37,5 | 0,14 | 1,743 | 38 |
| social #3 | 0,7 | 0,5 | 45,4 | 2,4 | 2,5 | 0,15 | 0,133 | 97 |
| traditional #1 | 3,1 | 7,8 | 66,7 | 11,8 | 21,2 | 0,01 | 0 | 179 |
| fake followers | 12,6 | 13,9 | 19,9 | 17,2 | 29,3 | 0,92 | 0,042 | 326 |

![Saat dağılımı](img/cresci-eda/5_saat.png)

- En yaygın kaynak: genuine iPhone %41,9 / Android %19,2 / Web %15,7; social #2 Web Client %88,5; social #3 TweetAdder %91,7; social #1 dağınık (TweetAdder %2,9, siyasi uygulamalar); traditional #1 ve fake followers eski "web" etiketi (%40 / %64).
- Saat: social #1 00–04 UTC arası neredeyse sessiz (İtalya'da gece), social #3 06–12 UTC arası sessiz (ABD'de gece); genuine'ın gece çukuru daha sığ (hesaplar farklı saat dilimlerinden).
- Sayaçlar: bkz. 6. sonuç. `reply_count` fake followers dışında hep 0.

## 6. CrowdFlower

![CrowdFlower isabeti](img/cresci-eda/6_crowdflower.png)

| Grup | Hesap | "bot" dedi % | "insan" dedi % | Karar yok % | Doğru % | Ort. güven |
|---|---|---|---|---|---|---|
| genuine | 1.500 | 7,3 | 84,5 | 8,2 | 84,5 | 0,90 |
| social #1 | 499 | 7,8 | 92,0 | 0,2 | 7,8 | 0,88 |
| social #2 | 500 | 17,2 | 82,8 | 0 | 17,2 | 0,82 |
| social #3 | 395 | 51,1 | 48,1 | 0,8 | 51,1 | 0,78 |
| traditional #3 | 403 | 93,8 | 6,0 | 0,2 | 93,8 | 0,86 |
| traditional #4 | 1.128 | 89,3 | 9,5 | 1,2 | 89,3 | 0,83 |

Hesap başına 3 güvenilir cevap; CrowdFlower'ın `ground_truth_class`'ı bizim etiketle her hesapta aynı.

## 7. TwiBot-20 / TwiBot-22 ile çakışma

Aynı Twitter ID'si (`u…`) iki veri setinde de varsa, birinde eğitip ötekinde test etmek sızıntı yaratır. Colab çalıştırması (2026-11-03); `twibot_*` sütunları TwiBot'taki etiket.

**TwiBot-22** (124 ortak hesap, Cresci'nin %0,9'u):

| Cresci grubu | Ortak hesap | TwiBot-22 bot | TwiBot-22 insan | Etiket çelişkisi |
|---|---|---|---|---|
| genuine | 95 | 1 | 94 | 1 |
| social #1 | 4 | 0 | 4 | 4 |
| social #3 | 1 | 0 | 1 | 1 |
| traditional #1 | 1 | 0 | 1 | 1 |
| traditional #3 | 2 | 0 | 2 | 2 |
| traditional #4 | 20 | 10 | 10 | 10 |
| fake followers | 1 | 0 | 1 | 1 |
| **toplam** | **124** | **11** | **113** | **20** |

**TwiBot-20** (18 ortak hesap): genuine 14, social #2, social #3, traditional #3, fake followers birer. Yalnız 2'si etiketli (genuine 1 → insan, traditional #3 1 → bot), çelişki yok; geri kalanı TwiBot-20'nin etiketsiz destek hesapları.

- Ortak hesap az; sızıntı etkisi küçük ama sıfır değil → **Cresci dış test kümesinden TwiBot-20/22 ile ortak hesaplar çıkarılır** (en fazla 142; iki TwiBot'ta birden olanlar bir kez sayılır). Temizlik planında kesin sayı verilecek.
- Cresci botlarının 19 / 29'u TwiBot-22'de insan etiketli. Olası nedenler: 2014–2016 ile 2020–2022 arasında hesabın el değiştirmesi / davranış değişmesi, ya da TwiBot-22 etiketlerinin hatası (TwiBot-22 etiketleri kısmen otomatik). Hangisi olduğu bu veriyle ayırt edilemiyor; iki veri setinin "bot" tanımının aynı olmadığına bir işaret.
- Genuine hesaplar tutarlı (95'in 94'ü TwiBot-22'de de insan).

## 8. Kenar potansiyeli

| Kenar | Kenar | Tekil çift | Kaynak hesap | Hedef hesap |
|---|---|---|---|---|
| yanıt (`in_reply_to_user_id`) | 15.183 | 1.923 | 1.341 | 998 |
| retweet (`RT @…`) | 8.132 | 2.987 | 1.343 | 779 |
| bahsetme (`@…`) | 26.732 | 4.482 | 2.053 | 1.345 |

En az bir bahsetme kenarı olan hesap: genuine %40,2, social #1 %65,1, social #2 %11,9, social #3 %18,1, traditional #1 %3,5, diğerleri ≤ %0,5.

Homofili (gözlenen / beklenen, tekil çift): bot→bot 1,82–2,31, insan→insan 1,68–2,07, karşı etiket 0,00–0,12. En büyük çiftler grup içi: bahsetme genuine↔genuine 2.022, social #1↔social #1 1.882; retweet social #1↔social #1 1.424. Gruplar arası tek kayda değer akış genuine → traditional #3 (110 bahsetme, 96 retweet çifti).

## Sonraki adım

✅ Temizlik / dış test katmanı yapıldı (2026-11-19): `İŞLENMİŞ/cresci17_temiz/`, [plan](plans/2026-11-19-cresci-temizlik.md), veri sözlüğü §8.7. Ortak özellik kümesi (ana / kısayol riskli), TwiBot ile ortak 134 hesap çıkarıldı (14.234 dış test), kısayol tablosu `kontrol.json`'da: toplama alanları ve `favourites_count` olmadan da derinlik 3 ağaç tüm botlarda 0,91.
