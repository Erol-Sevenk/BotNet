# Plan — Kart maskesi düzeltmesi ve kılavuz 0.3 (2026-11-20)

**Durum:** Onaylandı (Faruk, 2026-11-20). Üst plan: [altın set defteri](2026-11-19-altin-set-defteri.md).

## Neden
Örnek kart Ö3'ün dış linklerinde `/r/u_<ad>/…` (Reddit profil subreddit'i) açıkta kaldı: `reddit_parquet.py` yalnız `u/ad` ve `reddit.com/u|user/ad` biçimlerini maskeliyor. Kartlar ikinci etiketçiyle paylaşıldı; deneme turundan önce düzeltilir. Örnek kart konuşmasında kılavuzda iki boşluk çıktı: anlaşılmayan dil, metni kaldırılmış ama linkleri dolu hesap.

## Adımlar
1. `gold_set.py` maskesi: `r/u_<ad>` → `r/u_[kullanici]`; kalan `u/<ad>` da yakalanır (sayaç `kullanici_reddit`). Sahte veride test.
2. `gold_set.py kartlar`: örneklemi aynı tohumla yeniden çeker, var olan `eslesme.parquet` ile bire bir aynı olduğunu doğrular (ekrana basmaz), yalnız 3 HTML'i ve `kontrol.json`'a `kartlar_yeniden` bölümünü yazar. Kart numaraları ve kayıt sayfaları değişmez. Defter 12'ye "Kartları yeniden üret" hücresi; Drive'daki dosyaların üzerine yazar (paylaşım klasörde kalır).
3. Kılavuz 0.3: anlaşılmayan dil kuralı; "çoğu kaldırıldı" satırı linklere bakacak biçimde; Reddit içi linkler.
4. Aralık (Kasım verisiyle): aynı maske `reddit_parquet.py`'ye.

## İlerleme
- 2026-11-20 Plan onaylandı.
- ✅ 2026-11-20 Maske (`REDDIT_AD`, sayaç `kullanici_reddit`), `gold_set.py kartlar` / `kartlari_yenile`, defter 12 hücresi (`KILAVUZ = "0.3"`), kılavuz 0.3, sözlük notu (Reddit bahisleri, §7.9).
  - Birim: `r/u_ad`, `reddit.com/r/u_ad`, `u/ad`, başka sitede `/u/ad` maskelendi; `u/[kullanici]`, `menu/abc`, `r/xelis/…` korundu.
  - Gerçek veri (yerel, Drive'daki eşlemeyle; çıktı geçici klasöre): eşleme bire bir aynı; açık kalan ad eski kartlarda ana 1 + örnek 1 → yeni 0 (deneme kartlarında yoktu). Eski ve yeni kartlar: ana 15 / deneme 2 / örnek 1 kart farklı, bağlam dışı fark 2 / 1 / 1 (kesin sıralama düzeltmesi `0bab67f` + maske). Parametre sayacı 151 (eskisi 125: farklı bağlam örnekleri). İki çalıştırma bayt bayt aynı.
- ✅ 2026-11-20 Colab (Faruk): sayılar yerelle aynı (parametre 151, `kullanici_reddit` ana 1 + örnek 1, metinsiz 16, bağlamlı 135); Drive'daki 3 kart dosyası yerel üretimle bayt bayt aynı (satır sonu hariç), açık Reddit adı 0. Açık oturumda eski modül kaldı → Hazırlık'ta `importlib.reload` (`22b17d3`).
- ✅ 2026-11-20 Deneme turu (bkz. [defter planı](2026-11-19-altin-set-defteri.md)).

## Ek — kılavuz 0.4 ve bağlamda önce / sonra (onay: Faruk, 2026-11-20)
Deneme turunda şüpheli / değil anlaşmazlıklarının üçü de (K084, K185, K250) bağlamın ya da reklamın yanlış okunmasından: K084 metnin ilk yazarıydı (3 hesap 3–5 saat sonra kopyalamış), K185 çok paylaşılan güvenlik uyarısı linki, K250 kendi oyununu tanıtan tek hesap.
1. Kart: bağlam örneğine "bu hesaptan önce / sonra" (hesabın aynı metni / linki ilk paylaşımına göre; `kendi_ilk`). Bağlam seçimi değişmez.
2. Kılavuz 0.4: `otomatik_zararsiz` daraltıldı; bağlam okuma (§3.5); kendi ürününü tanıtan hesap; `dolandirici` için görünen aldatma işareti; `karar_yok` belirsizlik için değil; kısa etkinlik tek başına kanıt değil; kartlar bağımsız; `not` zorunluluğu.
3. Defter 12: aynı "Kartları yeniden üret" hücresi, `NEDEN` = "bağlamda önce / sonra (2026-11-20)"; `KILAVUZ = "0.4"`.

- ✅ 2026-11-20 Uygulandı. Gerçek veri (yerel): bağlamlı 135, önce 175 / sonra 168 örnek; K084'te üç örnek de "sonra", K185'te 2 sonra / 1 önce; iki çalıştırma bayt bayt aynı; maskeleme sayıları değişmedi.
- ⏳ Faruk: Colab'da "Kartları yeniden üret" → ikinci etiketçiye kılavuz 0.4 → ana tur.
