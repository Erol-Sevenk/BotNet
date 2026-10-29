# Plan — TwiBot EDA (2026-10-29)

**Durum:** Onaylandı (2026-10-29). Üst plan: [2026-10-24-twibot-yukleme.md](2026-10-24-twibot-yukleme.md) 6. adım.

## Amaç
Erol'un grafiği ve modeli kurarken bilmesi gerekenleri sayılarla ortaya koymak; veri sözlüğünün temeli.

## Not defteri — `notebooks/02_twibot_eda.ipynb`
Colab; `02_Veri/İŞLENMİŞ/` Parquet'leri DuckDB ile. TwiBot-22 önce Colab yerel diskine kopyalanır (4,67 GB). Bölümler (TwiBot-22 ve TwiBot-20):
1. **Etiket ve split:** split başına bot oranı; TwiBot-20 `support` payı.
2. **Eksik değerler:** sütun başına boş / sıfır / varsayılan oranı, bot ve insan ayrı.
3. **Kullanıcı özellikleri (bot × insan):** takipçi, takip, tweet, liste sayısı (log dağılım, medyan); açılış yılı; doğrulanmış/korumalı; açıklama/konum/link var mı; kullanıcı adı uzunluğu ve rakam oranı. **Tek özellik AUC'si** (yalnız train).
4. **Graf yapısı:** ilişki tipi × (kaynak, hedef düğüm tipi) tablosu; takip/takipçi derece dağılımı (bot × insan); takip kenarı olmayan etiketli kullanıcı oranı; **homofili** (etiketli iki uç arasındaki takip kenarlarında bot→bot / bot→insan / insan→bot / insan→insan).
5. **TwiBot-20 ↔ 22 kesişimi:** ortak kullanıcı sayısı ve ortaklarda etiket uyumu (sızıntı riski).

## Çıktılar
- Not defterinde yalnız sayılar ve grafikler; ham satır (kullanıcı adı, açıklama) yok.
- Bulgular → `docs/twibot-eda-raporu.md`.

## Test
Önce yerelde sahte Parquet ile (sözdizimi + mantık); gerçek çalıştırma Faruk'ta, Colab'da.

## Kapsam dışı
Bağlı bileşenler (Erol'un grafik işi), tweet içerikleri (7. adım).

## İlerleme
- ✅ 2026-10-29 `notebooks/02_twibot_eda.ipynb` yazıldı. Sahte TwiBot-22/20 verisiyle (dönüştürücüden geçirilmiş, 3.000 + 1.800 kullanıcı, `support` ve 20↔22 ortak hesaplar dahil) tüm analiz hücreleri yerelde çalıştı: 19 tablo, 7 grafik. Renk paleti (insan `#2a78d6`, bot `#eb6834`) renk körlüğü denetiminden geçti. DuckDB 1.x ve 2.0 uyumlu.
- ✅ 2026-10-29 Colab'da gerçek çalıştırma. Düzeltme `1e5aedf`: TwiBot-20 bayrakları metin (`"True "`) ve metinler sonda boşluklu. Bulgular `docs/twibot-eda-raporu.md`, grafikler `docs/img/twibot-eda/`.
