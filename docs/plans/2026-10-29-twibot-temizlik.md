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
- ⏳ Colab'da gerçek çalıştırma (Faruk) → `kontrol.json` sayıları → veri sözlüğü.
