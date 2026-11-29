# Plan — Altın Set Defteri (2026-11-19)

**Durum:** Onaylandı (Faruk, 2026-11-19). Üst plan: [altın set](2026-11-06-altin-set.md) · kılavuz: [etiketleme-kilavuzu.md](../etiketleme-kilavuzu.md) · ön koşul: [zayıf etiket skoru](2026-11-19-zayif-etiket.md) ✅.

## Amaç
~300 Reddit hesabının örneklemini çekmek, kartlarını üretmek, iki etiketçinin kayıt sayfalarını hazırlamak; etiketlemeden sonra uyumu (kappa) ölçmek ve son etiketi yazmak. `src/gold_set.py` + `notebooks/12_altin_set.ipynb`; üç bölüm farklı zamanlarda çalışır.

## Ön ölçüm (2026-11-19)
- Skor ≥ 2 (91): site ailesi switcher 44, flips 37, covert 9, diğer aileler 1–2, linksiz 10 → aile başına 20 sınırıyla ~60.
- Skor 1 (1.032) birincil sinyal: genç + hızlı 449 (≥3 dolu metin 407), koordinasyon 243 (197), kopya metin 235 (73), zararlı link 105 (48; switcher 38, flips 28).
- Rastgele havuz (≥5 içerik, skor 0, bot adı değil): 40.892. Skor ≥ 2'de dolu metin medyanı 3 → `karar_yok` beklenir; dışlanmaz (precision yanlı olur).

## Bölüm A — Örneklem ve kartlar (bir kez)
1. **Katmanlar** (sabit tohum; sıra `md5(author_id + tohum)`):

   | Katman | Kaynak | Hesap |
   |---|---|---:|
   | Y | skor ≥ 2; site ailesi başına en çok 20 | ~60 |
   | S | skor 1; her sinyalden 35 (link sinyalinde aile başına 20) | 140 |
   | R | ≥ 5 içerik, skor 0, bot adı değil | 100 |

   Örneklem ağırlığı = katman (S'de sinyal) büyüklüğü / seçilen. Güven aralığı yaklaşık Y ±13, sinyal başına ±16, R ±10 puan.
2. **Örnek ve deneme:** örneklem dışından 5 örnek kart (etiketlenmez; birlikte konuşulur: kampanya dışı bırakılan şüpheli, genç + hızlı, koordinasyon, bot adlı, rastgele). Deneme: setten 30 kart (Y 6, S 16, R 8); ana turda yeniden etiketlenir.
3. **Kart:** özet (gönderi / yorum, subreddit'ler, ilk–son, etkin gün), saat × gün tablosu, ≤ 50 içerik eskiden yeniye (gönderiler önce, en çok 10; yorumlar zamana eşit aralıkla; kaldırılan "kaldırıldı"), dış linkler (kısa link hedefiyle, parametreler silinmiş; **tıklanamaz düz metin**), yanıt verdiği / ona yanıt veren hesap sayısı, **bağlam**: aynı metni (≥ 80 karakter) veya aynı linki (2–100 hesabın paylaştığı) paylaşan diğer hesaplardan en çok 3 örnek, "Hesap A/B/C", **sayı yok** (karar 2026-11-19; raporda kopya metin ve koordinasyon precision'ı için iyimserlik notu). Kural tüm kartlarda aynı (katman sızmasın).
   Kartta yok: `r_…`, skor, katman, sinyaller, MetaMask/OSINT eşleşmesi.
4. **Ek maskeleme** (etiketçilerden biri ekip dışı): e-posta → `[eposta]`, telefon (10–15 rakam) → `[telefon]`, `@ad` → `[kullanici]`, `t.me/…` → `t.me/[telegram]`, `wa.me/…` → `wa.me/[whatsapp]`, URL parametreleri silinir. Kart HTML'inde `r_` + 10 onaltılık karakter kalmadığı kontrol edilir.
5. **Çıktı:**
   - `06_Etiketleme/kartlar/` (`02_Veri` dışında; yalnız iki etiketçiyle paylaşılır): `kartlar.html` (300), `deneme_kartlar.html` (30), `ornek_kartlar.html` (5). Tek dosya, internetsiz, kart numarasıyla gezilir; sıra karışık.
   - `İŞLENMİŞ/altin_set/eslesme.parquet` (kart → `author_id`, katman, alt katman, ağırlık, deneme). **Defter içeriğini ekrana basmaz.** Örneklemi etiketçilerden biri (Faruk) çekiyor; dosya uzlaşma bitene kadar açılmaz (karar 2026-11-19; raporda not).
   - `İŞLENMİŞ/altin_set/kontrol.json`: katman büyüklükleri, tohum, maskeleme sayıları.
   - İki Google Sheets (Colab'dan, `gspread`): `deneme` ve `ana` sayfaları; `kart_no`, `etiket` ve `guven` açılır liste, `not`, `sure_dk`. Paylaşım elle (her sayfa yalnız kendi etiketçisiyle). Sayfa kimlikleri `altin_set/sayfalar.json`'da (repoda değil).

## Bölüm B — Uyum (deneme turundan ve ana turdan sonra)
İki sayfa okunur; eşleme dosyası okunmaz. Cohen's kappa: 5 sınıf ve ikili (şüpheli = `koordineli` ∪ `dolandirici`); karışıklık tablosu, anlaşmazlıklar yalnız kart numarasıyla. Hedef (ana tur) ikili kappa ≥ 0,6. Ana turdan sonra uzlaşma sayfası (anlaşmazlıklar, iki etiket, boş `son_etiket`).

## Bölüm C — Son etiket (uzlaşmadan sonra)
`İŞLENMİŞ/altin_set/etiket.parquet` (`kart_no`, `author_id`, `etiket_1`, `etiket_2`, `son_etiket`, `guven_1`, `guven_2`, `katman`, `alt_katman`, `agirlik`, `kilavuz_surumu`) + `kontrol.json`'a ağırlıklı sonuçlar: sinyal başına ve şüpheli kuralı precision'ı (`karar_yok` hariç), R'de şüpheli prevalansı (Wilson aralığı), kaçırılan şüpheliler.

## Belgeler
Kılavuz 0.2 (8 subreddit, kart ayrıntıları, ek maskeleme, linkler tıklanamaz), altın set planı, veri sözlüğü §7.9.

## Test
Sahte veri: aile sınırı, katman sayıları, aynı tohum = aynı örneklem, maskeleme (e-posta, telefon, `@`, telegram, parametre), kartta `r_` yok, bağlam tüm kartlarda aynı kuralla; kappa bilinen örnekte (50 öğe 20/5/10/15 → 0,40).

## Kapsam dışı
Etiketleme işi, Kasım verisi (altın set Nisan–Ekim'le sabit).

## İlerleme
- 2026-11-19 Ön ölçüm, plan onaylandı.
- ✅ 2026-11-19 `src/gold_set.py` + `notebooks/12_altin_set.ipynb` + kılavuz 0.2. Kart klasörü `06_Etiketleme/kartlar/` (`03_` toplantı notlarına ait olduğu için). Parquet okuma/yazma DuckDB ile (yerelde `pyarrow` yok).
  - Sahte veri: aile sınırı (30 kampanya hesabından 10'u dışarıda; link sinyalinde 20 + 15), katman ve deneme sayıları (Y 6, S 4 × 4, R 8), 5 maske türü yakalandı, tarih ve `1,234,567` korundu, `r_` ve `href` yok, `r_` koruması çalışıyor, aynı tohum = aynı örneklem, ikinci çekim engelleniyor. Kappa 20/5/10/15 örneğinde 0,40 (5 sınıf ve ikili); Wilson(20, 50) = [0,276; 0,538]; geçersiz / boş etiket ve eksik uzlaşma yakalanıyor.
  - Gerçek veri (yerel, 15 sn): Y 53 (havuz 91, aile sınırı dışı 38), S 4 × 35, R 100 → 293 kart; deneme 30, örnek 5; bağlamlı 135, metinsiz 16. Telefon maskesi ilk sürümde 14 eşleşme, çoğu yanlış pozitif (URL yolundaki kimlikler, tarihli tablo satırları, ondalık tutarlar) → istisnalar eklendi, 5 (gerçek numaralar: yardım hattı, bir yorumdaki numara). Diğer maskeler: parametre 124, mesajlaşma 4, `@` 2, e-posta 1. Yerel eşleme ve kartlar silindi (tek kopya Colab'dan).
- ✅ 2026-11-19 Colab A (Faruk): örneklem yerelle aynı (Y 53 / S 4 × 35 / R 100 = 293, deneme 30, örnek 5, bağlamlı 135, metinsiz 16). Maskeleme parametre 125 (yerelde 124): bağlam örneği ve aynı saniyedeki içeriklerin sırası DuckDB satır sırasına bağlıydı → birkaç kartta farklı örnek. Örneklem etkilenmez; Drive'daki kartlar geçerli. Sıralamaya bağ kırıcılar eklendi (iki çalıştırmanın kartları artık bayt bayt aynı). Drive: `altin_set/` (eslesme, kart_listesi, kontrol) ve `06_Etiketleme/kartlar/` (3 HTML) yazıldı; `sayfalar.json` yok → kayıt sayfası hücresi çalışmadı.
- ✅ 2026-11-20 Kayıt sayfaları oluşturuldu (Etiketçi 1 ve 2; `deneme` + `ana`, açılır listeler); kimlikler `altin_set/sayfalar.json`'da.
- ✅ 2026-11-20 Paylaşım ve 5 örnek kart konuşması (Ö1 dolandırıcı, Ö2 karar_yok/dil, Ö3 koordineli, Ö4–Ö5 normal). Ö3'te profil linkinde Reddit adı açıkta → [maske düzeltmesi ve kılavuz 0.3](2026-11-20-kart-maske-duzeltme.md), kartlar yeniden üretilir.
- ✅ 2026-11-20 Kartlar yeniden üretildi (maske). Deneme turu (30, kılavuz 0.3): ikili kappa **0,773** (27 kart; ≈ %95 aralık 0,53–1,0), 5 sınıf 0,378, uyum 17 / 30. Etiketçi 2 `otomatik_zararsiz`'ı yanlış anlamış (5 kart; konuşulunca `normal`): bu düzeltmeyle 5 sınıf ≈ 0,50, uyum 21 / 30 (sayfadaki deneme etiketleri değiştirilmedi). Kalan 9 anlaşmazlık: şüpheli / değil 3 (K084, K185, K250 — üçü de bağlam / reklam okuması), dolandırıcı / koordineli 3, `karar_yok` 3. Etiketçi 2 not yazmamış. → kılavuz 0.4 + bağlamda önce / sonra ([plan eki](2026-11-20-kart-maske-duzeltme.md)).
- 2026-11-20 İkinci etiketçi Gemini oldu ([plan](2026-11-20-llm-etiketci.md)); defter 12'ye L bölümü (paketler, cevap okuma, üç yönlü deneme kappası, `ana` sekmesine yazma).
- ⏳ Kartları yeniden üret (önce / sonra) → Gemini deneme → (kappa ≥ 0,6) ana tur: Faruk 293 + Gemini 12 paket → B (`TUR="ana"`) → uzlaşma → C.
- ✅ 2026-11-29 **Altın set tamam** (C, Colab): uzlaşma 1 kart (K276 → koordineli, Faruk). Son dağılım: normal 181, koordineli 97, dolandirici 9, karar_yok 5, otomatik_zararsiz 1. **Şüpheli kuralı (skor ≥ 2) precision 0,906** (53 kart, Wilson 0,797–0,959); tam uyum kartlarında 0,917 (48). Sinyal başına ağırlıklı precision: kopya 0,855, link 0,712, koord 0,248, genç + hızlı 0,153. Rastgele katmanda şüpheli 0 / 99 (üst sınır %3,7). `altin_set/etiket.parquet` + `sonuc.json` Drive'da.
