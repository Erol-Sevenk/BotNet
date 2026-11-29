"""Erol'un graf skorlarını PostgreSQL actors tablosuna işler (NaN-güvenli).

Erol dosyayı her yenilediğinde tekrar çalıştır: cluster_id kalıcı değil
(Leiden her çalıştırmada farklı numara verir; GRAF_CIKTI/README).
Kullanım:  py skor_guncelle.py                       (Reddit)
           py skor_guncelle.py graf_skorlari_t22.parquet   (TwiBot-22)
"""
import sys

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

dosya = sys.argv[1] if len(sys.argv) > 1 else "graf_skorlari_reddit.parquet"
df = pd.read_parquet(dosya)[["actor_id", "dataset_source", "pagerank_score",
                             "betweenness_score", "cluster_id"]]
df["cluster_id"] = df["cluster_id"].astype("string")
print(f"{dosya}: {len(df):,} satır | boş betweenness: {df.betweenness_score.isna().sum():,} "
      f"| boş pagerank: {df.pagerank_score.isna().sum():,}")

conn = baglan()
cur = conn.cursor()
cur.execute("ALTER TABLE actors ALTER COLUMN cluster_id TYPE VARCHAR")
cur.execute("""
    CREATE TEMP TABLE tmp_graf (
        actor_id VARCHAR, dataset_source VARCHAR,
        pagerank_score DOUBLE PRECISION, betweenness_score DOUBLE PRECISION,
        cluster_id VARCHAR)
""")
execute_values(cur, "INSERT INTO tmp_graf VALUES %s", satirlar(df), page_size=5000)

cur.execute("""
    UPDATE actors a
    SET pagerank_score = t.pagerank_score,
        betweenness_score = t.betweenness_score,
        cluster_id = t.cluster_id
    FROM tmp_graf t
    WHERE a.actor_id = t.actor_id AND a.dataset_source = t.dataset_source
""")
print(f"Güncellenen aktör: {cur.rowcount}")

cur.execute("""
    SELECT dataset_source, COUNT(*), COUNT(pagerank_score), COUNT(betweenness_score),
           COUNT(cluster_id),
           COUNT(*) FILTER (WHERE pagerank_score = 'NaN' OR betweenness_score = 'NaN')
    FROM actors GROUP BY 1 ORDER BY 1
""")
print("kaynak | toplam | pagerank | betweenness | küme | NaN (0 olmalı)")
for r in cur.fetchall():
    print(" | ".join(str(x) for x in r))

conn.commit()
cur.close()
conn.close()
