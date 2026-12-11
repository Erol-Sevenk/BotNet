import pandas as pd
import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, kisalt, sorgu, tablo_var

KIRMIZI, MAVI, GRI, TURUNCU, YESIL = "#E5534B", "#4C9AFF", "#8B949E", "#F0883E", "#3FB950"

st.title("Hesap detayı")
anlatim("""
**Ne gösterir:** Tek bir hesabın özeti, somut örnek göstermek için.

- **Üstteki kart:** hesabın durumu (kırmızı = şüpheli/bot, mavi = insan, gri = bilinmiyor), platformu, kümesi ve altın sette varsa LLM + insan konsensüs etiketi.
- **Sayı kutuları:** içerik ve link sayısı, kara listedeki link sayısı (varsa kırmızı uyarı), PageRank (yanıt ağındaki önemi; tespit göstergesi değil), betweenness (gruplar arası köprü olma), bot skoru (yalnız TwiBot-22, modelin 0–1 bot olasılığı), takipçi ve hesap yaşı (Reddit'te ilk görülen etkinlik tarihi).
- **Grafikler:** en çok paylaştığı alan adları (kırmızı = kara listede), zamana göre içerik sayısı ve en çok etkileştiği hesaplar.
- **Sekmeler:** içeriklerin ve linklerin ayrıntılı listesi.

**Anlatırken:** Şüpheli bir hesap seçin; kırmızı alan adları ve aynı günlerde yoğunlaşan gönderiler kampanya davranışını gösterir. "Yalnız şüpheli / bot hesaplar" anahtarını kapatınca tüm hesaplar listelenir.
""")

kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak)

aday = sorgu(f"""SELECT a.actor_id, a.dataset_source, a.is_bot, a.cluster_id FROM actors a
                 LEFT JOIN (SELECT actor_id, COUNT(*) AS kara FROM urls WHERE threat_score > 0 GROUP BY 1) u USING (actor_id)
                 WHERE {k.replace("dataset_source", "a.dataset_source")}
                 ORDER BY a.is_bot DESC NULLS LAST, COALESCE(u.kara, 0) DESC, a.pagerank_score DESC NULLS LAST""", p)
if aday.empty:
    st.info("Hesap yok.")
    st.stop()

sol, sag = st.columns([1, 3], vertical_alignment="bottom")
sadece_supheli = sol.toggle("Yalnız şüpheli / bot hesaplar", value=True)
liste = aday[aday.is_bot == True] if sadece_supheli else aday  # noqa: E712
etiket = {r.actor_id: f"{r.actor_id}  ·  {r.dataset_source}  ·  {r.cluster_id or 'kümesiz'}" for r in liste.itertuples()}
hesap = sag.selectbox("Hesap seç", list(etiket), format_func=etiket.get)
if not hesap:
    st.stop()

a = sorgu("""SELECT a.*,
                    PERCENT_RANK() OVER (PARTITION BY a.dataset_source ORDER BY a.pagerank_score) AS pr_yuzdelik
             FROM actors a WHERE a.dataset_source = (SELECT dataset_source FROM actors WHERE actor_id = %s)
                             AND a.pagerank_score IS NOT NULL""", (hesap,))
a = a[a.actor_id == hesap]
if a.empty:
    a = sorgu("SELECT *, NULL::float AS pr_yuzdelik FROM actors WHERE actor_id = %s", (hesap,))
a = a.iloc[0]

say = sorgu("""SELECT
                 (SELECT COUNT(*) FROM contents WHERE actor_id = %s) AS icerik,
                 (SELECT COUNT(*) FROM urls WHERE actor_id = %s) AS link,
                 (SELECT COUNT(*) FROM urls WHERE actor_id = %s AND threat_score > 0) AS kara""",
            (hesap, hesap, hesap)).iloc[0]

# ---------------- Hesap kartı ----------------
durum, renk = ("Bilinmiyor", "gray") if pd.isna(a.is_bot) else (("Şüpheli / bot", "red") if a.is_bot else ("İnsan", "blue"))
with st.container(border=True):
    st.markdown(f"### {hesap}")
    rozet = st.columns([1, 1, 1, 3])
    rozet[0].badge(durum, color=renk, icon=":material/flag:")
    rozet[1].badge(a.platform, color="gray", icon=":material/public:")
    rozet[2].badge(f"Küme {a.cluster_id}" if a.cluster_id else "Kümesiz", color="violet", icon=":material/bubble_chart:")
    if tablo_var("altin_set"):
        g = sorgu("""SELECT kart_no, son_etiket, belirsiz FROM altin_set WHERE actor_id = %s""", (hesap,))
        if not g.empty:
            r = g.iloc[0]
            g_renk = {"normal": "green", "koordineli": "orange", "dolandirici": "red"}.get(r.son_etiket, "gray")
            rozet[3].badge(f"Altın set {r.kart_no}: {r.son_etiket}" + (" (belirsiz)" if r.belirsiz else ""),
                           color=g_renk, icon=":material/verified:")
    if pd.isna(a.is_bot) and a.platform == "Reddit":
        st.caption("Bilinmiyor = zayıf etiket şüpheli demedi; insan olduğu anlamına gelmez.")

# ---------------- Sayı kutuları ----------------
c = st.columns(4)
c[0].metric("İçerik", f"{int(say.icerik):,}".replace(",", "."), border=True)
c[1].metric("Paylaşılan link", f"{int(say.link):,}".replace(",", "."), border=True)
c[2].metric("Kara listede link", int(say.kara), border=True,
            delta="kara liste alarmı" if say.kara else "temiz",
            delta_color="inverse" if say.kara else "off",
            help="MetaMask eth-phishing-detect eşleşmesi")
yuzde = a.get("pr_yuzdelik")
c[3].metric("PageRank", "—" if pd.isna(a.pagerank_score) else f"{a.pagerank_score:.2e}", border=True,
            delta=None if pd.isna(yuzde) else f"platformda üst %{max(1, round((1 - yuzde) * 100))}",
            delta_color="off", help="Yanıt ağındaki önemi. Şüpheli tespiti için kullanılmaz: şüpheliler ortalamadan daha az merkezi.")
c = st.columns(4)
c[0].metric("Betweenness", "—" if pd.isna(a.betweenness_score) else f"{a.betweenness_score:.2e}", border=True,
            help="Farklı gruplar arasında ne kadar köprü olduğu.")
c[1].metric("Bot skoru (model)", "—" if pd.isna(a.get("bot_score")) else f"{a.bot_score:.2f}", border=True,
            help="Yalnız TwiBot-22: modelin 0–1 bot olasılığı; performans iddiası değil.")
c[2].metric("Takipçi", "—" if pd.isna(a.followers_count) else f"{int(a.followers_count):,}".replace(",", "."), border=True)
reddit = str(a.get("platform", "")).lower() == "reddit"
c[3].metric("İlk görülme" if reddit else "Hesap açılışı",
            "—" if pd.isna(a.created_at) else a.created_at.strftime("%d.%m.%Y"), border=True,
            help="Reddit: hesabın bulunabilen ilk yorum/gönderi tarihi (Faruk'un hesap yaşı sorgusu)." if reddit
            else "TwiBot-22: hesabın açılış tarihi.")

# ---------------- Grafikler ----------------
sol, sag = st.columns(2)
with sol:
    st.subheader("Paylaştığı alan adları")
    alan = sorgu("""SELECT domain, COUNT(*) AS link, BOOL_OR(threat_score > 0) AS kara FROM urls
                    WHERE actor_id = %s AND domain IS NOT NULL GROUP BY 1 ORDER BY 3 DESC, 2 DESC LIMIT 10""", (hesap,))
    if alan.empty:
        st.info("Bu hesabın paylaştığı link yok.")
    else:
        alan["durum"] = alan.kara.map({True: "kara listede", False: "normal"})
        fig = px.bar(alan.iloc[::-1], x="link", y="domain", orientation="h", color="durum",
                     color_discrete_map={"kara listede": KIRMIZI, "normal": MAVI},
                     labels={"domain": "", "link": "link", "durum": ""})
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, use_container_width=True)
with sag:
    st.subheader("Zamana göre içerik")
    zaman = sorgu("""SELECT date_trunc('day', created_at)::date AS gun, content_type AS tur, COUNT(*) AS icerik
                     FROM contents WHERE actor_id = %s AND created_at IS NOT NULL GROUP BY 1, 2 ORDER BY 1""", (hesap,))
    if zaman.empty:
        st.info("Tarihli içerik yok.")
    else:
        fig = px.bar(zaman, x="gun", y="icerik", color="tur",
                     color_discrete_map={"comment": MAVI, "post": TURUNCU, "tweet": MAVI},
                     labels={"gun": "", "icerik": "içerik", "tur": ""})
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, use_container_width=True)

st.subheader("En çok etkileştiği hesaplar")
etk = sorgu("""SELECT x.diger, SUM(x.w) AS etkilesim, b.is_bot
               FROM (SELECT target_actor_id AS diger, weight AS w FROM interactions
                     WHERE source_actor_id = %s AND target_actor_id IS NOT NULL
                     UNION ALL
                     SELECT source_actor_id, weight FROM interactions WHERE target_actor_id = %s) x
               LEFT JOIN actors b ON b.actor_id = x.diger
               WHERE x.diger <> %s
               GROUP BY 1, 3 ORDER BY 2 DESC LIMIT 10""", (hesap, hesap, hesap))
if etk.empty:
    st.info("Pilot veride bu hesabın başka hesaplarla etkileşimi yok.")
else:
    etk["durum"] = etk.is_bot.map({True: "şüpheli / bot", False: "insan"}).fillna("bilinmiyor / pilot dışı")
    fig = px.bar(etk, x="diger", y="etkilesim", color="durum",
                 color_discrete_map={"şüpheli / bot": KIRMIZI, "insan": MAVI, "bilinmiyor / pilot dışı": GRI},
                 labels={"diger": "", "etkilesim": "etkileşim", "durum": ""},
                 category_orders={"diger": etk.diger.tolist()})
    fig.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)

# ---------------- Ayrıntılar ----------------
sekme = st.tabs([":material/article: İçerikler", ":material/link: Linkler"])
with sekme[0]:
    d = sorgu("""SELECT created_at AS tarih, content_type AS tur, text_content AS metin FROM contents
                 WHERE actor_id = %s ORDER BY created_at DESC NULLS LAST LIMIT 200""", (hesap,))
    d["metin"] = d.metin.map(lambda t: kisalt(t, 220))
    st.dataframe(d, hide_index=True, use_container_width=True,
                 column_config={"tarih": st.column_config.DatetimeColumn("tarih", format="DD.MM.YYYY HH:mm"),
                                "metin": st.column_config.TextColumn("metin", width="large")})
with sekme[1]:
    d = sorgu("""SELECT created_at AS tarih, domain AS alan_adi, threat_score > 0 AS kara_liste, url_norm AS adres
                 FROM urls WHERE actor_id = %s ORDER BY threat_score DESC, created_at DESC NULLS LAST LIMIT 300""",
              (hesap,))
    if not d.empty and d.kara_liste.any():
        st.error(f"{int(d.kara_liste.sum())} link MetaMask kara listesinde.", icon=":material/gpp_bad:")
    st.dataframe(d, hide_index=True, use_container_width=True,
                 column_config={"tarih": st.column_config.DatetimeColumn("tarih", format="DD.MM.YYYY HH:mm"),
                                "kara_liste": st.column_config.CheckboxColumn("kara liste"),
                                "adres": st.column_config.LinkColumn("adres", width="large")})
