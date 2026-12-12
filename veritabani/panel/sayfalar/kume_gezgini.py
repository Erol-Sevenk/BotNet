import pandas as pd
import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, kisalt, sorgu, tablo_var

st.title("Küme gezgini")
anlatim("""
**Ne gösterir:** Erol'un graf analiziyle bulduğu **hesap kümeleri** ve bunların ne kadar şüpheli olduğu.

- **Tablo:** önce **kümenin tamamı** (Erol'un grafındaki hesap sayısı, şüpheli sayısı ve oranı), sonra **pilot** (şüpheli ağırlıklı hesaplar: sayı, şüpheli, kara listedeki link, ortalama PageRank) ve **rastgele örneklem** (her kümeden 10 rastgele hesap: sayı, link, kara listedeki link). Reddit kümelerinde ayrıca yoğunluk ve en çok paylaşılan alan adları.
- **Sağdaki grafik:** her nokta bir küme; şüpheli oranı kümenin **tamamına** göre. Büyük noktalar pilotta daha çok kara liste linki paylaşıyor.
- **Pilot taraflıdır:** pilot, şüpheli ve altın set hesaplarından seçildi (90 şüphelinin hepsi pilotta). Pilot sayıları kümeyi temsil etmez; oran için hep tam küme sütunlarına bakın. **Rastgele örneklem** taraflı değildir ama küçüktür (küme başına 10 hesap). TwiBot-22'de tam oran, kümenin eğitim etiketli hesaplarındaki bot oranıdır.
- **Küme detayı:** aşağıdan bir küme seçince hesapları, en çok paylaştıkları alan adları ve son içerikleri açılır.

**Anlatırken:** Tabloda en çok şüpheli içeren kümeyi seçin. Aynı şablon metinlerin ve aynı dolandırıcılık alan adlarının (switcher, flips, covert.exchange) farklı hesaplardan paylaşıldığı görülür; koordineli davranışın en somut kanıtı bu. **Dikkat:** küme, kampanyanın yürüdüğü *mahalle* (aynı başlıklarda yazışan hesaplar); kümede olmak tek başına kampanyaya üye olmak demek değil. Küme numaraları her graf koşusunda değişir, ezberlemeyin.
""")
st.caption("Kümeler Erol'un Leiden koşusundan gelir; kimlikler kalıcı değildir (graf yenilenirse değişir).")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak, "a.dataset_source")
SECIM = bool(sorgu("""SELECT EXISTS (SELECT 1 FROM information_schema.columns
                                       WHERE table_name = 'actors' AND column_name = 'secim') AS v""").iloc[0, 0])
RS = "a.secim = 'kume_rastgele'" if SECIM else "FALSE"   # Faruk'un rastgele küme örneklemi (taraflı değil)

kumeler = sorgu(f"""
    SELECT a.cluster_id AS kume, a.dataset_source AS kaynak,
           COUNT(*) FILTER (WHERE NOT {RS})                               AS pilot_hesap,
           COUNT(*) FILTER (WHERE a.is_bot AND NOT {RS})                  AS supheli,
           ROUND((AVG(a.pagerank_score) FILTER (WHERE NOT {RS}))::numeric, 6) AS ort_pagerank,
           COALESCE(SUM(u.kara) FILTER (WHERE NOT {RS}), 0)               AS kara_link,
           COALESCE(SUM(u.link) FILTER (WHERE NOT {RS}), 0)               AS link,
           COUNT(*) FILTER (WHERE {RS})                                   AS rastgele_hesap,
           COALESCE(SUM(u.link) FILTER (WHERE {RS}), 0)                   AS rastgele_link,
           COALESCE(SUM(u.kara) FILTER (WHERE {RS}), 0)                   AS rastgele_kara_link
    FROM actors a
    LEFT JOIN (SELECT actor_id, COUNT(*) AS link, COUNT(*) FILTER (WHERE threat_score > 0) AS kara
               FROM urls GROUP BY 1) u USING (actor_id)
    WHERE {k} AND a.cluster_id IS NOT NULL
    GROUP BY 1, 2
""", p)
if kumeler.empty:
    st.info("Kümesi olan hesap yok.")
    st.stop()
kumeler = kumeler.rename(columns={"supheli": "pilot_supheli", "kara_link": "pilot_kara_link", "link": "pilot_link"})

# Kümenin tamamı (Erol'un graf çıktısı). Pilot alt kümesi taraflı olduğu için oran buradan hesaplanır.
tam = []
if tablo_var("cluster_summaries_reddit"):
    tam.append(sorgu("""SELECT cluster_id AS kume, boyut AS kume_boyutu, supheli AS kume_supheli
                        FROM cluster_summaries_reddit"""))
if tablo_var("cluster_summaries_t22"):
    tam.append(sorgu("""SELECT kume, boyut AS kume_boyutu, bot_train AS kume_supheli,
                               n_train AS etiketli FROM cluster_summaries_t22"""))
if tam:
    tam = pd.concat(tam, ignore_index=True)
    if "etiketli" not in tam:
        tam["etiketli"] = None
    kumeler = kumeler.merge(tam, on="kume", how="left")
else:
    kumeler = kumeler.assign(kume_boyutu=None, kume_supheli=None, etiketli=None)
payda = kumeler.etiketli.where(kumeler.kaynak == "twibot22").fillna(kumeler.kume_boyutu)
kumeler["kume_supheli_orani"] = (pd.to_numeric(kumeler.kume_supheli) / pd.to_numeric(payda)).round(3)

if tablo_var("cluster_cards_reddit"):
    kart = sorgu("""SELECT cluster_id AS kume, yogunluk, karsilikli_orani,
                           alan_adi_ilk5, subreddit_ilk3 FROM cluster_cards_reddit""")
    kumeler = kumeler.merge(kart, on="kume", how="left")
if tablo_var("kume_rapor"):   # Faruk'un RAG raporları: LLM ön değerlendirmesi (bot hükmü değil)
    llm = sorgu("SELECT kume, seviye AS llm_seviye FROM kume_rapor")
    kumeler = kumeler.merge(llm, on="kume", how="left")
    kumeler["llm_seviye"] = kumeler["llm_seviye"].fillna("rapor yok")
else:
    kumeler["llm_seviye"] = "rapor yok"
sutun = ["kume", "kaynak", "llm_seviye", "kume_boyutu", "kume_supheli", "kume_supheli_orani",
         "pilot_hesap", "pilot_supheli", "pilot_kara_link", "pilot_link", "ort_pagerank",
         "rastgele_hesap", "rastgele_link", "rastgele_kara_link"]
kumeler = kumeler[sutun + [c for c in kumeler.columns if c not in sutun + ["etiketli"]]]

sol, sag = st.columns([3, 2])
with sol:
    min_hesap = st.slider("En az pilot hesap", 1, int(kumeler.pilot_hesap.max()), 3)
    onceki = st.session_state.get("secili_kume")   # başka sayfadan (ör. LLM raporu) gelinen küme filtrede kalsın
    goster = kumeler[(kumeler.pilot_hesap >= min_hesap) | (kumeler.kume == onceki)].sort_values(
        ["kume_supheli", "pilot_supheli", "pilot_kara_link"], ascending=False, na_position="last")
    st.dataframe(goster, use_container_width=True, hide_index=True, height=420,
                 column_config={
                     "llm_seviye": st.column_config.TextColumn(
                         "LLM seviyesi", help="RAG raporunun ön değerlendirmesi (düşük / orta / yüksek); bot hükmü değil."),
                     "kume_boyutu": st.column_config.NumberColumn("küme boyutu (tam)"),
                     "kume_supheli": st.column_config.NumberColumn("şüpheli (tam)"),
                     "kume_supheli_orani": st.column_config.ProgressColumn("şüpheli oranı (tam)", min_value=0, max_value=1),
                     "pilot_hesap": st.column_config.NumberColumn("pilot hesap"),
                     "pilot_supheli": st.column_config.NumberColumn("pilot şüpheli"),
                     "pilot_kara_link": st.column_config.NumberColumn("pilot kara liste link"),
                     "pilot_link": st.column_config.NumberColumn("pilot link"),
                     "ort_pagerank": st.column_config.NumberColumn("ort. PageRank (pilot)", format="%.6f"),
                     "rastgele_hesap": st.column_config.NumberColumn("rastgele hesap"),
                     "rastgele_link": st.column_config.NumberColumn("rastgele link"),
                     "rastgele_kara_link": st.column_config.NumberColumn("rastgele kara liste link")})
    st.caption("“tam” = Erol'un grafındaki kümenin tamamı; “pilot” = şüpheli ve altın set ağırlıklı seçilmiş (taraflı) "
               "hesaplar; “rastgele” = her kümeden sabit tohumla seçilmiş 10 hesap (taraflı değil, küçük). "
               "TwiBot-22'de tam oran, eğitim etiketli hesaplardaki bot oranı.")
with sag:
    goster = goster.assign(nokta=goster.pilot_kara_link + 3)
    fig = px.scatter(goster.dropna(subset=["kume_boyutu", "kume_supheli_orani"]), x="kume_boyutu",
                     y="kume_supheli_orani", size="nokta", color="kaynak",
                     color_discrete_map={"reddit_live": "#E5534B", "twibot22": "#4C9AFF"},
                     hover_name="kume", hover_data=["pilot_hesap", "pilot_supheli"], size_max=40, log_x=True,
                     labels={"kume_boyutu": "küme boyutu (tam, log)", "kume_supheli_orani": "şüpheli oranı (tam)"})
    fig.update_traces(marker=dict(sizemin=5, opacity=0.75))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Nokta büyüklüğü = pilottaki kara liste link sayısı (TwiBot-22'de kara liste eşleşmesi yok).")

st.divider()
kume_listesi = goster.kume.tolist()
secili = st.selectbox("Küme detayı", kume_listesi,
                      index=kume_listesi.index(onceki) if onceki in kume_listesi else 0)
if secili:
    st.session_state["secili_kume"] = secili
    sec = goster.set_index("kume").loc[secili]
    if pd.notna(sec.kume_boyutu):
        st.caption(f"Kümenin tamamı {int(sec.kume_boyutu)} hesap; aşağıdakiler yalnız veritabanındaki "
                   f"{int(sec.pilot_hesap)} pilot (taraflı) ve {int(sec.rastgele_hesap)} rastgele hesaptan. "
                   "“secim” sütunu hangisi olduğunu gösterir.")
    c = st.columns(3)
    sec_kol = "a.secim" if SECIM else "'pilot'"
    hesaplar = sorgu(f"""SELECT actor_id, {sec_kol} AS secim, platform, is_bot, bot_score, pagerank_score,
                                betweenness_score, followers_count, post_count
                         FROM actors a WHERE cluster_id = %s ORDER BY pagerank_score DESC NULLS LAST""", (secili,))
    alan = sorgu("""SELECT u.domain, COUNT(*) AS link, COUNT(*) FILTER (WHERE u.threat_score > 0) AS kara
                    FROM urls u JOIN actors a USING (actor_id)
                    WHERE a.cluster_id = %s AND u.domain IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 15""", (secili,))
    icerik = sorgu(f"""SELECT c.actor_id, {sec_kol} AS secim, c.content_type, c.created_at, c.text_content
                      FROM contents c JOIN actors a USING (actor_id)
                      WHERE a.cluster_id = %s ORDER BY c.created_at DESC NULLS LAST LIMIT 30""", (secili,))
    with c[0]:
        st.markdown("**Hesaplar (pilot + rastgele)**")
        st.dataframe(hesaplar, hide_index=True, use_container_width=True, height=360)
    with c[1]:
        st.markdown("**En çok paylaşılan alan adları (pilot + rastgele)**")
        st.dataframe(alan, hide_index=True, use_container_width=True, height=360)
    with c[2]:
        st.markdown("**Son içerikler (pilot + rastgele)**")
        icerik["text_content"] = icerik.text_content.map(kisalt)
        st.dataframe(icerik[["actor_id", "secim", "content_type", "text_content"]], hide_index=True,
                     use_container_width=True, height=360)
    b1, b2 = st.columns(2)
    b1.page_link("sayfalar/ag_grafigi.py", label="Bu kümenin ağını göster", icon=":material/hub:")
    if sec.get("llm_seviye") in ("düşük", "orta", "yüksek"):
        if b2.button(f"LLM raporunu aç (seviye: {sec.llm_seviye})", icon=":material/psychology:"):
            st.session_state["rapor_kume"] = secili
            st.switch_page("sayfalar/llm_rapor.py")
