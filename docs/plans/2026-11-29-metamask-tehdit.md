# Plan — MetaMask eşleşmesi: Reddit + Bluesky + TwiBot-22, `threat_score` (2026-11-29)

**Durum:** Onaylandı (Faruk, 2026-11-29; işler subagent'larla paralel). Dayanak: [zayıf etiket](2026-11-19-zayif-etiket.md) (MetaMask yalnız Reddit'te), Murat'ın `urls.threat_score` sütunu, `veri-kaynaklari.md` §5 (OSINT beslemeleri eşleşmiyor).

## Neden
MetaMask `eth-phishing-detect` kara listesi yalnız Reddit zayıf etiketinde kullanıldı (186 yazar, 29 alan adı). TwiBot-22 ve Bluesky'de denenmedi; liste geçmişi kapsadığı için ikisine de uygulanabilir. Murat'ın PostgreSQL'deki `urls.threat_score` sütunu boş; VirusTotal / URLhaus eşleşme vermiyor.

## Adımlar
1. **Ortak modül `src/metamask.py`:** sabitler (`METAMASK_COMMIT`, `METAMASK_SHA256`, `METAMASK_URL`), `yukle(con, path) -> dict` (SHA kontrolü, `mm_black`, `mm_white`), `zararli_alan_adlari(con, kaynak_sql, hedef)` (alan adı ya da üst alan adı kara listede, hiçbiri beyaz listede değil; `fuzzylist` yok; eşleşen kara liste girdisi sütunda). `reddit_weak_labels.py` bunu kullanır, `METAMASK_URL` oradan da içe aktarılabilir kalır. **Regresyon:** Reddit zayıf etiket çıktısı aynı (zararlı link 186 yazar, 29 alan adı; skor dağılımı aynı).
2. **`src/metamask_tehdit.py`:** girdiler `reddit_temiz/url.parquet` (`reddit_ici` hariç), `bluesky/url_*.parquet`, `twibot22_temiz/tweet_url/` (`ic_link` hariç); Reddit ve Bluesky kısa linkleri `kisaltici.parquet` hedefiyle, TwiBot kısa linkleri açılmadı (%15, eşleşme kaçar). Çıktı `İŞLENMİŞ/tehdit/metamask_url.parquet` — yalnız eşleşen linkler: `platform`, `url_norm`, `domain`, `eslesen_alan_adi`, `threat_score` (= 1), `kaynak` (`metamask:<commit>`); tabloda olmayan link = 0. `ozet.json`: platform başına eşleşen link / alan adı / yazar; TwiBot-22'de eşleşen yazarların bot oranı (split başına) ve taban; Bluesky'de eşleşen linklerin `crypto` bayrağıyla örtüşmesi. Yalnız toplu sayı.
3. **Defter `notebooks/13_metamask_tehdit.ipynb`** (Colab; karar 9): hazırlık, MetaMask indirme, betik, Drive'a yazma.
4. **Döngüsellik:** Reddit'te zayıf etiket MetaMask'tan → Reddit'te `threat_score` modele özellik olarak verilmez (yalnız RAG / rapor). TwiBot'ta etiket veri setinden → özellik olabilir.
5. **Zamanlama:** şimdi sabit commit `86642e9` ve mevcut Bluesky dosyası; 1 Ara Bluesky son export + 2 Ara Kasım Reddit sonrası MetaMask commit'i yükseltilip yeniden üretilir ([Aralık başı planı](2026-11-16-aralik-basi.md)).
6. **Belgeler:** sözlük yeni bölüm (`tehdit/`), `veri-kaynaklari.md` §5 notu, Aralık başı planına adım, Murat ve Erol'a mesaj taslağı.

## İlerleme
- 2026-11-29 Plan onaylandı.
- ✅ Ortak modül `src/metamask.py` (subagent); `reddit_weak_labels.py` onu kullanıyor. Regresyon: zayıf etiket çıktısı önce / sonra bire bir aynı (205.114 satır, EXCEPT farkı 0/0; rapor JSON eşit; zararlı link 186 yazar, 29 alan adı). Birim testi (alt alan adı, beyaz liste, en uzun eşleşme) geçti.
- ✅ Defter 13, sözlük §11, `veri-kaynaklari.md` §5, Aralık başı adımı, Murat / Erol mesaj taslağı (subagent).
- ✅ Yerel çalıştırma (3 dk 47 sn, commit `86642e9`):
  | Platform | Satır | Eşleşen link | Alan adı | Yazar |
  |---|---|---|---|---|
  | Reddit | 59.759 | 35 | 29 | 186 (zayıf etiketle aynı ✅) |
  | Bluesky | 6.564.021 | 54 | 15 | 15 |
  | TwiBot-22 | 19.089.100 | 137 | 32 | 104 |
  - TwiBot-22: sinyal yok. Eşleşen yazarların bot oranı train %6,1 (taban %5,6), val %17,4 (taban %25,8), test %33,3 (taban %24,7; 15 yazar). En sık eşleşmeler haber / spor siteleri (ftbl.com.au 80 link, raceequalitymatters.com, smsmagazine.com.au, northsidesun.com) → büyük olasılıkla sonradan el değiştirip kara listeye giren alan adları (doğrulanmadı); listede ekleme tarihi yok → 2022 linkleri için yanlış pozitif.
  - Bluesky: 54 linkin 32'si `2.vu` (kısaltıcı / barındırma alan adı bütünüyle listede); gerçek oltalama görünümlüler az (coinbaseprolns.com, trastwallet.cam…). Eşleşenlerin hiçbiri `crypto` bayraklı değil.
  - Sonuç: `threat_score` anlamlı olarak yalnız Reddit'te. **Faruk kararı: üç platform da dosyada, sınır notuyla** (sözlük §11; TwiBot ve Bluesky'de modele özellik olarak verilmez).
- ✅ 2026-11-29 Colab'da defter 13 (Faruk): `ozet.json` yerelle bire bir aynı; Drive `İŞLENMİŞ/tehdit/metamask_url.parquet` + `ozet.json` yazıldı. Sırada: Murat ve Erol'a mesaj (taslak hazır, Faruk gönderir).
- ✅ 2026-12-03 **Aralık yenilemesi — yerel deneme:** `METAMASK_COMMIT` `86642e9` → `6284ea8` (2026-12-03; kara liste 120.753, beyaz 59). Girdiler: Kasım dahil Reddit (yerel 06 denemesi), Bluesky üç dosya (29 Eki–30 Kas, pilot yeniden export'lu), aynı TwiBot-22.

  | Platform | Satır | Eşleşen link | Alan adı | Yazar | (11-29) |
  |---|---:|---:|---:|---:|---|
  | Reddit | 65.528 | 35 | 29 | 180 | 59.759 / 35 / 29 / 186 |
  | Bluesky | 28.779.761 | 302 | 38 | 67 | 6.564.021 / 54 / 15 / 15 |
  | TwiBot-22 | 19.089.100 | 128 | 29 | 82 | 19.089.100 / 137 / 32 / 104 |

  - Liste değişti: Reddit'te `premu.xyz`, `flakeswap.finance`, `darknetbible.info` listeden çıktı; `clearchain.lol`, `urljetz.com`, `tronflare.net` yeni eşleşti. TwiBot'ta `eversol.one`, `raceequalitymatters.com` çıktı. → **Reddit zayıf etiketinin zararlı-link sinyali değişir** (186 → 180 yazar); altın set sonuçları (precision 0,906) eski sinyalle hesaplandı.
  - TwiBot-22 hâlâ sinyalsiz: bot oranı train %8,2 (taban %5,6), val %19,0 (%25,8), test %33,3 (%24,7; 12 yazar).
  - Bluesky: eşleşenlerde `crypto` oranı %3,4 (taban %0,7); en sık `2.vu` 112, `perpdexguide.com` 59, `urljetz.com` 41.
- ✅ 2026-12-03 **Colab'da defter 13 (Faruk):** `ozet.json` yerel denemeyle bire bir aynı; Drive `İŞLENMİŞ/tehdit/` yeni commit'le yazıldı. Sırada: defter 11, hesap yaşı kuyruğu bitince (Kasım'ın 24.508 yeni yazarı).
