"""Faruk'un MetaMask tehdit skorunu urls.threat_score sütununa yazar.

Kaynak: Drive 02_Veri/İŞLENMİŞ/tehdit/metamask_url.parquet (yalnız eşleşen linkler).
Kural (Faruk): url_norm + platform ile eşle, threat_score = 1; tabloda olmayan link = 0.
Döngüsellik: Reddit zayıf etiketinin zararlı-link sinyali de MetaMask'tan gelir;
threat_score MODELE ÖZELLİK OLARAK VERİLMEZ, yalnız RAG / rapor için kullanılır.
Kullanım:  py tehdit_yukle.py
"""
import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

PLATFORM = {"reddit": "reddit_live", "twibot22": "twibot22", "bluesky": "bluesky_live"}

df = pd.read_parquet("tehdit/metamask_url.parquet")
print(f"metamask_url.parquet: {len(df):,} satır | sütunlar: {list(df.columns)}")
df["dataset_source"] = df["platform"].map(PLATFORM)
print(df.groupby("dataset_source").size().to_string())

conn = baglan()
cur = conn.cursor()
cur.execute("ALTER TABLE urls ADD COLUMN IF NOT EXISTS threat_source TEXT")
cur.execute("ALTER TABLE urls ADD COLUMN IF NOT EXISTS threat_domain TEXT")
cur.execute("CREATE TEMP TABLE tmp_tehdit (dataset_source TEXT, url_norm TEXT, domain TEXT, eslesen TEXT, skor DOUBLE PRECISION, kaynak TEXT)")
execute_values(cur, "INSERT INTO tmp_tehdit VALUES %s",
               satirlar(df[["dataset_source", "url_norm", "domain", "eslesen_alan_adi", "threat_score", "kaynak"]]))

cur.execute("UPDATE urls SET threat_score = 0, threat_source = NULL, threat_domain = NULL")
cur.execute("""UPDATE urls u SET threat_score = t.skor, threat_source = t.kaynak, threat_domain = t.eslesen
               FROM tmp_tehdit t
               WHERE u.dataset_source = t.dataset_source AND u.url_norm = t.url_norm""")
print(f"\nthreat_score = 1 yazılan link satırı: {cur.rowcount}")
cur.execute("CREATE INDEX IF NOT EXISTS idx_urls_threat ON urls(threat_score) WHERE threat_score > 0")
conn.commit()

cur.execute("""SELECT dataset_source, COUNT(*) AS link, COUNT(*) FILTER (WHERE threat_score > 0) AS kara_liste,
                      COUNT(DISTINCT actor_id) FILTER (WHERE threat_score > 0) AS yazar
               FROM urls GROUP BY 1 ORDER BY 1""")
print("\nkaynak | DB link | kara listede | yazar")
for r in cur.fetchall():
    print(" | ".join(map(str, r)))

# Bilgi: alan adı düzeyinde eşleşme (url_norm farklı ama alan adı kara listede)
cur.execute("""SELECT u.dataset_source, COUNT(*) FROM urls u
               WHERE u.threat_score = 0 AND EXISTS (SELECT 1 FROM tmp_tehdit t
                     WHERE t.dataset_source = u.dataset_source AND t.eslesen = u.domain)
               GROUP BY 1""")
ek = cur.fetchall()
print("\n(Bilgi) url_norm eşleşmeyip alan adı kara listede olan link:", ek or "yok")

cur.execute("""SELECT a.cluster_id, COUNT(*) AS link, COUNT(DISTINCT u.actor_id) AS yazar,
                      STRING_AGG(DISTINCT u.threat_domain, ', ') AS alan_adlari
               FROM urls u JOIN actors a USING (actor_id)
               WHERE u.threat_score > 0 GROUP BY 1 ORDER BY 3 DESC LIMIT 10""")
print("\nKara listeli link taşıyan kümeler (ilk 10): küme | link | yazar | alan adları")
for r in cur.fetchall():
    print(" | ".join(map(str, r)))
cur.close()
conn.close()
print("\n[OK] threat_score yüklendi (yalnız RAG/rapor için; modele özellik değil).")
