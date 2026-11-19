# Plan — Cresci-17 Temizlik Katmanı (2026-11-19)

**Durum:** Onaylandı (Faruk, 2026-11-19). Gerekçe: [Cresci EDA raporu](../cresci-eda-raporu.md) ("Sonraki adım"), karar 10 (`kararlar.md`). Örnek: [TwiBot temizlik planı](2026-10-29-twibot-temizlik.md).

## Amaç
Karar 10'a göre model TwiBot-22'de eğitilir, Cresci'de yeniden eğitilmeden test edilir. Bunun için Cresci'yi TwiBot temiz katmanıyla aynı biçime getirmek ve dış test kümesini kesinleştirmek.

## Yer
`src/cresci_clean.py` + `notebooks/10_cresci_temizlik.ipynb` (Colab; altın set defteri 11 olur). Girdi `İŞLENMİŞ/cresci17/` (dokunulmaz) + `twibot22_temiz/`, `twibot20_temiz/` `user.parquet` (yalnız id) → çıktı `İŞLENMİŞ/cresci17_temiz/`.

## 1. `user.parquet`
TwiBot kuralları (`twibot_clean.users`): metin kırpma, `''` / `'None'` / `'null'` → NULL, 2006 öncesi `created_at` → NULL + `tarih_gecersiz`, yalnız NULL içeren sütun atılır. **`crawled_at`, `updated` alınmaz** (etiketi %100 veriyor; ham `cresci17/`'de kalır).

## 2. `user_features.parquet`
TwiBot'taki 11 özellik, aynı formül (`twibot_clean.features`; referans tarih = veri setindeki en yeni açılış).

## 3. Ortak özellik kümesi (`kontrol.json`)
- **Ana:** takipçi / takip / tweet / liste sayıları, takipçi-takip oranı, varsayılan resim, kullanıcı adı uzunluğu ve rakam oranı, ad uzunluğu, takip sınırı. Kaynak sütun her grupta ≥ %90 dolu olmalı; tutmayan kısayol riskli listeye geçer.
- **Kısayol riskli** (ayrı raporlanır): hesap yaşı, açılış yılı (grubun toplandığı dönem), açıklama / konum / link var mı (boşluk göstergesi; social #2'de ~%100 boş).
- `favourites_count` TwiBot-22'de yok → TwiBot'ta eğitilen model kullanamaz; yalnız Cresci içi literatür karşılaştırmasında ile/olmadan.

## 4. `label.parquet`
Mevcut sütunlar + `twibot22_ortak`, `twibot20_ortak`, `dis_test` (ikisinde de yok).

## 5. Kısayol tablosu
Derinlik 3 karar ağacı, 5 katlı tabakalı ÇD, dengeli doğruluk; tüm botlar ve her grup × genuine; ana / ana + riskli; yalnız `dis_test` hesapları. Model raporunda Cresci skorlarının yanında verilir.

## 6. Belgeler
Veri sözlüğü §8.7, EDA raporu "Sonraki adım" kapatılır.

## Kapsam dışı
Tweet, kenar, CrowdFlower tabloları; ölçekleme / log (model aşaması).

## Test
Sahte veri (boşluklu metin, `'None'`, 1970 tarihi, TwiBot ile ortak ID, bir grupta boş profil resmi) → yerel gerçek veri (14.368 satır, ortak hesap EDA ile aynı) → Colab.

## İlerleme
- ✅ 2026-11-19 `src/cresci_clean.py` yazıldı (`twibot_clean.users`'a `skip` parametresi eklendi; TwiBot davranışı değişmedi). Sahte veri: 3 geçersiz tarih, 126 açıklama NULL, adlar kırpıldı, `crawled_at`/`updated` yok, dış test dışı tam olarak u3/u105/u200, boş profil resmi olan grupta `varsayilan_resim` ana listeden düştü; ikinci çalıştırma atlıyor.
- ✅ 2026-11-19 Gerçek veri (yerel, Drive'dan okuyarak, 23 sn):
  - `user`: 14.368 satır, 32 sütun; NULL yapılan 0, `tarih_gecersiz` 0 (Parquet dönüşümü zaten temiz). Referans tarih 2015-11-30; takip sınırında 2 hesap.
  - Dış test: TwiBot-22 ortak 124, TwiBot-20 ortak 18, ikisinde de 8 → **134 çıkarılır, 14.234 dış test**. Grup başına çıkarılan: genuine 102, traditional #4 20, social #1 4, social #3 / traditional #3 / fake followers 2, social #2 / traditional #1 1, traditional #2 0.
  - Ana listeden düşen yok: ana listenin kaynak sütunları her grupta %100 dolu. %100'ün altında kalanlar yalnız açıklama / konum / link (social #2'de %0,3–0,4); bunlar zaten riskli listede.
  - Kısayol (derinlik 3, dengeli doğruluk, ana / ana + riskli): tüm botlar **0,907 / 0,919**; social #1 0,898 / 0,921; social #2 0,982 / 0,984; social #3 0,844 / 0,876; traditional #1 0,956 / 0,970; #2 0,992 / 0,992; #3 0,898 / 0,927; #4 0,991 / 0,992; fake followers 0,983 / 0,986. → `favourites_count` ve toplama alanları olmadan da sığ ağaç tüm botlarda 0,91; Cresci dış test skoru bu tabloyla birlikte okunmalı.
- ✅ 2026-11-19 Colab çalıştırması (Faruk): tüm sayılar yerelle bire bir aynı (kısayol skorları dahil). Drive `İŞLENMİŞ/cresci17_temiz/` (user, user_features, label, kontrol.json). İlk denemede kontrol hücresinde sözdizimi hatası (defter üretiminde `\n` satır sonuna dönmüştü) → `10_cresci_temizlik` düzeltildi.
