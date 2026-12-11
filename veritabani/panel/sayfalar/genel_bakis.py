import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, sorgu

st.title("Genel bakış")
anlatim("""
**Ne gösterir:** Veritabanındaki verinin (pilot + kümelerden rastgele örneklem) büyüklüğü ve hesapların etiket dağılımı.

- **Üstteki kartlar:** hesap, şüpheli/bot, içerik, küme, link, kara listedeki link, bu linkleri paylaşan hesap ve hesaplar arası etkileşim sayısı.
- **Tablolar, kaynağa göre:** her tablonun Reddit ve TwiBot-22'deki satır sayısı (dikey eksen logaritmik; farklı büyüklükler aynı grafikte görünsün diye).
- **Hesap etiketleri:** Reddit'te kırmızı = zayıf etiketle şüpheli, gri = bilinmiyor. TwiBot-22'de kırmızı = bot, mavi = insan (gerçek etiket).
- **Etkileşim tipleri:** hesaplar arası ilişki türleri (yanıt, mention, retweet, ortak link vb.).

**Anlatırken:** "Üç kaynaktan gelen veriyi tek şemada birleştirdik; ekibin bütün çıktıları hesap bazında bu veritabanında. Sol menüdeki *Veri kaynağı* ile Reddit ve TwiBot-22'yi ayrı ayrı görebiliriz."
""")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak)

o = sorgu(f"""
    SELECT
      (SELECT COUNT(*) FROM actors WHERE {k})                                   AS hesap,
      (SELECT COUNT(*) FROM actors WHERE {k} AND is_bot)                         AS supheli,
      (SELECT COUNT(*) FROM contents WHERE {k})                                  AS icerik,
      (SELECT COUNT(*) FROM urls WHERE {k})                                      AS link,
      (SELECT COUNT(*) FROM urls WHERE {k} AND threat_score > 0)                 AS kara_link,
      (SELECT COUNT(DISTINCT actor_id) FROM urls WHERE {k} AND threat_score > 0) AS kara_hesap,
      (SELECT COUNT(*) FROM interactions WHERE {k})                              AS kenar,
      (SELECT COUNT(DISTINCT cluster_id) FROM actors WHERE {k})                  AS kume
""", p * 8).iloc[0]

c = st.columns(4)
c[0].metric("Hesap", f"{o.hesap:,}".replace(",", "."))
c[1].metric("Şüpheli / bot", f"{o.supheli:,}".replace(",", "."),
            help="Reddit: zayıf etiketle şüpheli (diğerleri bilinmiyor). TwiBot-22: gerçek bot etiketi.")
c[2].metric("İçerik", f"{o.icerik:,}".replace(",", "."))
c[3].metric("Küme", f"{o.kume:,}".replace(",", "."))
c = st.columns(4)
c[0].metric("Link", f"{o.link:,}".replace(",", "."))
c[1].metric("Kara listede link", f"{o.kara_link:,}".replace(",", "."), help="MetaMask eth-phishing-detect eşleşmesi")
c[2].metric("Kara liste link paylaşan hesap", f"{o.kara_hesap:,}".replace(",", "."))
c[3].metric("Etkileşim kenarı", f"{o.kenar:,}".replace(",", "."))

st.divider()
sol, sag = st.columns(2)

with sol:
    st.subheader("Tablolar, kaynağa göre")
    d = sorgu(f"""
        SELECT 'actors' AS tablo, dataset_source, COUNT(*) AS satir FROM actors WHERE {k} GROUP BY 2
        UNION ALL SELECT 'contents', dataset_source, COUNT(*) FROM contents WHERE {k} GROUP BY 2
        UNION ALL SELECT 'urls', dataset_source, COUNT(*) FROM urls WHERE {k} GROUP BY 2
        UNION ALL SELECT 'interactions', dataset_source, COUNT(*) FROM interactions WHERE {k} GROUP BY 2
    """, p * 4)
    if d.empty:
        st.info("Veri yok.")
    else:
        fig = px.bar(d, x="tablo", y="satir", color="dataset_source", barmode="group", log_y=True,
                     labels={"satir": "satır (log)", "tablo": "", "dataset_source": "kaynak"})
        st.plotly_chart(fig, use_container_width=True)

with sag:
    st.subheader("Hesap etiketleri")
    d = sorgu(f"""
        SELECT dataset_source,
               CASE WHEN is_bot THEN 'şüpheli / bot' WHEN is_bot = FALSE THEN 'insan' ELSE 'bilinmiyor' END AS etiket,
               COUNT(*) AS hesap
        FROM actors WHERE {k} GROUP BY 1, 2 ORDER BY 1, 2
    """, p)
    if not d.empty:
        fig = px.bar(d, x="dataset_source", y="hesap", color="etiket",
                     color_discrete_map={"şüpheli / bot": "#E5534B", "insan": "#4C9AFF", "bilinmiyor": "#8B949E"},
                     labels={"dataset_source": "", "hesap": "hesap"})
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Reddit'te 'bilinmiyor' = zayıf etiket şüpheli demedi; insan olduğu anlamına gelmez.")

st.subheader("Etkileşim tipleri")
d = sorgu(f"""SELECT dataset_source, interaction_type, COUNT(*) AS kenar
              FROM interactions WHERE {k} GROUP BY 1, 2 ORDER BY 3 DESC""", p)
st.dataframe(d, use_container_width=True, hide_index=True)
