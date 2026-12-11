import pandas as pd
import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, sorgu, tablo_var

st.title("Altın set ve erken uyarı")
anlatim("""
**Ne gösterir:** Kurallarımızın ne kadar isabetli olduğu (altın set) ve şüpheli kümeleri otomatik işaretleyen **erken uyarı** mekanizması.

**Altın set (Faruk):** 293 hesap; üç LLM (Claude, Gemini, GLM) ayrı ayrı etiketledi, son etiket çoğunluk oyu; 30 kartı Faruk elle kontrol etti.

- **Halka grafik:** etiket dağılımı (normal, koordineli, dolandırıcı, karar yok, otomatik ama zararsız).
- **Zayıf etiket × altın set tablosu:** zayıf etiketin şüpheli dediği hesapların altın sette de şüpheli çıkıp çıkmadığı. **Ham isabet (precision)** = şüpheli dediklerimizin doğru çıkma oranı.
- **Katman tablosu:** her örnekleme grubunda (Y = zayıf etiket şüpheli, S = tek sinyalli, R = rastgele) ağırlıklı şüpheli oranı. R katmanında şüpheli neredeyse hiç çıkmaması, kuralların rastgele hesapları yanlışlıkla işaretlemediğini gösterir.

**Erken uyarı:** kümeler, seçilen eşikleri (kümenin **tamamındaki** şüpheli oranı, pilottaki kara liste link sayısı, en az pilot hesap) aşarsa listelenir. Oran bilerek pilottan değil tam kümeden hesaplanır: pilot şüpheli ağırlıklı seçildiği için oranı şişirir. Eşikler ekranda değiştirilebilir; yeni veri geldiğinde yeni kampanyaları erkenden yakalamak için.

**Anlatırken:** "Zayıf etiketimizin şüpheli dediği hesapların büyük çoğunluğu bağımsız altın sette de şüpheli çıktı; yani kurallarımız isabetli. Ama kaçırdığı şüpheliler de var (zayıf etiket boş, altın set şüpheli satırı); bu yüzden graf analizi ve erken uyarı ile tamamlıyoruz."
""")
kaynak = kaynak_filtresi()

# ---------------- Altın set ----------------
st.header("Altın set", divider=True)
if not tablo_var("altin_set"):
    st.info("altin_set tablosu yüklenmemiş (altin_yukle.py).")
else:
    st.caption("293 kart; etiketler LLM (Claude, Gemini, GLM) çoğunluk oyu + 30 kartta insan referansı. "
               "'Gerçek' değil, 'LLM + insan konsensüsü' olarak okunmalı. Oranlar katman ağırlığıyla; belirsiz kartlar hariç.")
    d = sorgu("""SELECT son_etiket, COUNT(*) AS kart FROM altin_set GROUP BY 1 ORDER BY 2 DESC""")
    k = sorgu("""SELECT katman, alt_katman, COUNT(*) AS kart,
                        COUNT(*) FILTER (WHERE supheli) AS supheli_kart,
                        ROUND((COALESCE(SUM(agirlik) FILTER (WHERE supheli), 0) / NULLIF(SUM(agirlik), 0))::numeric, 3) AS agirlikli_supheli_orani
                 FROM altin_set WHERE NOT belirsiz GROUP BY 1, 2 ORDER BY 1, 2""")
    m = sorgu("""SELECT
                   COUNT(*) FILTER (WHERE a.is_bot AND g.supheli)            AS ikisi_supheli,
                   COUNT(*) FILTER (WHERE a.is_bot AND g.supheli = FALSE)    AS zayif_supheli_altin_normal,
                   COUNT(*) FILTER (WHERE a.is_bot IS NULL AND g.supheli)    AS zayif_bos_altin_supheli,
                   COUNT(*) FILTER (WHERE a.is_bot IS NULL AND g.supheli = FALSE) AS ikisi_normal
                 FROM altin_set g JOIN actors a USING (actor_id) WHERE NOT g.belirsiz""").iloc[0]
    sol, sag = st.columns(2)
    with sol:
        st.plotly_chart(px.pie(d, names="son_etiket", values="kart", hole=0.5, color="son_etiket", color_discrete_map={"normal": "#4C9AFF", "koordineli": "#F0883E", "dolandirici": "#E5534B", "karar_yok": "#8B949E", "otomatik_zararsiz": "#3FB950"}), use_container_width=True)
    with sag:
        st.markdown("**Zayıf etiket × altın set** (belirsiz hariç)")
        st.dataframe({"": ["zayıf: şüpheli", "zayıf: boş"],
                      "altın: şüpheli": [m.ikisi_supheli, m.zayif_bos_altin_supheli],
                      "altın: normal": [m.zayif_supheli_altin_normal, m.ikisi_normal]},
                     hide_index=True, use_container_width=True)
        tp, fp = m.ikisi_supheli, m.zayif_supheli_altin_normal
        if tp + fp:
            st.metric("Zayıf etiketin ham isabeti (precision)", f"{tp / (tp + fp):.2f}",
                      help="Ağırlıksız ham oran; rapordaki ağırlıklı değerle aynı değildir.")
    st.markdown("**Katman bazında şüpheli oranı**")
    st.dataframe(k, hide_index=True, use_container_width=True,
                 column_config={"agirlikli_supheli_orani": st.column_config.ProgressColumn(
                     "ağırlıklı şüpheli oranı", min_value=0, max_value=1, format="%.3f")})

# ---------------- Erken uyarı ----------------
st.header("Erken uyarı", divider=True)
st.caption("Kural tabanlı: eşikleri aşan kümeler işaretlenir. Eşikler ekipçe belirlenecek; buradaki değerler başlangıç önerisi.")
c = st.columns(4)
esik_oran = c[0].slider("Şüpheli oranı (tam küme) ≥", 0.0, 1.0, 0.1, 0.05)
esik_kara = c[1].number_input("Kara liste link ≥", 0, 1000, 1)
esik_hesap = c[2].number_input("En az pilot hesap", 1, 1000, 3)
kural = c[3].radio("Kural", ["iki koşul da", "herhangi biri"], horizontal=False)

kk, kp = kaynak_kosulu(kaynak, "a.dataset_source")
SECIM = bool(sorgu("""SELECT EXISTS (SELECT 1 FROM information_schema.columns
                                       WHERE table_name = 'actors' AND column_name = 'secim') AS v""").iloc[0, 0])
RS = "a.secim = 'kume_rastgele'" if SECIM else "FALSE"   # Faruk'un rastgele küme örneklemi (taraflı değil)
ku = sorgu(f"""
    SELECT a.cluster_id AS kume, a.dataset_source AS kaynak, COUNT(*) FILTER (WHERE NOT {RS}) AS hesap,
           COUNT(*) FILTER (WHERE a.is_bot AND NOT {RS}) AS supheli,
           COALESCE(SUM(u.kara) FILTER (WHERE NOT {RS}), 0) AS kara_link,
           MAX(u.son_link) FILTER (WHERE NOT {RS}) AS son_kara_link,
           COALESCE(SUM(u.kara) FILTER (WHERE {RS}), 0) AS rastgele_kara_link
    FROM actors a
    LEFT JOIN (SELECT actor_id, COUNT(*) FILTER (WHERE threat_score > 0) AS kara,
                      MAX(created_at) FILTER (WHERE threat_score > 0) AS son_link
               FROM urls GROUP BY 1) u USING (actor_id)
    WHERE {kk} AND a.cluster_id IS NOT NULL GROUP BY 1, 2
""", kp)
if ku.empty:
    st.info("Küme yok.")
    st.stop()
ku = ku.rename(columns={"hesap": "pilot_hesap", "supheli": "pilot_supheli", "kara_link": "pilot_kara_link"})
# Oran kümenin tamamından (Erol'un grafı); pilot alt kümesi taraflı (şüpheli ve altın set ağırlıklı).
tam = []
if tablo_var("cluster_summaries_reddit"):
    tam.append(sorgu("SELECT cluster_id AS kume, boyut AS kume_boyutu, supheli AS kume_supheli, "
                     "boyut AS payda FROM cluster_summaries_reddit"))
if tablo_var("cluster_summaries_t22"):
    tam.append(sorgu("SELECT kume, boyut AS kume_boyutu, bot_train AS kume_supheli, "
                     "n_train AS payda FROM cluster_summaries_t22"))
if tam:
    ku = ku.merge(pd.concat(tam, ignore_index=True), on="kume", how="left")
else:
    ku = ku.assign(kume_boyutu=None, kume_supheli=None, payda=None)
ku["supheli_orani"] = (pd.to_numeric(ku.kume_supheli) / pd.to_numeric(ku.payda)).round(3)
ku = ku.drop(columns="payda")
a = ku.supheli_orani >= esik_oran
b = ku.pilot_kara_link >= esik_kara
uyari = ku[(ku.pilot_hesap >= esik_hesap) & ((a & b) if kural == "iki koşul da" else (a | b))]
uyari = uyari.sort_values(["pilot_kara_link", "supheli_orani"], ascending=False)

if uyari.empty:
    st.success("Eşikleri aşan küme yok.")
else:
    st.error(f"{len(uyari)} küme eşikleri aşıyor.")
    st.dataframe(uyari, hide_index=True, use_container_width=True,
                 column_config={"supheli_orani": st.column_config.ProgressColumn("şüpheli oranı (tam küme)", min_value=0, max_value=1)})
    st.caption("Şüpheli oranı kümenin tamamından (Erol'un grafı; TwiBot-22'de eğitim etiketli hesaplar). "
               "Pilot sütunları veritabanındaki taraflı alt kümedir.")
