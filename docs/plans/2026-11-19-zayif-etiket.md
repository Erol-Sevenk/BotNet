# Plan — Reddit Zayıf Etiket Skoru (2026-11-19)

**Durum:** Onaylandı (Faruk, 2026-11-19; MetaMask listesi yeni kaynak olarak dahil). Dayanak: karar 4 ve 7 (`kararlar.md`), [veri kaynakları → Bot etiketleri](../veri-kaynaklari.md), [altın set planı](2026-11-06-altin-set.md) ön koşul 0.

## Amaç
Her Reddit yazarı için bağımsız sinyaller ve skor: (1) "en az iki sinyal uyuşursa şüpheli" kuralı, (2) altın set örnekleminin katmanları. Reddit'te iddia "bot" değil, **"şüpheli / koordineli hesap"**.

## Ön ölçüm (2026-11-19, yerel, Nisan–Ekim, 205.114 yazar; ≥5 içerikli 41.663)

| Sinyal | Kural | Yazar |
|---|---|---:|
| OSINT arşivi (URLhaus, OpenPhish, PhishTank) | birebir URL | **0** |
| OSINT, alan adı düzeyinde | — | 793, ama çoğu ortak barındırma (github.com 412, google.com 91, t.me 68) → kullanılmaz |
| MetaMask `eth-phishing-detect` kara listesi | alan adı / üst alan adı | 186 (29 alan adı) |
| Genç + hızlı | veride ilk görüldüğünde ≤30 gün, ≥5 içerik/gün, ≥5 içerik | 453 (≤30 gün & ≥10/gün: 111) |
| Kopya metin | ≥80 karakter normalize metin, ≥3 yazar | 344 (80 metin) |
| Koordinasyon | `es_zamanli` / `co_url` | 159 / 1.850 |
| Kendini bot tanıtan | `ad_bot_kalibi` | 140 |
| *(doğrulama)* Moderasyonla kaldırılma | içeriğin ≥%50'si, ≥5 içerik | 539 |

**OSINT neden boş:** tarih farkı değil. OSINT 2026-10-22'den, Reddit 31 Ekim'e kadar → 10 gün örtüşme (670 yazar, 1.139 dış link) ve eşleşme 0. Aynı dönemde Bluesky'nin 4,4 M tekil linkinden yalnız 9'u OSINT'te. Beslemeler kripto değil: PhishTank'ın başlıca hedefleri Allegro, IRS, Amazon; URLhaus'un %19'u IP adresi; URL'de kripto kelimesi %1–4. Beslemeler yalnız şu an açık adresleri verdiği için geçmiş dönemin kapanmış dolandırıcılık siteleri arşive hiç girmiyor. → OSINT sinyalde kalır (maliyetsiz), asıl kaynak MetaMask listesi (kripto odaklı, geçmişi kapsıyor). Toplayıcı (`VeriMadenciligi-FeedCollector`) 2026-12-01'de Bluesky ile birlikte kapatılabilir (öneri; Faruk karar verir).

## Yer
`src/reddit_weak_labels.py` + `notebooks/11_zayif_etiket.ipynb` (altın set defteri 12 olur). Girdi: `reddit_temiz/` (author, post, comment, url, edge_turetilmis), `kisaltici.parquet`, `reddit_hesap_yasi.parquet`, `HAM/osint-feeds/url_archive.sqlite`, MetaMask `src/config.json` (commit `86642e9`'a sabit, SHA-256 betikte). Çıktı: `reddit_temiz/zayif_etiket.parquet` + `reddit_temiz/zayif_etiket_kontrol.json` (06'nın `kontrol.json`'ına dokunulmaz).

## 1. Sinyaller (yazar başına; bayrak + gerekçe sayısı)
- `s_zararli_link`: MetaMask kara listesindeki alan adına (veya üst alan adına) link; beyaz liste hariç. Ya da OSINT'te birebir eşleşen URL. Kısa linkler açılmış hedefle (`kisaltici.parquet`). MetaMask `fuzzylist` (benzer yazım) kullanılmaz: yanlış pozitif riski.
- `s_genc_hizli`: veride ilk görüldüğünde hesap yaşı (Reddit genelindeki ilk etkinliğe göre) ≤30 gün, günlük içerik (veride ilk–son arası) ≥5, toplam ≥5 içerik.
- `s_kopya_metin`: küçük harf + harf/rakam dışı → boşluk normalize edilmiş, ≥80 karakterlik metni ≥3 farklı yazarla paylaşıyor. Moderatör yorumları ve `ad_bot_kalibi` hesapları hesaba katılmaz.
- `s_koordinasyon`: `es_zamanli` kenarı veya ağırlığı ≥2 olan `co_url` kenarı.

## 2. Skor
`skor` = 4 sinyalin toplamı (0–4); `supheli` = skor ≥ 2. Ayrı sütunlar (skora girmez): `bot_adi` (`otomatik_zararsiz` kontrol grubu), `kaldirilma_orani` (doğrulama; AutoMod'un hesap yaşı kuralları nedeniyle `s_genc_hizli`'den bağımsız değil).

## 3. Kontrol (`zayif_etiket_kontrol.json`)
Sinyal başına yazar, ikili örtüşme, skor dağılımı; sinyal başına kaldırılma oranı / taban (≥5 içerikli); eşik duyarlılığı (30/90 gün, 5/10 içerik/gün, 3/5 yazar); MetaMask commit + eşleşen alan adı sayısı; OSINT kaynak başına eşleşme.

## 4. Altın set katmanları
Yüksek = skor ≥2; 100'ü doldurmazsa skor 1 olanlardan en çok gerekçeli olanlarla tamamlanır. Orta = skor 1. Rastgele = ≥5 içerikli. Altın set planı buna göre güncellenir.

## 5. Belgeler
Veri sözlüğü §7.8; `veri-kaynaklari.md`'ye MetaMask (kaynak, DBAD lisansı 1.2: serbest kullanım + atıf, commit); döngüsellik: `s_*`, `skor`, `supheli`, `bot_adi`, `kaldirilma_orani` modele özellik olarak verilmez, sinyali üreten bilgi de (ör. etiket MetaMask eşleşmesiyse model link alan adını görmez).

## Test
Sahte veri (her sinyal için bilinen yazar, beyaz liste, kısa link hedefi, moderatör kopya metni) → yerel gerçek veri (bu ölçümle uyumlu) → Colab.

## Kapsam dışı
Model, altın set kartları, Kasım verisi (Aralık yenilemesinden sonra yeniden çalıştırılır).

## Risk
Sinyaller az örtüşebilir → skor ≥2 çok az çıkabilir; yüksek katman büyük ölçüde skor 1'den dolar. Örtüşme tablosu gösterir; raporda not edilir.

## İlerleme
- 2026-11-19 Ön ölçüm (yukarıda), plan onaylandı.
- ✅ 2026-11-19 `src/reddit_weak_labels.py` + `notebooks/11_zayif_etiket.ipynb`. Sahte veri: her sinyalin bilinen yazarı yakalandı; beyaz liste, yaşlı-hızlı hesap, `co_url` ağırlık 1, moderatör ve bot adlı hesabın kopya metni sinyal üretmedi; kısa link hedefi ve `www`/`utm` farklı OSINT URL'si eşleşti; iki sinyalli yazar skor 2.
- ✅ 2026-11-19 Gerçek veri (yerel, 5 sn): sinyal zararlı link 186 (MetaMask 186, OSINT 0, 29 alan adı) · genç + hızlı 453 · kopya metin 323 (ön ölçümde 344; moderatör ve bot adlı hesaplar çıkarıldı) · koordinasyon 252 (`es_zamanli` 159, `co_url` ≥ 2 131). Skor 0/1/2: 203.991 / 1.032 / **91 şüpheli**; skor 3+ yok. Hesap yaşı eksik 5.
  - Örtüşme: zararlı link & kopya metin 79, kopya & koordinasyon 7, diğerleri 1–2. Kara listedeki linkler üç alan adı ailesinde (`switcher.finance`/`.fi` 87 yazar, `flips.fi` 63, `covert.exchange` 15), çoğu r/defi yorumu, Haziran–Temmuz → tek kampanya. Metinden linkler silinince kopya & link örtüşmesi 104'e çıkıyor → çakışma aynı linkten değil, aynı şablon metinden: iki ayrı davranış, sinyaller değiştirilmedi. Altın sette alan adı ailesi başına üst sınır (altın set planı).
  - Doğrulama (kaldırılma / taban, ≥ 5 içerik; taban %2,2): zararlı link 1,98×, genç + hızlı 5,35×, kopya 1,79×, koordinasyon 1,21×, şüpheli 1,94×, bot adı 0,65×. Kampanya hesapları kaldırılmamış (%2,4).
- ✅ 2026-11-19 Colab çalıştırması (Faruk): tüm sayılar yerelle bire bir aynı (sinyal, örtüşme, skor, doğrulama, eşik duyarlılığı). Drive `reddit_temiz/zayif_etiket.parquet` (3,7 MB) + `zayif_etiket_kontrol.json`. Sabit commit'teki kara liste 121.602 alan adı (ön ölçümdeki `main` indirmesinde 121.603).
- Aralık başı: Kasım verisiyle yeniden üretirken MetaMask commit'i o günün commit'ine yükseltilir (betikte `METAMASK_COMMIT`, `METAMASK_SHA256`).
