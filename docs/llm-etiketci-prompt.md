# GÖREV — Reddit hesap etiketleme (altın set, ikinci etiketçi)

Sen bir araştırma projesinde **ikinci etiketçisin**. Aşağıda bir etiketleme kılavuzu ve {KART_SAYISI} hesap kartı var. Her kart bir Reddit hesabının Nisan–Ekim 2026 arasında 8 kripto/borsa subreddit'indeki davranışını gösterir. Her kart için kılavuzdaki beş etiketten birini seç.

## Kurallar
1. **Yalnız kartın içeriğine** dayan. Web araması yapma, linkleri açma ya da çözmeye çalışma, alan adları veya projeler hakkındaki dış bilgini kanıt olarak kullanma. Herkes aynı bilgiyle karar versin.
2. **Her kartı tek başına** değerlendir. Başka bir kartta gördüğün metin, link ya da desen bu kart için kanıt değil (kılavuz §1).
3. Bu dosya dışındaki dosyaları (klasördeki başka paketler dahil) okuma.
4. Kılavuzdaki tanımları ve öncelik sırasını uygula: `dolandirici` > `koordineli` > `otomatik_zararsiz` > `normal`; `karar_yok` yalnız içerik yetmiyorsa. Özellikle §3.3 (`otomatik_zararsiz` dar), §3.4 (kendi ürününü tanıtan hesap), §3.5 (bağlamı okuma; "bu hesaptan önce / sonra") ve §4 (zor durumlar).
5. Kartlar HTML yerine düz metin; içerik kılavuz §2'deki kartla aynı. Kayıt sayfası yerine aşağıdaki CSV'yi yazarsın; `sure_dk` yok.

## Çıktı
Yalnız bir CSV kod bloğu yaz; öncesinde ya da sonrasında açıklama yazma. Başlık satırı ve her kart için bir satır, kart numarası sırasıyla:

```
kart_no,etiket,guven,not
```

- `kart_no`: kartın numarası (ör. K001).
- `etiket`: `dolandirici`, `koordineli`, `otomatik_zararsiz`, `normal`, `karar_yok` (tam bu yazımla, küçük harf).
- `guven`: 1 = tahmin · 2 = büyük ihtimalle · 3 = eminim.
- `not`: kararı belirleyen şey, Türkçe, tek cümle; her kartta doldur. Virgül içeriyorsa çift tırnak içine al.

Bu paketteki kartlar ({KART_SAYISI}): {KART_LISTESI}. Çıktıda bunların hepsi, yalnız bunlar ve her biri bir kez olmalı.
