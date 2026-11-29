# ORTAK ŞEMA v2.1 — ağır view kollarını küçük ara tablolara bağla
#  - actors: Bluesky kolu her sorguda 490 MB'lık url dosyasını grupluyordu
#            -> ORTAK_SEMA/ara/bluesky_aktor.parquet (önceden hesaplanmış)
#  - urls  : kısa link CTE'si her sorguda kisaltici.parquet'i grupluyordu
#            -> ORTAK_SEMA/ara/kisa_acilan.parquet
# Bluesky'ye yeni url_*.parquet eklenince bu hücre yeniden çalıştırılmalı.
import os, time, subprocess, duckdb
from google.colab import drive
drive.mount('/content/drive')
t0 = time.time()

VERI = "/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri"
I = f"{VERI}/İŞLENMİŞ"
ARA = f"{VERI}/ORTAK_SEMA/ara"
DB = f"{VERI}/ORTAK_SEMA/ortak_sema.duckdb"
os.makedirs(ARA, exist_ok=True)
L = "/content/hafif"; os.makedirs(f"{L}/bluesky", exist_ok=True)

# 1) Girdileri yerel diske düz kopyala (Drive'a rastgele okuma yok)
for f in os.listdir(f"{I}/bluesky"):
    if f.startswith("url_") and f.endswith(".parquet"):
        subprocess.run(["cp", f"{I}/bluesky/{f}", f"{L}/bluesky/{f}"], check=True)
subprocess.run(["cp", f"{I}/kisaltici.parquet", f"{L}/kisaltici.parquet"], check=True)
print(f"kopya bitti ({time.time()-t0:.0f} sn)")

# 2) Ara tabloları üret (yerelde), Drive'a yaz
c = duckdb.connect(); c.execute("SET TimeZone = 'UTC'")
c.execute(f"""COPY (SELECT author_id, MIN(created_at) AS created_at, COUNT(*) AS post_count
              FROM read_parquet('{L}/bluesky/url_*.parquet') GROUP BY author_id)
              TO '{L}/bluesky_aktor.parquet' (FORMAT PARQUET)""")
c.execute(f"""COPY (SELECT url_norm, ANY_VALUE(hedef_url_norm) AS hedef_url_norm, ANY_VALUE(hedef_domain) AS hedef_domain
              FROM '{L}/kisaltici.parquet' WHERE durum = 'acildi' AND hedef_url_norm IS NOT NULL GROUP BY url_norm)
              TO '{L}/kisa_acilan.parquet' (FORMAT PARQUET)""")
for f in ["bluesky_aktor", "kisa_acilan"]:
    subprocess.run(["cp", f"{L}/{f}.parquet", f"{ARA}/{f}.parquet"], check=True)
    print(f, f"{c.execute(f'SELECT COUNT(*) FROM {chr(39)}{L}/{f}.parquet{chr(39)}').fetchone()[0]:,} satır")
c.close()

# 3) View'ları ara tablolara bağla
con = duckdb.connect(DB)
con.execute("SET TimeZone = 'UTC'")
con.execute(f"""
CREATE OR REPLACE VIEW actors AS
SELECT a.author_id AS actor_id, 'Reddit' AS platform, 'reddit_live' AS dataset_source,
       CAST(NULL AS VARCHAR) AS username,
       COALESCE(hy.ilk_etkinlik, CAST(a.ilk AS TIMESTAMPTZ)) AS created_at,
       CAST(NULL AS BIGINT) AS followers_count, CAST(NULL AS BIGINT) AS following_count,
       (a.gonderi + a.yorum) AS post_count,
       CASE WHEN z.supheli THEN TRUE ELSE NULL END AS is_bot,
       'weak' AS label_type, CAST(NULL AS VARCHAR) AS split
FROM '{I}/reddit_temiz/author.parquet' a
LEFT JOIN '{I}/reddit_temiz/zayif_etiket.parquet' z USING (author_id)
LEFT JOIN '{I}/reddit_hesap_yasi.parquet' hy USING (author_id)
UNION ALL
SELECT author_id, 'Bluesky', 'bluesky_live', CAST(NULL AS VARCHAR), created_at,
       CAST(NULL AS BIGINT), CAST(NULL AS BIGINT), post_count, CAST(NULL AS BOOLEAN),
       'unlabeled', CAST(NULL AS VARCHAR)
FROM '{ARA}/bluesky_aktor.parquet'
UNION ALL
SELECT u.id, 'X', 'cresci17', u.username, u.created_at, u.followers_count, u.following_count, u.tweet_count,
       CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END, 'ground_truth',
       CASE WHEN l.dis_test THEN 'dis_test' ELSE 'twibot_ortak' END
FROM '{I}/cresci17_temiz/user.parquet' u LEFT JOIN '{I}/cresci17_temiz/label.parquet' l USING (id)
UNION ALL
SELECT u.id, 'X', 'twibot20', u.username, u.created_at, u.followers_count, u.following_count, u.tweet_count,
       CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END, 'ground_truth', l.split
FROM '{I}/twibot20_temiz/user.parquet' u LEFT JOIN '{I}/twibot20_temiz/label.parquet' l USING (id)
UNION ALL
SELECT u.id, 'X', 'twibot22', u.username, u.created_at, u.followers_count, u.following_count, u.tweet_count,
       CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END, 'ground_truth', l.split
FROM '{I}/twibot22_temiz/user.parquet' u LEFT JOIN '{I}/twibot22_temiz/label.parquet' l USING (id)
""")
con.execute(f"""
CREATE OR REPLACE VIEW urls AS
WITH ham AS (
    SELECT kaynak_id AS content_id, author_id AS actor_id, 'Reddit' AS platform, 'reddit_live' AS dataset_source,
           url, url_norm, domain, kisaltici AS is_shortener, reddit_ici AS is_internal, FALSE AS is_retweet, created_at
    FROM '{I}/reddit_temiz/url.parquet'
    UNION ALL
    SELECT post_id, author_id, 'Bluesky', 'bluesky_live', url, url_norm, domain, kisaltici, FALSE, FALSE, created_at
    FROM read_parquet('{I}/bluesky/url_*.parquet')
    UNION ALL
    SELECT tweet_id, author_id, 'X', 'twibot22', url, url_norm, domain, kisaltici, ic_link, retweet, created_at
    FROM read_parquet('{I}/twibot22_temiz/tweet_url/kaynak=*/data.parquet', hive_partitioning=true)
)
SELECT h.content_id, h.actor_id, h.platform, h.dataset_source, h.url,
       COALESCE(k.hedef_url_norm, h.url_norm) AS url_norm, h.url_norm AS url_norm_ham,
       COALESCE(k.hedef_domain, h.domain) AS domain, h.is_shortener,
       (k.hedef_url_norm IS NOT NULL) AS kisa_acildi, h.is_internal, h.is_retweet, h.created_at
FROM ham h LEFT JOIN '{ARA}/kisa_acilan.parquet' k ON h.is_shortener AND k.url_norm = h.url_norm
""")
con.execute("CHECKPOINT")
print(f"view'lar güncellendi ({time.time()-t0:.0f} sn)")

# 4) Hız testi: önce takılan sorgu türü (yalnız TwiBot-22 + küçük hesap listesi)
t1 = time.time()
n = con.execute(f"""SELECT COUNT(*) FROM actors WHERE dataset_source = 'reddit_live' AND is_bot""").fetchone()[0]
print(f"test 1 — Reddit şüpheli: {n} ({time.time()-t1:.1f} sn)")
t1 = time.time()
print(con.execute("SELECT dataset_source, COUNT(*) FROM actors GROUP BY 1 ORDER BY 2 DESC").fetchall(),
      f"({time.time()-t1:.1f} sn)")
con.close()
print(f"\n[OK] Ortak şema v2.1 hazır. Toplam {time.time()-t0:.0f} sn")
