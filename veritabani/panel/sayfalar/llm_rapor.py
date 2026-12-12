import json

import pandas as pd
import plotly.express as px
import streamlit as st

from db import anlatim, kaynak_filtresi, kaynak_kosulu, kisalt, sorgu, tablo_var

SEVIYE_SIRA = ["yüksek", "orta", "düşük"]
SEVIYE_RENK = {"yüksek": "red", "orta": "orange", "düşük": "green"}
SEVIYE_HEX = {"yüksek": "#E5534B", "orta": "#F0A030", "düşük": "#3FB950"}
SEVIYE_ISARET = {"yüksek": "🔴", "orta": "🟠", "düşük": "🟢"}
KAYNAK_AD = {"reddit_live": "Reddit", "twibot22": "TwiBot-22"}

st.title("LLM ön değerlendirmesi")
anlatim("""
**Ne gösterir:** Faruk'un RAG hattının küme başına yazdığı raporlar. Kod her küme için sayıları hesaplayıp
**etiketsiz** bir kanıt paketi kurar (kümenin tamamının kartı, MetaMask özeti, hazır oranlar, tüm kümelerin
medyanları, Reddit'te yalnız *rastgele örneklem* hesaplarından içerik pasajları). Model paketi yorumlar,
doğrulayıcı her iddianın kaynağını ve sayısını denetler.

- **Seviye (düşük / orta / yüksek):** modelin ön değerlendirmesi. **Bot hükmü değil**, modele özellik olarak da verilmez.
- **Lehine / aleyhine:** her iddianın bir **kaynağı** var; ya bir içerik (gönderi / yorum) ya da paketteki bir alan.
  "Kaynak" düğmesine basınca o içerik ya da alanın değeri, açıklaması ve tüm kümelerin medyanı açılır.
- **Kapsam:** Reddit'te kartı olan 178 kümenin tamamı; TwiBot-22'de en az 3 val/test etiketli 270 koordinasyon kümesi
  (etiket yalnız küme seçiminde kullanıldı, pakete girmedi).

**Anlatırken:** Reddit'te yalnız `rd_k5_1` "yüksek" çıktı: 356 hesabın 71'i (%19,9) kara listeli alan adlarına
(switcher, flips) link paylaşmış; rastgele örneklem pasajlarında da bu platformların övüldüğü görülüyor.
Aleyhine kanıtlarda modelin masum açıklamaları da duruyor; rapor tek taraflı değil.

**Dikkat:** TwiBot'ta seviye ile gerçek bot oranı arasında zayıf-orta bir ilişki var (Spearman ρ = +0,25);
"düşük" diğerlerinden ayrışıyor, "orta" ile "yüksek" ayrışmıyor. Reddit'te bağımsız kör hakem 22 kümenin 21'inde
aynı seviyeyi verdi.
""")

if not tablo_var("kume_rapor"):
    st.info("RAG raporları henüz veritabanına yüklenmedi (rapor_yukle.py).")
    st.stop()

st.markdown(
    """<div style="padding:0.6rem 0.9rem;border-radius:0.5rem;border:1px solid #F0A03055;background:#F0A03014">
    <b>⚠️ LLM ön değerlendirmesi — bot hükmü değil.</b> Seviye, kanıt paketinin bir dil modeli tarafından
    yorumlanmasıdır; doğrulayıcıdan geçen raporlar gösterilir. Karar için kanıtlara ve altın sete bakın.</div>""",
    unsafe_allow_html=True)
st.write("")

kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak, "r.dataset_source")
r = sorgu(f"""
    SELECT r.kume, r.dataset_source, r.seviye, r.dogrulama, r.deneme, r.model, r.rapor, r.paket,
           (r.paket -> 'tam_kume' ->> 'hesap_sayisi')::int                                       AS hesap,
           (r.paket -> 'hazir_oranlar' ->> 'kara_listeli_alan_adina_link_paylasan_hesap_yuzde')::float AS kara_hesap_yuzde,
           r.rapor ->> 'topluluk'                                                                   AS topluluk,
           COALESCE(a.n, 0)                                                                         AS db_hesap
    FROM kume_rapor r
    LEFT JOIN (SELECT cluster_id, COUNT(*) AS n FROM actors GROUP BY 1) a ON a.cluster_id = r.kume
    WHERE {k}""", p)
if r.empty:
    st.info("Bu kaynak için rapor yok.")
    st.stop()
r["kaynak"] = r.dataset_source.map(KAYNAK_AD)

# ---------------- Özet: seviye dağılımı ----------------
ozet = r.groupby(["kaynak", "seviye"]).size().reset_index(name="kume")
sol, sag = st.columns([2, 3])
with sol:
    for ad, grup in ozet.groupby("kaynak"):
        say = dict(zip(grup.seviye, grup.kume))
        st.markdown(f"**{ad}** · {sum(say.values())} küme")
        c = st.columns(3)
        for i, sv in enumerate(SEVIYE_SIRA):
            c[i].metric(f"{SEVIYE_ISARET[sv]} {sv.capitalize()}", say.get(sv, 0), border=True)
with sag:
    fig = px.bar(ozet, y="kaynak", x="kume", color="seviye", orientation="h", text="kume",
                 category_orders={"seviye": SEVIYE_SIRA}, color_discrete_map=SEVIYE_HEX,
                 labels={"kume": "küme sayısı", "kaynak": "", "seviye": "seviye"})
    fig.update_traces(textfont_color="white", textposition="inside")
    fig.update_yaxes(categoryorder="array", categoryarray=["TwiBot-22", "Reddit"])
    fig.update_layout(height=230, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.25),
                      barmode="stack")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Model: {', '.join(sorted(r.model.dropna().unique()))} · doğrulamadan geçen: "
               f"{(r.dogrulama == 'gecti').sum()}/{len(r)} · ikinci denemede geçen: {(r.deneme > 1).sum()}")

# ---------------- Liste ----------------
st.subheader("Küme raporları", divider="gray")
f1, f2 = st.columns([2, 3])
seviyeler = f1.multiselect("Seviye", SEVIYE_SIRA, default=SEVIYE_SIRA)
ara = f2.text_input("Ara (küme kimliği ya da topluluk tanımı)", placeholder="ör. rd_k5_1, swap, airdrop")
liste = r[r.seviye.isin(seviyeler)].copy()
if ara:
    liste = liste[liste.kume.str.contains(ara, case=False, regex=False)
                  | liste.topluluk.fillna("").str.contains(ara, case=False, regex=False)]
liste["sira"] = liste.seviye.map({s: i for i, s in enumerate(SEVIYE_SIRA)})
liste = liste.sort_values(["sira", "kara_hesap_yuzde", "hesap"], ascending=[True, False, False])
liste["seviye_g"] = liste.seviye.map(lambda s: f"{SEVIYE_ISARET.get(s, '')} {s}")
liste["topluluk_k"] = liste.topluluk.map(lambda t: kisalt(t, 140))
if liste.empty:
    st.info("Filtreye uyan rapor yok.")
    st.stop()

secim = st.dataframe(
    liste[["kume", "kaynak", "seviye_g", "hesap", "kara_hesap_yuzde", "db_hesap", "topluluk_k"]],
    hide_index=True, use_container_width=True, height=320, on_select="rerun", selection_mode="single-row",
    column_config={
        "kume": "küme", "kaynak": "kaynak", "seviye_g": "LLM seviyesi",
        "hesap": st.column_config.NumberColumn("küme boyutu (tam)"),
        "kara_hesap_yuzde": st.column_config.NumberColumn(
            "kara listeli alan adına link paylaşan hesap %", format="%.1f",
            help="Kara listedeki bir alan adına en az bir link paylaşmış hesapların payı (tam küme). "
                 "Hesabın kendisi listede değil."),
        "db_hesap": st.column_config.NumberColumn("panelde hesap", help="Veritabanındaki (pilot + rastgele) hesap sayısı"),
        "topluluk_k": "topluluk"})
st.caption("Bir satıra tıklayınca raporu aşağıda açılır.")

satirlar = secim.selection.rows if secim and secim.selection else []
if satirlar:
    secili = liste.iloc[satirlar[0]].kume
elif st.session_state.get("rapor_kume") in set(liste.kume):
    secili = st.session_state["rapor_kume"]
else:
    secili = liste.iloc[0].kume
st.session_state["rapor_kume"] = secili
s = liste.set_index("kume").loc[secili]
rapor, paket = s.rapor or {}, s.paket or {}


# ---------------- Kaynak çözümleme ----------------
def _yol(obj, yol):
    for parca in yol.split("."):
        if isinstance(obj, str):
            try:
                obj = json.loads(obj)
            except ValueError:
                return None
        if isinstance(obj, dict) and parca in obj:
            obj = obj[parca]
        else:
            return None
    if isinstance(obj, str) and obj[:1] in "[{":
        try:
            return json.loads(obj)
        except ValueError:
            pass
    return obj


def _icerik(cid):
    for pas in paket.get("kanit_pasajlari") or []:
        if isinstance(pas, dict) and pas.get("content_id") == cid:
            return pas.get("metin"), "kanıt paketi (rastgele örneklem pasajı)"
    d = sorgu("SELECT text_content FROM contents WHERE content_id = %s", (cid,))
    return (d.iloc[0, 0], "veritabanı") if not d.empty else (None, None)


def kaynak_goster(kaynak_yolu: str):
    kaynak_yolu = str(kaynak_yolu or "")
    icerik_mi = kaynak_yolu.startswith(("r_post_", "r_comment_", "t_"))
    etiket = (":material/chat: içerik" if icerik_mi else ":material/data_object: " + kaynak_yolu.split(".")[-1])
    with st.popover(etiket, use_container_width=False):
        st.caption(f"Kaynak: `{kaynak_yolu}`")
        if icerik_mi:
            metin, nereden = _icerik(kaynak_yolu)
            if metin:
                st.markdown(f"> {kisalt(metin, 900)}")
                st.caption(f"Nereden: {nereden}")
            else:
                st.info("Bu içerik ne pakette ne veritabanında bulundu.")
            return
        deger = _yol(paket, kaynak_yolu)
        if isinstance(deger, list) and deger and isinstance(deger[0], dict):
            st.dataframe(pd.DataFrame(deger), hide_index=True, use_container_width=True)
        elif isinstance(deger, (dict, list)):
            st.json(deger, expanded=True)
        else:
            st.metric("Değer", "—" if deger is None else deger)
        alan = kaynak_yolu.split(".")[-1]
        aciklama = (paket.get("alan_aciklamalari") or {}).get(alan)
        if aciklama:
            st.caption(aciklama)
        if kaynak_yolu.startswith("tam_kume."):
            medyan = _yol(paket, "kiyas_medyan." + kaynak_yolu.split(".", 1)[1])
            if medyan is not None and not isinstance(medyan, (dict, list)):
                st.caption(f"Tüm kümelerin medyanı: **{medyan}**")


# ---------------- Rapor kartı ----------------
st.subheader(f"Rapor: {secili}", divider="gray")
with st.container(border=True):
    rozet = st.columns([1.2, 1, 1.2, 1.4, 2])
    rozet[0].badge(f"LLM seviyesi: {s.seviye}", color=SEVIYE_RENK.get(s.seviye, "gray"), icon=":material/psychology:")
    rozet[1].badge(s.kaynak, color="gray", icon=":material/public:")
    rozet[2].badge(f"{int(s.hesap):,} hesap".replace(",", ".") if pd.notna(s.hesap) else "boyut yok",
                   color="violet", icon=":material/groups:")
    rozet[3].badge("doğrulamadan geçti" + (f" ({int(s.deneme)}. deneme)" if s.deneme and s.deneme > 1 else ""),
                   color="green" if s.dogrulama == "gecti" else "red", icon=":material/fact_check:")
    if s.db_hesap:
        if rozet[4].button(f"Küme gezgininde aç ({int(s.db_hesap)} hesap)", icon=":material/bubble_chart:"):
            st.session_state["secili_kume"] = secili
            st.switch_page("sayfalar/kume_gezgini.py")
    st.markdown(f"**Topluluk.** {rapor.get('topluluk', '—')}")

sol, sag = st.columns(2)
for kolon, baslik, renk, anahtar in [(sol, "Şüphe lehine", "#E5534B", "lehine"), (sag, "Aleyhine / masum açıklamalar", "#3FB950", "aleyhine")]:
    with kolon:
        st.markdown(f"<h5 style='color:{renk};margin-bottom:0.3rem'>{baslik} ({len(rapor.get(anahtar) or [])})</h5>",
                    unsafe_allow_html=True)
        for iddia in rapor.get(anahtar) or []:
            with st.container(border=True):
                st.markdown(iddia.get("iddia", ""))
                kaynak_goster(iddia.get("kaynak"))
        if not rapor.get(anahtar):
            st.caption("Bu tarafta iddia yok.")

with st.container(border=True):
    st.markdown(f"{SEVIYE_ISARET.get(s.seviye, '')} **Sonuç: {s.seviye}.** {rapor.get('gerekce', '')}")

with st.expander(":material/inventory_2: Modele giden kanıt paketi (JSON)"):
    st.caption("Etiket, zayıf etiket ve bot skoru pakette yok (döngüsellik). TwiBot'ta tweet metni ve kullanıcı adı yok.")
    st.json(paket, expanded=1)

with st.expander(":material/compare_arrows: Panelle iki sayı farkı (Faruk'un notu)"):
    st.markdown("""
- **kara_link:** raporda kara listeyle eşleşen **tekil URL** sayısı; panelin diğer sayfaları ise **paylaşım satırı**
  sayıyor. Aynı linki 3 kez paylaşan hesap raporda 1, panelde 3 sayılır; iki sayı farklı çıkabilir.
- **kara_hesap:** kara listeli bir alan adına en az bir link paylaşmış hesap sayısı. **Hesabın kendisi listede değil.**
  Paketteki oranın adı `kara_listeli_alan_adina_link_paylasan_hesap_yuzde`.
- Raporlar kümenin **tamamından** hesaplanır; paneldeki pilot sayıları taraflıdır (bkz. Küme gezgini).
""")
