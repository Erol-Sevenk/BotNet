import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, kisalt, sorgu, tablo_var

st.title("Hesap detayı")
anlatim("""
**Ne gösterir:** Tek bir hesabın tüm bilgileri, somut örnek göstermek için.

- **Üst kartlar:** platform, ait olduğu küme, PageRank (ağdaki önemi), betweenness (gruplar arası köprü olma), bot skoru (yalnız TwiBot-22, modelin 0–1 bot olasılığı).
- **Mavi kutu:** hesap altın sette varsa LLM + insan konsensüs etiketi.
- **Sekmeler:** hesabın içerikleri, paylaştığı linkler (kara listedekiler en üstte ve uyarıyla) ve diğer hesaplarla etkileşimleri.

**Anlatırken:** Şüpheli bir hesap seçip *Linkler* sekmesinde kara listedeki alan adlarını, *İçerikler* sekmesinde tekrar eden şablon metni gösterin. "Yalnız şüpheli / bot hesaplar" anahtarını kapatınca tüm hesaplar listelenir.
""")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak)

aday = sorgu(f"""SELECT actor_id, dataset_source, is_bot, cluster_id FROM actors WHERE {k}
                 ORDER BY is_bot DESC NULLS LAST, pagerank_score DESC NULLS LAST""", p)
if aday.empty:
    st.info("Hesap yok.")
    st.stop()

sadece_supheli = st.toggle("Yalnız şüpheli / bot hesaplar", value=True)
liste = aday[aday.is_bot == True] if sadece_supheli else aday  # noqa: E712
etiket = {r.actor_id: f"{r.actor_id}  ·  {r.dataset_source}  ·  {r.cluster_id or 'kümesiz'}" for r in liste.itertuples()}
hesap = st.selectbox("Hesap", list(etiket), format_func=etiket.get)
if not hesap:
    st.stop()

a = sorgu("SELECT * FROM actors WHERE actor_id = %s", (hesap,)).iloc[0]
durum = {True: "şüpheli / bot", False: "insan"}.get(a.is_bot, "bilinmiyor")
st.subheader(f"{hesap}  —  {durum}")

c = st.columns(5)
c[0].metric("Platform", a.platform)
c[1].metric("Küme", a.cluster_id or "—")
c[2].metric("PageRank", "—" if a.pagerank_score is None else f"{a.pagerank_score:.2e}")
c[3].metric("Betweenness", "—" if a.betweenness_score is None else f"{a.betweenness_score:.2e}")
c[4].metric("Bot skoru (model)", "—" if a.get("bot_score") is None else f"{a.bot_score:.2f}",
            help="TwiBot-22 out-of-fold model olasılığı; performans iddiası değil.")

if tablo_var("altin_set"):
    g = sorgu("""SELECT kart_no, katman, alt_katman, son_etiket, cogunluk, belirsiz, belirsiz_neden
                 FROM altin_set WHERE actor_id = %s""", (hesap,))
    if not g.empty:
        r = g.iloc[0]
        st.info(f"Altın sette: **{r.kart_no}** · katman {r.katman}/{r.alt_katman} · etiket **{r.son_etiket}**"
                + (f" · belirsiz ({r.belirsiz_neden})" if r.belirsiz else "")
                + "  — LLM + insan konsensüsü")

sekme = st.tabs(["İçerikler", "Linkler", "Etkileşimler"])
with sekme[0]:
    d = sorgu("""SELECT created_at, content_type, engagement_score, text_content FROM contents
                 WHERE actor_id = %s ORDER BY created_at DESC NULLS LAST LIMIT 200""", (hesap,))
    d["text_content"] = d.text_content.map(lambda t: kisalt(t, 300))
    st.dataframe(d, hide_index=True, use_container_width=True)
with sekme[1]:
    d = sorgu("""SELECT created_at, domain, url_norm, is_shortener, threat_score, threat_domain FROM urls
                 WHERE actor_id = %s ORDER BY threat_score DESC, created_at DESC NULLS LAST LIMIT 300""", (hesap,))
    if not d.empty and (d.threat_score > 0).any():
        st.warning(f"{int((d.threat_score > 0).sum())} link MetaMask kara listesinde.")
    st.dataframe(d, hide_index=True, use_container_width=True)
with sekme[2]:
    d = sorgu("""SELECT 'giden' AS yon, interaction_type, target_actor_id AS diger, SUM(weight) AS agirlik
                 FROM interactions WHERE source_actor_id = %s AND target_actor_id IS NOT NULL GROUP BY 1, 2, 3
                 UNION ALL
                 SELECT 'gelen', interaction_type, source_actor_id, SUM(weight)
                 FROM interactions WHERE target_actor_id = %s GROUP BY 1, 2, 3
                 ORDER BY agirlik DESC LIMIT 300""", (hesap, hesap))
    st.dataframe(d, hide_index=True, use_container_width=True)
