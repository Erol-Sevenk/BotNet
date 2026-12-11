import networkx as nx
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from db import anlatim, kaynak_filtresi, kaynak_kosulu, sorgu

st.title("Ağ grafiği")
anlatim("""
**Ne gösterir:** Seçilen kümedeki hesapların **birbirleriyle nasıl bağlantılı** olduğu (interaktif; sürükleyip yakınlaştırabilirsiniz).

- **Düğüm (nokta) = hesap.** Kırmızı = şüpheli/bot, mavi = insan (TwiBot-22), gri = bilinmiyor. Büyük düğüm = yüksek PageRank.
- **Kenar (çizgi) = etkileşim** (yanıt, mention, retweet, ortak link). Üzerine gelince türü ve sayısı görünür.
- **Üst sayılar:** düğüm ve kenar sayısı, yoğunluk (olası bağlantıların ne kadarının var olduğu), bileşen (birbirinden kopuk parça sayısı).
- **"Küme dışı komşuları da göster":** kümenin dışarıdaki hesaplarla bağlantılarını da çizer (koyu gri küçük düğümler).

**Anlatırken:** Bu grafik kümenin içindeki yanıtlaşmayı gösterir: şüpheli hesapların hangi tartışmalarda, kimlerle iç içe olduğu. **Dikkat:** yanıt grafında merkezde olmak (büyük düğüm, yüksek PageRank) şüpheli olmak demek değil; şüpheliler PageRank'te ortalamadan bile *daha az* merkezi. Koordinasyonun asıl izi ortak link ve eş zamanlı paylaşım kenarlarında, tespit için merkeziliğe değil onlara bakılır.
""")
st.caption("Kümedeki hesaplar arası etkileşimler (yanıt, mention, retweet, ortak link...). "
           "Kırmızı = şüpheli/bot, mavi = insan, gri = bilinmiyor; boyut = PageRank.")
kaynak = kaynak_filtresi()
k, p = kaynak_kosulu(kaynak)
SECIM = bool(sorgu("""SELECT EXISTS (SELECT 1 FROM information_schema.columns
                                       WHERE table_name = 'actors' AND column_name = 'secim') AS v""").iloc[0, 0])
RS = "secim = 'kume_rastgele'" if SECIM else "FALSE"   # Faruk'un rastgele küme örneklemi (taraflı değil)

kumeler = sorgu(f"""SELECT cluster_id, COUNT(*) AS n, COUNT(*) FILTER (WHERE {RS}) AS r,
                           COUNT(*) FILTER (WHERE is_bot) AS s FROM actors
                    WHERE {k} AND cluster_id IS NOT NULL GROUP BY 1 HAVING COUNT(*) >= 2
                    ORDER BY s DESC, n DESC""", p)
if kumeler.empty:
    st.info("En az 2 hesaplı küme yok.")
    st.stop()

liste = kumeler.cluster_id.tolist()
onceki = st.session_state.get("secili_kume")
sol, sag = st.columns([2, 1])
kume = sol.selectbox("Küme", liste, index=liste.index(onceki) if onceki in liste else 0,
                     format_func=lambda c: (lambda r: f"{c}  ({r.n - r.r} pilot + {r.r} rastgele hesap)")(kumeler.set_index('cluster_id').loc[c]))
komsu = sag.toggle("Küme dışı komşuları da göster", value=False)

hesaplar = sorgu("SELECT actor_id, is_bot, pagerank_score FROM actors WHERE cluster_id = %s", (kume,))
ids = tuple(hesaplar.actor_id)
kosul = "(source_actor_id IN %s OR target_actor_id IN %s)" if komsu else "(source_actor_id IN %s AND target_actor_id IN %s)"
kenar = sorgu(f"""SELECT source_actor_id AS s, target_actor_id AS t, interaction_type AS tip, SUM(weight) AS w
                  FROM interactions WHERE target_actor_id IS NOT NULL AND {kosul}
                  GROUP BY 1, 2, 3 LIMIT 3000""", (ids, ids))

G = nx.DiGraph()
bilgi = hesaplar.set_index("actor_id")
for aid in hesaplar.actor_id:
    G.add_node(aid)
for r in kenar.itertuples():
    G.add_edge(r.s, r.t, tip=r.tip, w=float(r.w or 1))

c = st.columns(4)
c[0].metric("Düğüm", G.number_of_nodes())
c[1].metric("Kenar", G.number_of_edges())
c[2].metric("Yoğunluk", f"{nx.density(G):.3f}" if G.number_of_nodes() > 1 else "—")
c[3].metric("Bileşen", nx.number_weakly_connected_components(G) if G.number_of_nodes() else 0)

if G.number_of_edges() == 0:
    st.info("Bu kümede hesaplar arası kenar yok (pilot verisinde yalnız bir kısmı bulunuyor). "
            "Komşuları göstermeyi dene.")

net = Network(height="620px", width="100%", directed=True, bgcolor="#0E1117", font_color="#E6EDF3", cdn_resources="in_line")
net.barnes_hut(gravity=-6000, spring_length=120)
pr_max = max([v for v in hesaplar.pagerank_score if v is not None] or [1])
for n in G.nodes:
    if n in bilgi.index:
        b = bilgi.loc[n]
        renk = {True: "#E5534B", False: "#4C9AFF"}.get(b.is_bot, "#8B949E")
        boyut = 10 + 30 * ((b.pagerank_score or 0) / pr_max)
        net.add_node(n, label=n[-6:], title=f"{n}\nPageRank: {b.pagerank_score}", color=renk, size=boyut)
    else:
        net.add_node(n, label="", title=f"{n} (küme dışı)", color="#3A3F47", size=6)
for s, t, d in G.edges(data=True):
    net.add_edge(s, t, title=f"{d['tip']} ×{int(d['w'])}", value=d["w"], color="#6E7681")
components.html(net.generate_html(), height=640, scrolling=False)
