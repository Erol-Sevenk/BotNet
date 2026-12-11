import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, kisalt, sorgu, tablo_var

st.title("Küme gezgini")
anlatim("""
**Ne gösterir:** Erol'un graf analiziyle bulduğu **hesap kümeleri** ve bunların ne kadar şüpheli olduğu.

- **Tablo:** her küme için pilottaki hesap sayısı, şüpheli sayısı ve oranı, kara listedeki link sayısı, ortalama PageRank. Reddit kümelerinde ayrıca kümenin tamamındaki hesap sayısı, yoğunluk ve en çok paylaşılan alan adları.
- **Sağdaki grafik:** her nokta bir küme. Yukarıdakiler daha şüpheli; büyük noktalar daha çok kara liste linki paylaşıyor.
- **Küme detayı:** aşağıdan bir küme seçince hesapları, en çok paylaştıkları alan adları ve son içerikleri açılır.

**Anlatırken:** Tabloda şüpheli oranı en yüksek kümeyi seçin. Aynı şablon metinlerin ve aynı dolandırıcılık alan adlarının (switcher, flips, covert.exchange) farklı hesaplardan paylaşıldığı görülür; koordineli davranışın en somut kanıtı bu. **Dikkat:** küme, kampanyanın yürüdüğü *mahalle* (aynı başlıklarda yazışan hesaplar); kümede olmak tek başına kampanyaya üye olmak demek değil. Küme numaraları her graf koşusunda değişir, ezberlemeyin.
""")
st.caption("Kümeler Erol'un Leiden koşusundan gelir; kimlikler kalıcı değildir (graf yenilenirse değişir).")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak, "a.dataset_source")

kumeler = sorgu(f"""
    SELECT a.cluster_id AS kume, a.dataset_source AS kaynak,
           COUNT(*)                                    AS pilot_hesap,
           COUNT(*) FILTER (WHERE a.is_bot)            AS supheli,
           ROUND(AVG(a.pagerank_score)::numeric, 6)    AS ort_pagerank,
           COALESCE(SUM(u.kara), 0)                    AS kara_link,
           COALESCE(SUM(u.link), 0)                    AS link
    FROM actors a
    LEFT JOIN (SELECT actor_id, COUNT(*) AS link, COUNT(*) FILTER (WHERE threat_score > 0) AS kara
               FROM urls GROUP BY 1) u USING (actor_id)
    WHERE {k} AND a.cluster_id IS NOT NULL
    GROUP BY 1, 2
""", p)
if kumeler.empty:
    st.info("Kümesi olan hesap yok.")
    st.stop()
kumeler["supheli_orani"] = (kumeler.supheli / kumeler.pilot_hesap).round(3)

if tablo_var("cluster_cards_reddit"):
    kart = sorgu("""SELECT cluster_id AS kume, n_hesap AS tum_hesap, yogunluk, karsilikli_orani,
                           alan_adi_ilk5, subreddit_ilk3 FROM cluster_cards_reddit""")
    kumeler = kumeler.merge(kart, on="kume", how="left")

sol, sag = st.columns([3, 2])
with sol:
    min_hesap = st.slider("En az pilot hesap", 1, int(kumeler.pilot_hesap.max()), 3)
    goster = kumeler[kumeler.pilot_hesap >= min_hesap].sort_values(["supheli", "kara_link"], ascending=False)
    st.dataframe(goster.drop(columns="nokta", errors="ignore"), use_container_width=True, hide_index=True, height=420,
                 column_config={"supheli_orani": st.column_config.ProgressColumn("şüpheli oranı", min_value=0, max_value=1),
                                "ort_pagerank": st.column_config.NumberColumn(format="%.6f")})
with sag:
    goster = goster.assign(nokta=goster.kara_link + 3)
    fig = px.scatter(goster, x="pilot_hesap", y="supheli_orani", size="nokta", color="kaynak",
                     color_discrete_map={"reddit_live": "#E5534B", "twibot22": "#4C9AFF"},
                     hover_name="kume", size_max=40,
                     labels={"pilot_hesap": "pilot hesap", "supheli_orani": "şüpheli oranı"})
    fig.update_traces(marker=dict(sizemin=5, opacity=0.75))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Nokta büyüklüğü = kara listedeki link sayısı (TwiBot-22'de kara liste eşleşmesi yok).")

st.divider()
secili = st.selectbox("Küme detayı", goster.kume.tolist())
if secili:
    st.session_state["secili_kume"] = secili
    c = st.columns(3)
    hesaplar = sorgu("""SELECT actor_id, platform, is_bot, bot_score, pagerank_score, betweenness_score,
                               followers_count, post_count
                        FROM actors WHERE cluster_id = %s ORDER BY pagerank_score DESC NULLS LAST""", (secili,))
    alan = sorgu("""SELECT u.domain, COUNT(*) AS link, COUNT(*) FILTER (WHERE u.threat_score > 0) AS kara
                    FROM urls u JOIN actors a USING (actor_id)
                    WHERE a.cluster_id = %s AND u.domain IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15""", (secili,))
    icerik = sorgu("""SELECT c.actor_id, c.content_type, c.created_at, c.text_content
                      FROM contents c JOIN actors a USING (actor_id)
                      WHERE a.cluster_id = %s ORDER BY c.created_at DESC NULLS LAST LIMIT 30""", (secili,))
    with c[0]:
        st.markdown("**Hesaplar**")
        st.dataframe(hesaplar, hide_index=True, use_container_width=True, height=360)
    with c[1]:
        st.markdown("**En çok paylaşılan alan adları**")
        st.dataframe(alan, hide_index=True, use_container_width=True, height=360)
    with c[2]:
        st.markdown("**Son içerikler**")
        icerik["text_content"] = icerik.text_content.map(kisalt)
        st.dataframe(icerik[["actor_id", "content_type", "text_content"]], hide_index=True,
                     use_container_width=True, height=360)
    st.page_link("sayfalar/ag_grafigi.py", label="Bu kümenin ağını göster", icon=":material/hub:")
