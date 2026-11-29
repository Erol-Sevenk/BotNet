"""Sunum için güncel veritabanı çıktılarını metin olarak üretir (ekran görüntüsü yerine)."""
import os
from pg_ortak import baglan

os.makedirs("sunum_ciktilari", exist_ok=True)
conn = baglan(); cur = conn.cursor()


def yaz(ad, sql, baslik=None):
    cur.execute(sql)
    kol = [d.name for d in cur.description]
    rows = [["" if v is None else (f"{v:.6g}" if isinstance(v, float) else str(v)) for v in r] for r in cur.fetchall()]
    w = [max(len(k), *(len(r[i]) for r in rows)) if rows else len(k) for i, k in enumerate(kol)]
    out = []
    if baslik:
        out.append(baslik)
    out.append(" | ".join(k.center(w[i]) for i, k in enumerate(kol)))
    out.append("-+-".join("-" * x for x in w))
    out += [" | ".join(r[i].ljust(w[i]) for i in range(len(kol))) for r in rows]
    out.append(f"({len(rows)} rows)")
    open(f"sunum_ciktilari/{ad}.txt", "w", encoding="utf-8").write("\n".join(out))


yaz("pilot", """SELECT cluster_id, COUNT(*) AS hesap, COUNT(*) FILTER (WHERE is_bot) AS bot,
                       COUNT(*) FILTER (WHERE split='train') AS train, COUNT(*) FILTER (WHERE split='val') AS val,
                       COUNT(*) FILTER (WHERE split='test') AS test
                FROM actors WHERE dataset_source='twibot22' GROUP BY 1 ORDER BY 2 DESC""",
    "Seçilen şüpheli TwiBot-22 kümeleri (t22_pilot_v2):")
yaz("vektor", """SELECT dataset_source, COUNT(*) AS toplam, COUNT(embedding) AS vektorlu
                 FROM contents GROUP BY 1 ORDER BY 1""")
yaz("tablolar", """SELECT schemaname AS "Schema", tablename AS "Name", 'table' AS "Type", tableowner AS "Owner"
                   FROM pg_tables WHERE schemaname='public' ORDER BY 2""", "List of relations")
yaz("indeksler", """SELECT schemaname AS "Schema", indexname AS "Name", 'index' AS "Type", tablename AS "Table"
                    FROM pg_indexes WHERE schemaname='public' ORDER BY 4, 2""", "List of relations")
yaz("pagerank", """SELECT actor_id, cluster_id, pagerank_score, betweenness_score
                   FROM actors WHERE dataset_source='reddit_live' AND pagerank_score IS NOT NULL
                   ORDER BY pagerank_score DESC LIMIT 5""")
yaz("durum", """SELECT 'actors' AS tablo, COUNT(*) FILTER (WHERE dataset_source='reddit_live') AS reddit_live,
                       COUNT(*) FILTER (WHERE dataset_source='twibot22') AS twibot22,
                       COUNT(*) FILTER (WHERE pagerank_score = 'NaN') AS nan FROM actors
                UNION ALL SELECT 'contents', COUNT(*) FILTER (WHERE dataset_source='reddit_live'),
                       COUNT(*) FILTER (WHERE dataset_source='twibot22'), 0 FROM contents
                UNION ALL SELECT 'urls', COUNT(*) FILTER (WHERE dataset_source='reddit_live'),
                       COUNT(*) FILTER (WHERE dataset_source='twibot22'), 0 FROM urls
                UNION ALL SELECT 'urls (kara liste)', COUNT(*) FILTER (WHERE dataset_source='reddit_live' AND threat_score>0),
                       COUNT(*) FILTER (WHERE dataset_source='twibot22' AND threat_score>0), 0 FROM urls
                UNION ALL SELECT 'interactions', COUNT(*) FILTER (WHERE dataset_source='reddit_live'),
                       COUNT(*) FILTER (WHERE dataset_source='twibot22'), 0 FROM interactions""")
cur.close(); conn.close()
print("[OK] sunum_ciktilari/ yazıldı:", sorted(os.listdir("sunum_ciktilari")))
