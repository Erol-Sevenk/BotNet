"""TwiBot-22 pilotunu (v2: Erol'un ŞÜPHELİ kümeleri) PostgreSQL'e yükler.

Eski pilot (büyüklüğe göre seçilmiş 4 küme) silinir, yerine Colab'daki
colab_ortak_sema_v2 hücresinin ürettiği t22_pilot_v2 dosyaları yüklenir.

Hazırlık: Drive'daki 02_Veri/t22_pilot_v2 klasöründen 3 dosyayı
botnet-db/t22_pilot_v2/ içine indir.
Kullanım:  py t22_yukle.py   ardından   py vektorle.py
"""
import os

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, pg_sutunlari, satirlar

KLASOR = "t22_pilot_v2"
for f in ["t22_actors", "t22_contents", "t22_urls"]:
    yol = os.path.join(KLASOR, f + ".parquet")
    if not os.path.exists(yol):
        raise SystemExit(f"Eksik dosya: {yol} — önce Drive'dan indir.")

conn = baglan()
cur = conn.cursor()
cur.execute("ALTER TABLE actors ADD COLUMN IF NOT EXISTS split VARCHAR(20)")

# Eski TwiBot-22 pilotunu sil (sıra: önce bağımlı tablolar)
cur.execute("DELETE FROM urls WHERE dataset_source = 'twibot22'")
print(f"Eski twibot22 urls silindi: {cur.rowcount}")
cur.execute("DELETE FROM contents WHERE dataset_source = 'twibot22'")
print(f"Eski twibot22 contents silindi: {cur.rowcount}")
cur.execute("DELETE FROM actors WHERE dataset_source = 'twibot22'")
print(f"Eski twibot22 actors silindi: {cur.rowcount}")


def yukle(tablo, dosya, parca=2000):
    df = pd.read_parquet(dosya)
    ortak = [c for c in pg_sutunlari(cur, tablo) if c in df.columns]
    rows = satirlar(df[ortak])
    sql = f"INSERT INTO {tablo} ({', '.join(ortak)}) VALUES %s ON CONFLICT DO NOTHING"
    for i in range(0, len(rows), parca):
        execute_values(cur, sql, rows[i:i + parca])
    print(f"[{tablo}] {len(rows):,} satır ({len(ortak)} sütun)")


yukle("actors", os.path.join(KLASOR, "t22_actors.parquet"))
yukle("contents", os.path.join(KLASOR, "t22_contents.parquet"))
yukle("urls", os.path.join(KLASOR, "t22_urls.parquet"))

for ddl in [
    "CREATE INDEX IF NOT EXISTS idx_actors_cluster ON actors(cluster_id)",
    "CREATE INDEX IF NOT EXISTS idx_actors_pagerank ON actors(pagerank_score DESC)",
    "CREATE INDEX IF NOT EXISTS idx_actors_source ON actors(dataset_source)",
    "CREATE INDEX IF NOT EXISTS idx_contents_source ON contents(dataset_source)",
]:
    cur.execute(ddl)
conn.commit()

print("\n=== Son durum ===")
for tablo in ["actors", "contents", "urls"]:
    cur.execute(f"SELECT dataset_source, COUNT(*) FROM {tablo} GROUP BY 1 ORDER BY 1")
    print(tablo, dict(cur.fetchall()))
cur.execute("""
    SELECT split, COUNT(*), COUNT(*) FILTER (WHERE is_bot), COUNT(pagerank_score),
           COUNT(*) FILTER (WHERE pagerank_score = 'NaN')
    FROM actors WHERE dataset_source = 'twibot22' GROUP BY 1 ORDER BY 1
""")
print("\ntwibot22: split | hesap | bot | pagerank dolu | NaN")
for r in cur.fetchall():
    print(" | ".join(str(x) for x in r))

cur.close()
conn.close()
print("\n[OK] Şimdi yeni içerikleri vektörle:  py vektorle.py")
