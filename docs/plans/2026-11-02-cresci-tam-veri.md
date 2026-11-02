# Plan — Cresci-2017 tam veri (yazarın paylaştığı sürüm) (2026-11-02)

**Durum:** Onaylandı (2026-11-02). Ana plan: [`2026-11-02-cresci-17.md`](2026-11-02-cresci-17.md) (1. adımın girdisini değiştirir).

## Bağlam
- Botometer kopyasında `genuine_accounts/tweets.csv` yarıda kesik (2,84 M tweet, genuine'ın %31'i). Stefano Cresci 2026-11-02'de cevap verdi: tam veri MIB sayfasında (http://mib.projects.iit.cnr.it/dataset.html → "CSV version" of the full dataset), şifreli paylaşım; şifre Faruk'un e-postasında, **repoya / belgelere yazılmaz**.
- Kullanım şartları (sayfadan): (1) bulgularda ilgili makaleye atıf, (2) **veri yeniden dağıtılamaz**.
- İndirilen `datasets_full.csv.zip`: 877.405.477 bayt, SHA-256 `59a829644039fc09ee05caeeb46e0d740c0a5132d2fe0d4ee5fc12c1ff84cda6`.
  - Yalnız `genuine_accounts.csv.zip` farklı; diğer 8 grup, crowdflower ve genuine `users.csv` eskisiyle bayt bayt aynı.
  - Yeni genuine `tweets.csv`: 8.377.522 satır (makaleyle aynı), tekrar ID 0, yazarı kullanıcı tablosunda olmayan 0; genuine'ın **3.394 / 3.474'ü (%97,7)** tweet'li → kesiklik kaynaklı sızıntı ortadan kalkıyor.
  - Biçim farklı: MySQL dökümü — başlık yok, alanlar `"` içinde, kaçış `\`, NULL `\N`; 26 sütun (eski 25 + `geo` enlem / boylam iki sütun). Bu kurala göre tüm satırlar 26 alan.

## Karar (Faruk, 2026-11-02)
Ham zip yalnız Faruk'ta (yerel + Faruk'un kendi Drive'ı); ortak `HAM/` klasörüne konmaz. Ekiple yalnız işlenmiş Parquet (`İŞLENMİŞ/cresci17/`) paylaşılır. Colab'ı Faruk çalıştırır.

## Adımlar
1. Zip → `data/raw/cresci-2017/datasets_full.csv.zip`; MANIFEST'e satır (kaynak: MIB sayfası). Eski zip yeniden üretilebilirlik için kalır.
2. `src/cresci_to_parquet.py`: CSV başlıklı mı başlıksız MySQL dökümü mü, ilk satırdan anlaşılır. MySQL dökümünde sabit sütun listesi, `\` kaçışı, `\N` → `NULL`; enlem / boylam tek `geo` alanında birleştirilir → yazılan CSV eski 25 sütunla aynı. Diğer gruplar bugünkü yoldan. Kontrol dosyasına dosya başına biçim.
3. Test: sahte zip (MySQL biçimli genuine dahil) → yerelde iki gerçek zip; eski ve yeni çıktıda ortak tweet ID'lerinde alan alan karşılaştırma (eşlemenin doğruluğu).
4. `notebooks/07_cresci_parquet.ipynb`: zip yolu Faruk'un Drive'ında ayrı parametre; ham verinin paylaşılmadığı notu.
5. Belgeler: ana plan (kesiklik maddesi kapanır, "olumlu dönüş gelmezse" kararı düşer), `docs/veri-kaynaklari.md` (erişim, şartlar), `docs/basvurular.md` satırı.

## Kapsam dışı
EDA (ana planın 2. adımı); SQL sürümü (`datasets_full.sql.zip`, indirilmedi).

## İlerleme
- ✅ 2026-11-02 — 1–5. adımlar. Zip `data/raw/cresci-2017/`'de, MANIFEST'te. Betik başlıksız dosyayı ilk alandan tanıyor (yalnız `tweets.csv` için; başka başlıksız dosyada durur).
  - **Plandan sapma (sızıntı):** eski phpMyAdmin dökümlerinde metindeki satır sonları silinmiş (bot gruplarının hiçbir tweet'inde LF yok); yeni genuine dosyasında 437.586 tweet'te var → kalsa "satır sonu var mı" insanı ele verir. MySQL dökümünde de `\r` / `\n` siliniyor (kontrol dosyasında `text_satir_sonu_silindi`).
  - Metni tek harf "N" olan tweet'ler `\N` (NULL) ile ayırt edilemiyor; eski dökümde bunların gerçek tweet olduğu görüldü → metin alanında "N" NULL'a çevrilmiyor.
  - Sahte zip testi: kaçışlı tırnak, kaçışlı satır sonu, ters bölü, `\N`, enlem / boylam, "N" metni, başlıklı grup, manifest adı çakışınca durma.
  - Gerçek veri (yerel, 2,2 dk): manifest eşleşti; genuine 8.377.522 tweet, 3.394 yazar (%97,7), tekrar ID 0, okunamayan tarih 0, bozuk bayt 0 (eski dosyada 624.540). Eski ve yeni çıktı: `user`, `label`, `crowdflower*` ve bot gruplarının tweet'leri bire bir aynı; ortak 2.839.361 genuine tweet'te **tüm alanlar aynı** (metin dahil) → sütun eşlemesi doğru. Çıktı ~0,95 GB.
- ✅ 2026-11-02 — Colab (8,7 dk): zip Faruk'un Drive'ında `MyDrive/cresci-2017-ham/`, manifest eşleşti. Kontrol sayıları yerel denemeyle aynı: genuine 8.377.522 tweet, 3.394 yazar (oran 0,977), `mysql_dokumu`, satır sonu silinen 437.586, bozuk bayt 0; retweet 2.262.723 (satır sonu silinince "RT @" ile başlayan 4 tweet daha). Diğer gruplar ilk (eski zip'li) çalıştırmayla aynı. `İŞLENMİŞ/cresci17/` tam veriden.
  - Not: ilk Colab çalıştırması push öncesi eski kod + Botometer zip'iyle yapılmıştı (genuine 2,84 M); üzerine yazıldı. Drive bağlantısı yeni yüklenen dosyayı geç görebilir → `drive.mount(..., force_remount=True)`.
