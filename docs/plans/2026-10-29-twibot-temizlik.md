# Plan — TwiBot Temizlik Katmanı (2026-10-29)

**Durum:** Onaylandı (2026-10-29). Gerekçe: [../twibot-eda-raporu.md](../twibot-eda-raporu.md). Sonraki: veri sözlüğü (`docs/veri-sozlugu.md`) bu tabloları anlatır.

## Amaç
Erol'a teslim edilecek tabloları tek ve temiz biçime getirmek. Yalnız veri düzeyinde, herkes için aynı sonucu veren düzeltmeler; modele özgü dönüşümler (ölçekleme, log, sınıf dengesi, yeni split) model aşamasında.

## Yer
`src/twibot_clean.py` + `notebooks/03_twibot_temizlik.ipynb` (Colab). Girdi `İŞLENMİŞ/twibot22`, `twibot20` (dokunulmaz) → çıktı:
```
İŞLENMİŞ/
  twibot22_temiz/  user.parquet · user_features.parquet · label.parquet · edge/relation=…/ · (list, hashtag kopya) · kontrol.json
  twibot20_temiz/  (aynı)
  twibot_ortak_hesap.parquet
```

## 1. `user.parquet` — tür ve değer düzeltmeleri
- `verified`, `protected` → BOOLEAN (TwiBot-20 `"True "` metni dahil).
- Metin alanları: sondaki boşluk kırpılır; `''`, `'None'`, `'null'` → NULL.
- `created_at`: 2006'dan önceki tarihler (1970 vb.) → NULL; bunlar ve zaten boş olanlar `tarih_gecersiz` bayrağıyla işaretlenir.
- Yalnız NULL içeren sütunlar atılır (`withheld`; TwiBot-20'de `pinned_tweet_id`); atılanlar `kontrol.json`'a yazılır.
- Sayısal alanlar ve NULL'lar olduğu gibi (doldurma yok); TwiBot-20 `support` hesapları kalır.

## 2. `user_features.parquet` — türetilmiş özellikler (id + özellikler)
`takipci_takip_orani`, `hesap_yasi_gun` (referans: veri setindeki en yeni açılış tarihi, `kontrol.json`'da), `acilis_yili`, `aciklama_var`, `konum_var`, `link_var`, `varsayilan_resim`, `kullanici_adi_uzunluk`, `kullanici_adi_rakam_orani`, `ad_uzunluk`, `takip_siniri` (takip sayısı 5.000 sınırında; aralığın doğruluğu `kontrol.json`'daki 4.900–5.100 histogramıyla kontrol edilir).
Etiket ve split bu tabloya girmez (`label.parquet` ile id üzerinden birleştirilir).

## 3. `edge/` — bütünlük kontrolü ve temizlik (ilişki tipi başına, `kontrol.json`)
- Birebir tekrarlayan kenar → atılır.
- Öz döngü (kaynak = hedef) → atılır.
- Düğüm tablosunda olmayan uç (kullanıcı/liste/hashtag; tweet'ler henüz yok) → atılmaz, sayılır.
- `following(a,b)` ↔ `followers(b,a)` aynı çift mi (TwiBot-20: `friend`/`follow`) → sayılır, birleştirilmez; anlamı sözlükte.

## 4. `twibot_ortak_hesap.parquet`
29.806 ortak hesap: iki setteki etiket ve split, `etiket_celisik`, `twibot22_degerlendirme` (TwiBot-22 val/test'te mi).

## Güvenlik
`.tmp` → ad değiştirme; hedef varsa atlanır. Not defteri Colab yerel diskinde çalışır, Drive'a kopyalar; Drive bağlı mı kontrol edilir; ayırma ayrı son hücrede.

## Test
Yerelde sahte veri: tekrarlayan kenar, öz döngü, kopuk uç, 1970 tarihi, `"True "`, `'None'`, tamamen boş sütun → beklenen sayılarla karşılaştırma.

## Süre ve yer
Colab'da tahminen 10–15 dk; Drive'da +~5 GB.

## Kapsam dışı
Tweet'ler (yükleme planı 7. adım), ölçekleme/log, sınıf dengesi, yeni split.

## İlerleme
- ✅ 2026-10-29 `src/twibot_clean.py` + `notebooks/03_twibot_temizlik.ipynb` yazıldı. Sahte veriyle (bilinen 2 öz döngü, 5 eklenmiş tekrar, 4 kopuk uç, 3 adet 1970 tarihi, `"True "`, `'None '`, boşluklu metinler) tüm sayılar beklenenle tuttu; yeniden çalıştırmada hedefler atlanıyor.
- ✅ 2026-10-29 Colab'da gerçek çalıştırma; Drive `İŞLENMİŞ/twibot22_temiz`, `twibot20_temiz`, `twibot_ortak_hesap.parquet`. `kontrol.json` sonuçları:
  - **Kenarlar temiz:** iki sette de 17 ilişki tipinin hiçbirinde tekrar, öz döngü, kopuk uç (kullanıcı/liste/hashtag) yok; kenar sayıları değişmedi.
  - **user:** TwiBot-22 1.000.000 satır, atılan sütun yok (`withheld`'de az sayıda dolu değer var); NULL yapılan: description 124.247, url 483.077, location 198, name 92, profile_image_url 69, created_at 2 (1970). TwiBot-20 229.580 satır, atılan `pinned_tweet_id`, `withheld`; NULL yapılan: url 137.948, location 77.626, description 41.756, name 41, profile_image_url 21; `tarih_gecersiz` 96.
  - **Referans tarih** (en yeni açılış): TwiBot-22 2022-03-14, TwiBot-20 2020-09-05.
  - **Takip sınırı:** histogram tepesi 4.990–5.009 (TwiBot-22 4.967 + 5.449, sonraki kova 213) → 4.990–5.010 bandı doğru. TwiBot-22 10.466, TwiBot-20 1.533 hesap.
  - **Takip çifti:** TwiBot-22 `following(x,y) & followers(x,y)` 410.823, `following(x,y) & followers(y,x)` 31.731; TwiBot-20 `friend(x,y) & follow(x,y)` 1.208, ters yön 502. Hangisinin "aynı bilgi", hangisinin "karşılıklı takip" olduğu ilişki yönüne bağlı; TwiBot-22 belgelerinde yön tablosu yalnız resim → veri sözlüğünde makaleden doğrulanacak.
