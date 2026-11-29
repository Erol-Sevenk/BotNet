"""Mevcut PostgreSQL verisindeki hataları düzeltir (bir kez çalıştır).

1. actors: NaN graf skorları -> NULL (Erol'un boş bıraktığı değerler NaN yazılmıştı)
2. actors: Reddit'te is_bot = FALSE -> NULL ("şüpheli değil" ≠ "insan"; sözlük §7.8)
3. actors: split sütunu eklenir (TwiBot val/test ayrımı için)
4. cluster_summaries_*: küme kimliği sütunu kaybolmuştu -> yeniden yüklenir
5. Son durum raporu (NaN kalmadığını doğrular)

Kullanım (botnet-db klasöründe, Docker açıkken):  py db_duzelt.py
"""
import os

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

conn = baglan()
cur = conn.cursor()

# --- 1. NaN -> NULL ---
for sutun in ["pagerank_score", "betweenness_score"]:
    cur.execute(f"UPDATE actors SET {sutun} = NULL WHERE {sutun} = 'NaN'::double precision")
    print(f"[1] actors.{sutun}: {cur.rowcount} NaN -> NULL")
for tablo, sutun in [("urls", "threat_score")]:
    cur.execute(f"UPDATE {tablo} SET {sutun} = NULL WHERE {sutun} = 'NaN'::double precision")

# --- 2. Reddit is_bot FALSE -> NULL ---
cur.execute("UPDATE actors SET is_bot = NULL WHERE dataset_source = 'reddit_live' AND is_bot = FALSE")
print(f"[2] Reddit is_bot FALSE -> NULL: {cur.rowcount} satır")

# --- 3. split sütunu ---
cur.execute("ALTER TABLE actors ADD COLUMN IF NOT EXISTS split VARCHAR(20)")
print("[3] actors.split sütunu hazır (TwiBot pilotu yeniden yüklenince dolacak)")


# --- 4. Küme özet tabloları (index = küme kimliği) ---
def ozet_yukle(tablo, dosya):
    if not os.path.exists(dosya):
        print(f"[4] {dosya} yok, atlandı")
        return
    df = pd.read_parquet(dosya).reset_index()   # küme kimliği index'teydi
    tipler = []
    for c, t in df.dtypes.items():
        if pd.api.types.is_bool_dtype(t):
            st = "BOOLEAN"
        elif pd.api.types.is_integer_dtype(t):
            st = "BIGINT"
        elif pd.api.types.is_float_dtype(t):
            st = "DOUBLE PRECISION"
        else:
            st = "TEXT"
        tipler.append(f'"{c}" {st}')
    cur.execute(f"DROP TABLE IF EXISTS {tablo}")
    cur.execute(f"CREATE TABLE {tablo} ({', '.join(tipler)})")
    kolon = ", ".join(f'"{c}"' for c in df.columns)
    execute_values(cur, f"INSERT INTO {tablo} ({kolon}) VALUES %s", satirlar(df))
    print(f"[4] {tablo}: {len(df)} satır, sütunlar: {list(df.columns)}")


ozet_yukle("cluster_summaries_reddit", "kume_ozet_reddit.parquet")
ozet_yukle("cluster_summaries_t22", "supheli_kumeler_t22.parquet")

conn.commit()

# --- 5. Doğrulama ---
cur.execute("""
    SELECT dataset_source, COUNT(*) AS toplam,
           COUNT(pagerank_score) AS pagerank_dolu,
           COUNT(betweenness_score) AS betweenness_dolu,
           COUNT(cluster_id) AS kume_dolu,
           COUNT(*) FILTER (WHERE pagerank_score = 'NaN' OR betweenness_score = 'NaN') AS nan_kalan,
           COUNT(*) FILTER (WHERE is_bot) AS bot,
           COUNT(*) FILTER (WHERE is_bot = FALSE) AS insan
    FROM actors GROUP BY 1 ORDER BY 1
""")
print("\n=== actors son durum ===")
print("kaynak | toplam | pagerank | betweenness | küme | NaN | bot | insan")
for r in cur.fetchall():
    print(" | ".join(str(x) for x in r))

cur.close()
conn.close()
print("\n[OK] Düzeltmeler tamam.")
