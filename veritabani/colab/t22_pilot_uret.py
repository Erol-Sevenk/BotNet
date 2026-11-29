# TwiBot-22 pilot v2 — view'sız, yalnız yerel kopya ile (Drive'a rastgele okuma yok)
import os, re, time, shutil, subprocess, duckdb
from google.colab import drive
drive.mount('/content/drive')
t0 = time.time()

VERI = "/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri"
I = f"{VERI}/İŞLENMİŞ"
YEREL = "/content/veri"
OUT_DIR = f"{VERI}/t22_pilot_v2"
os.makedirs(OUT_DIR, exist_ok=True)

# contents view'ının TwiBot-22 kolunu ortak şemadan al
c0 = duckdb.connect(f"{VERI}/ORTAK_SEMA/ortak_sema.duckdb", read_only=True)
csql = c0.execute("SELECT sql FROM duckdb_views() WHERE view_name = 'contents'").fetchone()[0]
c_kolon = [r[0] for r in c0.execute("DESCRIBE contents").fetchall()]
c0.close()
print("contents sütunları:", c_kolon)
govde = csql[re.search(r"\bAS\b", csql, re.I).end():].strip().rstrip(";")
kollar = [k for k in re.split(r"\bUNION\s+ALL\b", govde, flags=re.I) if "twibot22" in k]
assert len(kollar) == 1, f"contents içinde {len(kollar)} twibot22 kolu bulundu:\n{csql}"
t22_contents_sql = kollar[0]
print("contents TwiBot-22 kolu:\n", t22_contents_sql.strip()[:800])

# 1) Gerekli dosyaları yerel diske kopyala (düz, sıralı okuma)
KOPYA = ["twibot22_temiz/tweet", "twibot22_temiz/tweet_url", "twibot22_temiz/user.parquet",
         "twibot22_temiz/label.parquet", "kisaltici.parquet"]
def kopyala(k, h):
    os.makedirs(os.path.dirname(h), exist_ok=True)
    if os.path.exists(h) and os.path.getsize(h) == os.path.getsize(k): return
    for d in range(3):
        r = subprocess.run(["cp", k, h], capture_output=True, text=True)
        if r.returncode == 0: return
        print("  !", os.path.basename(k), r.stderr.strip()[:200]); time.sleep(5)
    raise RuntimeError(k)
for g in KOPYA:
    k = f"{I}/{g}"
    if os.path.isdir(k):
        for kok, _, ds in os.walk(k):
            for d in ds: kopyala(os.path.join(kok, d), os.path.join(kok, d).replace(I, f"{YEREL}/İŞLENMİŞ"))
    else:
        kopyala(k, f"{YEREL}/İŞLENMİŞ/{g}")
    print(f"kopyalandı: {g} ({time.time()-t0:.0f} sn)")
for g in ["graf_skorlari_t22.parquet", "supheli_kumeler_t22.parquet"]:
    kopyala(f"{VERI}/GRAF_CIKTI/{g}", f"{YEREL}/GRAF_CIKTI/{g}")

L = f"{YEREL}/İŞLENMİŞ"; G = f"{YEREL}/GRAF_CIKTI"; T = f"{L}/twibot22_temiz"
t22_contents_sql = t22_contents_sql.replace(f"{I}/twibot22_temiz", T)
assert "/content/drive" not in t22_contents_sql, "contents kolu Drive'da başka dosyaya bakıyor:\n" + t22_contents_sql

con = duckdb.connect(); con.execute("SET TimeZone = 'UTC'")
kumeler = con.execute(f"SELECT kume, boyut, bot_orani_train FROM '{G}/supheli_kumeler_t22.parquet' ORDER BY 3 DESC, 2 DESC").df()
kl = ", ".join(f"'{k}'" for k in kumeler["kume"])
con.execute(f"""CREATE TEMP TABLE secili AS
    SELECT CAST(actor_id AS VARCHAR) AS actor_id, CAST(pagerank_score AS DOUBLE) AS pagerank_score,
           CAST(betweenness_score AS DOUBLE) AS betweenness_score, CAST(cluster_id AS VARCHAR) AS cluster_id
    FROM '{G}/graf_skorlari_t22.parquet' WHERE CAST(cluster_id AS VARCHAR) IN ({kl})""")
print(f"\n{len(kumeler)} şüpheli küme, seçilen hesap:", con.execute("SELECT COUNT(*) FROM secili").fetchone()[0])

O = "/content/pilot_out"; os.makedirs(O, exist_ok=True)
con.execute(f"""COPY (
    SELECT u.id AS actor_id, 'X' AS platform, 'twibot22' AS dataset_source, u.username, u.created_at,
           u.followers_count, u.following_count, u.tweet_count AS post_count,
           CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END AS is_bot,
           'ground_truth' AS label_type, l.split,
           s.pagerank_score, s.betweenness_score, s.cluster_id
    FROM '{T}/user.parquet' u LEFT JOIN '{T}/label.parquet' l USING (id)
    JOIN secili s ON s.actor_id = u.id
) TO '{O}/t22_actors.parquet' (FORMAT PARQUET)""")
print(f"actors bitti ({time.time()-t0:.0f} sn)")

con.execute(f"""COPY (
    SELECT * EXCLUDE (rn) FROM (
        SELECT c.*, ROW_NUMBER() OVER (PARTITION BY c.actor_id ORDER BY c.created_at DESC) AS rn
        FROM ({t22_contents_sql}) AS c({', '.join(c_kolon)}) JOIN secili s ON s.actor_id = CAST(c.actor_id AS VARCHAR))
    WHERE rn <= 20
) TO '{O}/t22_contents.parquet' (FORMAT PARQUET)""")
print(f"contents bitti ({time.time()-t0:.0f} sn)")

con.execute(f"""COPY (
    WITH kisa AS (
        SELECT url_norm, ANY_VALUE(hedef_url_norm) AS hedef_url_norm, ANY_VALUE(hedef_domain) AS hedef_domain
        FROM '{L}/kisaltici.parquet' WHERE durum = 'acildi' AND hedef_url_norm IS NOT NULL GROUP BY url_norm),
    ham AS (
        SELECT tweet_id AS content_id, author_id AS actor_id, url, url_norm, domain,
               kisaltici AS is_shortener, ic_link AS is_internal, retweet AS is_retweet, created_at
        FROM read_parquet('{T}/tweet_url/kaynak=*/data.parquet', hive_partitioning=true)
        WHERE author_id IN (SELECT actor_id FROM secili))
    SELECT h.content_id, h.actor_id, 'X' AS platform, 'twibot22' AS dataset_source, h.url,
           COALESCE(k.hedef_url_norm, h.url_norm) AS url_norm, h.url_norm AS url_norm_ham,
           COALESCE(k.hedef_domain, h.domain) AS domain, h.is_shortener,
           (k.hedef_url_norm IS NOT NULL) AS kisa_acildi, h.is_internal, h.is_retweet, h.created_at
    FROM ham h LEFT JOIN kisa k ON h.is_shortener AND k.url_norm = h.url_norm
) TO '{O}/t22_urls.parquet' (FORMAT PARQUET)""")
print(f"urls bitti ({time.time()-t0:.0f} sn)")

print("\n=== t22_pilot_v2 ===")
for f in ["t22_actors", "t22_contents", "t22_urls"]:
    shutil.copy(f"{O}/{f}.parquet", f"{OUT_DIR}/{f}.parquet")
    print(f"{f}.parquet: {con.execute(f'SELECT COUNT(*) FROM {chr(39)}{O}/{f}.parquet{chr(39)}').fetchone()[0]:,} satır -> Drive")
print(con.execute(f"SELECT split, COUNT(*) hesap, COUNT(*) FILTER (WHERE is_bot) bot, COUNT(*) FILTER (WHERE NOT is_bot) insan FROM '{O}/t22_actors.parquet' GROUP BY 1 ORDER BY 1").df().to_string(index=False))
print(f"\n[OK] Pilot v2 hazır. Toplam {time.time()-t0:.0f} sn")
