import streamlit as st

from db import sorgu

st.title("Panel rehberi")
st.caption("Projenin ve panelin kısa anlatımı. Sunumda buradan başlayıp sayfaları önerilen sırayla gezebilirsiniz.")

o = sorgu("""
    SELECT
      (SELECT COUNT(*) FROM actors WHERE dataset_source = 'reddit_live')            AS reddit_tum,
      (SELECT COUNT(*) FROM actors WHERE dataset_source = 'reddit_live' AND is_bot) AS reddit_supheli,
      (SELECT COUNT(*) FROM actors WHERE dataset_source = 'twibot22')               AS t22_hesap,
      (SELECT COUNT(*) FROM actors WHERE dataset_source = 'twibot22' AND is_bot)    AS t22_bot,
      (SELECT COUNT(*) FROM contents)                                               AS icerik
""").iloc[0]

icerik_metin = f"{int(o.icerik):,}".replace(",", ".")
SECIM = bool(sorgu("""SELECT EXISTS (SELECT 1 FROM information_schema.columns
                                     WHERE table_name = 'actors' AND column_name = 'secim') AS v""").iloc[0, 0])
rastgele = int(sorgu("SELECT COUNT(*) AS n FROM actors WHERE secim = 'kume_rastgele'").iloc[0, 0]) if SECIM else 0
reddit_pilot = int(o.reddit_tum) - rastgele
rastgele_metin = (f" Ayrıca taraflı olmasın diye kümelerden sabit tohumla seçilmiş **{rastgele:,} rastgele hesap**".replace(",", ".")
                  + " (kartı olan her kümeden 10) var; RAG'daki içerik örnekleri yalnız bunlardan gelir." if rastgele else "")

st.header("Projenin amacı", divider=True)
st.markdown(f"""
Sosyal medyada **koordineli çalışan bot hesap ağlarını (botnet)** tespit etmek. Tek tek hesaplara değil,
hesaplar arasındaki **ilişkilere** (yanıtlaşma, ortak link paylaşımı, takip) ve **davranış benzerliklerine**
(aynı şablon metin, aynı zararlı alan adları) bakıyoruz. Tek başına normal görünen hesaplar, ağ olarak
bakılınca aynı kampanyanın parçası olarak ortaya çıkıyor.

- **Reddit** — asıl uygulama alanı, **etiketsiz** gerçek veri (Bluesky verisi de toplandı, panel pilotunda yok).
  Paneldeki pilot: **{reddit_pilot} hesap**, bunların **{o.reddit_supheli}**'i zayıf etiketle şüpheli (pilot şüpheli ağırlıklı seçildi).{rastgele_metin}
- **TwiBot-22** — hazır, **etiketli** bot veri seti; yöntemlerin işe yarayıp yaramadığını burada ölçüyoruz.
  Pilot: **{o.t22_hesap} hesap**, **{o.t22_bot}**'i gerçek etikete göre bot.
- Toplam **{icerik_metin} içerik** (gönderi / yorum / tweet), hepsi anlamsal arama için vektörlü.
""")

st.header("Veri nereden geliyor?", divider=True)
st.markdown("""
| Adım | Ne oluyor | Araç |
|---|---|---|
| 1. Ham veri | Reddit, Bluesky ve TwiBot-22 farklı formatlarda (ekibin Drive'ı) | parquet dosyaları |
| 2. Ortak şema | Üç kaynak aynı sütun yapısına çevrilir: hesaplar, içerikler, linkler, etkileşimler | DuckDB (Colab) |
| 3. Analiz | Graf skorları ve kümeler (Erol), tehdit skoru ve altın set (Faruk) | Python, NetworkX/igraph |
| 4. Veritabanı | Hepsi hesap bazında tek yerde birleşir; içerikler vektörlenir | PostgreSQL + pgvector |
| 5. Panel | Bu arayüz; veritabanını **yalnız okur**, hiçbir şeyi değiştiremez | Streamlit |
""")

st.header("Kim ne yaptı?", divider=True)
st.markdown("""
- **Erol — graf analizi:** yanıt, ortak link ve takip grafları; PageRank, betweenness; Leiden ile kümeleme;
  TwiBot-22 üzerinde bot sınıflandırma modeli.
- **Faruk — veri ve OSINT:** veri toplama; MetaMask kara listesiyle **tehdit skoru**; 293 kartlık **altın set**
  (LLM'ler + insan kontrolüyle etiketlenmiş doğrulama örneklemi).
- **Murat — veritabanı ve panel:** ortak şema, PostgreSQL veritabanı, veri hatalarının düzeltilmesi,
  bu panel ve yayın altyapısı (Docker, Kubernetes, GitHub Actions, Streamlit Cloud).
""")

st.header("Terimler sözlüğü", divider=True)
st.markdown("""
| Terim | Anlamı |
|---|---|
| **Zayıf etiket** | Reddit'te elle etiket olmadığı için kurallarla verilen etiket: kopya metin, zararlı link, koordinasyon, yeni ve hızlı hesap sinyallerinden **en az ikisi** varsa hesap *şüpheli* sayılır. |
| **Şüpheli / bot** | Reddit'te zayıf etiketle şüpheli; TwiBot-22'de veri setinin gerçek *bot* etiketi. |
| **Bilinmiyor** | Reddit'te zayıf etiketin şüpheli demediği hesaplar. **"İnsan" anlamına gelmez**, sadece etiket yok. |
| **Küme** (`cluster_id`) | Erol'un Leiden algoritmasıyla bulduğu, birbiriyle yoğun etkileşen hesap grupları (ör. `rd_k5_1`). Küme kampanyanın *mahallesidir*; kümede olmak kampanyaya üyelik demek değil. |
| **PageRank** | Hesabın yanıt ağındaki önemi: önemli hesaplardan çok yanıt alan hesap yüksek çıkar. Şüpheli tespiti için kullanılmaz. |
| **Betweenness** | Hesabın farklı gruplar arasında ne kadar **köprü** olduğu. |
| **Bot skoru** | Yalnız TwiBot-22: Erol'un modelinin verdiği 0–1 arası bot olasılığı (takip grafı özellikleri olmadan; performans iddiası değil). |
| **Kara liste / tehdit skoru** | Paylaşılan link MetaMask'ın kripto dolandırıcılık listesindeyse 1. Yalnız raporlama için; modele girdi olarak verilmez. |
| **Altın set** | 293 hesaplık doğrulama örneklemi; üç LLM'in (Claude, Gemini, GLM) çoğunluk oyu + 30 kartta Faruk'un elle kontrolü. "Kesin doğru" değil, **konsensüs** etiketi. |
| **Katman (Y / S / R)** | Altın setin örnekleme grupları: Y = zayıf etiket şüpheli, S = tek sinyalli, R = rastgele. |
| **LLM ön değerlendirmesi** | Faruk'un RAG hattı: kod kümenin tamamından etiketsiz bir kanıt paketi kurar, dil modeli küme için düşük / orta / yüksek seviyesi ve lehine / aleyhine kanıt yazar, doğrulayıcı her iddiayı denetler. Bot hükmü değil. |
| **Precision (isabet)** | Şüpheli dediklerimizin ne kadarının gerçekten şüpheli çıktığı. |
| **Erken uyarı** | Eşikleri aşan (çok şüpheli hesap + kara liste link) kümelerin otomatik listelenmesi. |
""")

st.header("Dikkat edilecek noktalar", divider=True)
st.markdown("""
- **Pilot veri:** Panelde tüm veri değil, analiz için seçilmiş pilot alt küme var. TwiBot-22 pilotu Erol'un 13 şüpheli kümesinden seçildi, bu yüzden bot oranı yüksek.
- **Döngüsellik:** Reddit zayıf etiketinin "zararlı link" sinyali de MetaMask'tan geliyor. Bu yüzden kara liste ile
  şüpheli hesapların örtüşmesi tek başına bağımsız kanıt değil; bağımsız doğrulama **altın set** üzerinden yapılıyor.
- **Tek kampanya:** Reddit'teki şüphelilerin çoğu aynı kripto dolandırıcılık kampanyasından (switcher, flips,
  covert.exchange alan adları). Sonuç "bu kampanyayı bulduk" diye okunmalı.
- **Merkezilik tespit değil:** Yanıt grafında şüpheliler ortalamadan daha az merkezi; PageRank / betweenness hesabı tanıtmak için gösteriliyor, şüpheli bulmak için değil.
- **Küme kimlikleri kalıcı değil:** Graf her yeniden hesaplandığında `rd_k5_1` gibi isimler değişir (Kasım koşusunda değişti).
""")

st.header("Sunum için önerilen sıra", divider=True)
st.markdown("""
1. **Genel bakış** — verinin büyüklüğü ve etiket dağılımı.
2. **Küme gezgini** — en şüpheli kümeyi seçin (tabloda en üstteki); hesapları, alan adlarını ve şablon metinleri gösterin.
3. **Ağ grafiği** — aynı kümenin hesaplarının birbirine nasıl bağlandığını gösterin.
4. **Tehdit / kara liste** — kampanyanın kullandığı dolandırıcılık alan adları ve yayan hesaplar.
5. **Hesap detayı** — tek bir şüpheli hesabın içerikleri ve linkleri (somut örnek).
6. **Altın set ve erken uyarı** — kurallarımızın ne kadar isabetli olduğu ve uyarı mekanizması.
7. **LLM ön değerlendirmesi** — `rd_k5_1` raporunu açın: kanıtların kaynağına tıklayıp sayının ve pasajın nereden geldiğini gösterin.

Her sayfanın başındaki **"Bu sayfa ne gösteriyor?"** kutusunda o sayfanın anlatım notu var.
""")
