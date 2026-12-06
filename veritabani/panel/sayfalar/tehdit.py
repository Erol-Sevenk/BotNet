import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, sorgu

st.title("Tehdit / kara liste")
anlatim("""
**Ne gösterir:** Paylaşılan linklerden **MetaMask'ın kripto dolandırıcılık kara listesinde** olanlar (Faruk'un tehdit skoru çalışması).

- **Üst kartlar:** kara listedeki farklı alan adı, link ve bu linkleri paylaşan hesap sayısı.
- **Alan adları:** en çok paylaşılan dolandırıcılık alan adları; renk koyulaştıkça daha çok hesap paylaşıyor.
- **Kümeler:** kara liste linklerinin hangi kümelerde yoğunlaştığı.
- **Zaman içinde:** günlere göre dağılım (kampanyanın ne zaman aktif olduğu).
- **En çok yayan hesaplar:** en çok kara liste linki paylaşan hesaplar.

**Anlatırken:** Kara liste linklerinin Erol'un kampanya kümelerinde yoğunlaşması, graf analizi ile tehdit verisinin aynı kampanyayı gösterdiğini doğruluyor. **Dikkat:** zayıf etiketin "zararlı link" sinyali de MetaMask'tan geldiği için bu örtüşme bağımsız kanıt sayılmaz (döngüsellik); bağımsız doğrulama *Altın set* sayfasında. TwiBot-22'de kara liste eşleşmesi yok.
""")
st.caption("Kaynak: MetaMask eth-phishing-detect (Faruk). threat_score yalnız raporlama içindir, "
           "modele özellik olarak verilmez (Reddit zayıf etiketiyle döngüsel).")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak, "u.dataset_source")

alan = sorgu(f"""SELECT u.threat_domain AS alan_adi, COUNT(*) AS link, COUNT(DISTINCT u.actor_id) AS hesap,
                        MIN(u.created_at) AS ilk, MAX(u.created_at) AS son
                 FROM urls u WHERE {k} AND u.threat_score > 0 GROUP BY 1 ORDER BY 2 DESC""", p)
if alan.empty:
    st.info("Bu kaynakta kara listede link yok.")
    st.stop()

c = st.columns(3)
c[0].metric("Kara listede alan adı", len(alan))
c[1].metric("Link", int(alan.link.sum()))
c[2].metric("Hesap", int(sorgu(f"SELECT COUNT(DISTINCT actor_id) FROM urls u WHERE {k} AND threat_score > 0", p).iloc[0, 0]))

sol, sag = st.columns(2)
with sol:
    st.subheader("Alan adları")
    fig = px.bar(alan.head(15).iloc[::-1], x="link", y="alan_adi", orientation="h", color="hesap",
                 color_continuous_scale="Reds", labels={"alan_adi": "", "link": "link"})
    st.plotly_chart(fig, use_container_width=True)
with sag:
    st.subheader("Kümeler")
    kume = sorgu(f"""SELECT COALESCE(a.cluster_id, '(kümesiz)') AS kume, COUNT(*) AS link,
                            COUNT(DISTINCT u.actor_id) AS hesap, STRING_AGG(DISTINCT u.threat_domain, ', ') AS alan_adlari
                     FROM urls u JOIN actors a USING (actor_id)
                     WHERE {k} AND u.threat_score > 0 GROUP BY 1 ORDER BY 3 DESC LIMIT 20""", p)
    st.dataframe(kume, hide_index=True, use_container_width=True, height=440)

st.subheader("Zaman içinde")
zaman = sorgu(f"""SELECT date_trunc('day', u.created_at)::date AS gun, COUNT(*) AS link
                  FROM urls u WHERE {k} AND u.threat_score > 0 AND u.created_at IS NOT NULL
                  GROUP BY 1 ORDER BY 1""", p)
if not zaman.empty:
    st.plotly_chart(px.bar(zaman, x="gun", y="link", labels={"gun": "", "link": "kara listede link"}),
                    use_container_width=True)

st.subheader("En çok yayan hesaplar")
hesap = sorgu(f"""SELECT u.actor_id, a.cluster_id, a.is_bot, COUNT(*) AS link,
                         STRING_AGG(DISTINCT u.threat_domain, ', ') AS alan_adlari
                  FROM urls u JOIN actors a USING (actor_id)
                  WHERE {k} AND u.threat_score > 0 GROUP BY 1, 2, 3 ORDER BY 4 DESC LIMIT 50""", p)
st.dataframe(hesap, hide_index=True, use_container_width=True)
