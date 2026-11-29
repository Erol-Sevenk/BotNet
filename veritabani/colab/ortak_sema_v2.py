# ============================================================
# ORTAK ŞEMA v2 — veri sözlüğüne göre düzeltilmiş view'lar
# Colab'da YENİ bir hücreye yapıştırıp çalıştır.
# Değişenler:
#   actors : TwiBot 'split', Cresci 'dis_test' sütunları eklendi;
#            Reddit'te is_bot artık yalnız şüpheliler için TRUE, diğerleri NULL
#            ("işaretlenmedi" ≠ "insan"; sözlük §7.8).
#   urls   : Bluesky url_*.parquet (Aralık dosyaları otomatik girer);
#            açılan kısa linkler kisaltici.parquet ile çözülür (§10);
#            is_internal (Reddit/Twitter iç linki) ve is_retweet bayrakları eklendi.
#   interactions : shared_url kenarlarından iç linkler, retweet'ler ve
#            açılamamış kısa linkler çıkarıldı (§4.8, §7.6, §9.2).
#   graph_scores : aynen (Erol'un iki dosyası).
# Sonra: TwiBot-22 pilotu, Erol'un ŞÜPHELİ kümelerinden yeniden çıkarılır.
# ============================================================
import os
import duckdb
from google.colab import drive

drive.mount('/content/drive')

VERI = "/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri"
I = f"{VERI}/İŞLENMİŞ"
DB_PATH = f"{VERI}/ORTAK_SEMA/ortak_sema.duckdb"
GRAF = f"{VERI}/GRAF_CIKTI"
OUT_DIR = f"{VERI}/t22_pilot_v2"
os.makedirs(OUT_DIR, exist_ok=True)

assert os.path.exists(DB_PATH), f"ortak_sema.duckdb bulunamadı: {DB_PATH}"
con = duckdb.connect(DB_PATH)
con.execute("SET TimeZone = 'UTC'")

# ---------- 1. ACTORS ----------
con.execute(f"""
CREATE OR REPLACE VIEW actors AS
SELECT
    a.author_id AS actor_id, 'Reddit' AS platform, 'reddit_live' AS dataset_source,
    CAST(NULL AS VARCHAR) AS username,
    COALESCE(hy.ilk_etkinlik, CAST(a.ilk AS TIMESTAMPTZ)) AS created_at,
    CAST(NULL AS BIGINT) AS followers_count, CAST(NULL AS BIGINT) AS following_count,
    (a.gonderi + a.yorum) AS post_count,
    CASE WHEN z.supheli THEN TRUE ELSE NULL END AS is_bot,   -- yalnız şüpheli işaretli
    'weak' AS label_type,
    CAST(NULL AS VARCHAR) AS split
FROM '{I}/reddit_temiz/author.parquet' a
LEFT JOIN '{I}/reddit_temiz/zayif_etiket.parquet' z USING (author_id)
LEFT JOIN '{I}/reddit_hesap_yasi.parquet' hy USING (author_id)

UNION ALL
SELECT
    author_id, 'Bluesky', 'bluesky_live', CAST(NULL AS VARCHAR), MIN(created_at),
    CAST(NULL AS BIGINT), CAST(NULL AS BIGINT), COUNT(*), CAST(NULL AS BOOLEAN),
    'unlabeled', CAST(NULL AS VARCHAR)
FROM read_parquet('{I}/bluesky/url_*.parquet')
GROUP BY author_id

UNION ALL
SELECT
    u.id, 'X', 'cresci17', u.username, u.created_at, u.followers_count, u.following_count,
    u.tweet_count,
    CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END,
    'ground_truth',
    CASE WHEN l.dis_test THEN 'dis_test' ELSE 'twibot_ortak' END
FROM '{I}/cresci17_temiz/user.parquet' u
LEFT JOIN '{I}/cresci17_temiz/label.parquet' l USING (id)

UNION ALL
SELECT
    u.id, 'X', 'twibot20', u.username, u.created_at, u.followers_count, u.following_count,
    u.tweet_count,
    CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END,
    'ground_truth', l.split
FROM '{I}/twibot20_temiz/user.parquet' u
LEFT JOIN '{I}/twibot20_temiz/label.parquet' l USING (id)

UNION ALL
SELECT
    u.id, 'X', 'twibot22', u.username, u.created_at, u.followers_count, u.following_count,
    u.tweet_count,
    CASE l.label WHEN 'bot' THEN TRUE WHEN 'human' THEN FALSE END,
    'ground_truth', l.split
FROM '{I}/twibot22_temiz/user.parquet' u
LEFT JOIN '{I}/twibot22_temiz/label.parquet' l USING (id);
""")

# ---------- 2. URLS ----------
con.execute(f"""
CREATE OR REPLACE VIEW urls AS
WITH kisa AS (   -- açılan kısa linkler (yalnız durum = 'acildi')
    SELECT url_norm, ANY_VALUE(hedef_url_norm) AS hedef_url_norm, ANY_VALUE(hedef_domain) AS hedef_domain
    FROM '{I}/kisaltici.parquet'
    WHERE durum = 'acildi' AND hedef_url_norm IS NOT NULL
    GROUP BY url_norm
),
ham AS (
    SELECT kaynak_id AS content_id, author_id AS actor_id, 'Reddit' AS platform,
           'reddit_live' AS dataset_source, url, url_norm, domain,
           kisaltici AS is_shortener, reddit_ici AS is_internal, FALSE AS is_retweet, created_at
    FROM '{I}/reddit_temiz/url.parquet'
    UNION ALL
    SELECT post_id, author_id, 'Bluesky', 'bluesky_live', url, url_norm, domain,
           kisaltici, FALSE, FALSE, created_at
    FROM read_parquet('{I}/bluesky/url_*.parquet')
    UNION ALL
    SELECT tweet_id, author_id, 'X', 'twibot22', url, url_norm, domain,
           kisaltici, ic_link, retweet, created_at
    FROM read_parquet('{I}/twibot22_temiz/tweet_url/kaynak=*/data.parquet', hive_partitioning=true)
)
SELECT
    h.content_id, h.actor_id, h.platform, h.dataset_source, h.url,
    COALESCE(k.hedef_url_norm, h.url_norm) AS url_norm,     -- açılmışsa hedef
    h.url_norm AS url_norm_ham,
    COALESCE(k.hedef_domain, h.domain) AS domain,
    h.is_shortener,
    (k.hedef_url_norm IS NOT NULL) AS kisa_acildi,
    h.is_internal, h.is_retweet, h.created_at
FROM ham h
LEFT JOIN kisa k ON h.is_shortener AND k.url_norm = h.url_norm
""")

# ---------- 3. INTERACTIONS ----------
con.execute(f"""
CREATE OR REPLACE VIEW interactions AS
SELECT source_id AS source_actor_id, target_id AS target_actor_id,
       CAST(NULL AS VARCHAR) AS target_url, relation AS interaction_type, weight,
       'Reddit' AS platform, 'reddit_live' AS dataset_source
FROM read_parquet('{I}/reddit_temiz/edge_turetilmis/relation=*/data.parquet', hive_partitioning=true)

UNION ALL   -- dış link paylaşımları (iç link, retweet, açılamamış kısa link hariç)
SELECT actor_id, CAST(NULL AS VARCHAR), url_norm, 'shared_url', 1::BIGINT, platform, dataset_source
FROM urls
WHERE dataset_source IN ('reddit_live', 'bluesky_live')
  AND NOT is_internal AND NOT is_retweet
  AND (NOT is_shortener OR kisa_acildi)

UNION ALL   -- TwiBot-20 takip (yön ham; Erol grafı kurarken follow'u ters çevirir)
SELECT source_id, target_id, CAST(NULL AS VARCHAR), relation, 1::BIGINT, 'X', 'twibot20'
FROM read_parquet(['{I}/twibot20_temiz/edge/relation=follow/data_0.parquet',
                   '{I}/twibot20_temiz/edge/relation=friend/data_0.parquet'], hive_partitioning=true)

UNION ALL
SELECT source_id, target_id, CAST(NULL AS VARCHAR), relation, weight, 'X', 'twibot22'
FROM read_parquet('{I}/twibot22_temiz/edge_turetilmis/relation=*/data.parquet', hive_partitioning=true)

UNION ALL   -- TwiBot-22 takip (yön ham; followers(x,y) = y, x'i takip ediyor)
SELECT source_id, target_id, CAST(NULL AS VARCHAR), relation, 1::BIGINT, 'X', 'twibot22'
FROM read_parquet(['{I}/twibot22_temiz/edge/relation=following/data_0.parquet',
                   '{I}/twibot22_temiz/edge/relation=followers/data_0.parquet'], hive_partitioning=true)
""")

# ---------- 4. GRAPH_SCORES ----------
con.execute(f"""
CREATE OR REPLACE VIEW graph_scores AS
SELECT CAST(actor_id AS VARCHAR) AS actor_id, CAST(dataset_source AS VARCHAR) AS dataset_source,
       CAST(pagerank_score AS DOUBLE) AS pagerank_score,
       CAST(betweenness_score AS DOUBLE) AS betweenness_score,
       CAST(cluster_id AS VARCHAR) AS cluster_id
FROM read_parquet('{GRAF}/graf_skorlari_t22.parquet')
UNION ALL
SELECT CAST(actor_id AS VARCHAR), CAST(dataset_source AS VARCHAR),
       CAST(pagerank_score AS DOUBLE), CAST(betweenness_score AS DOUBLE), CAST(cluster_id AS VARCHAR)
FROM read_parquet('{GRAF}/graf_skorlari_reddit.parquet')
""")

print("=== ACTORS (etiket dağılımı) ===")
print(con.execute("""
    SELECT dataset_source, COUNT(*) AS aktor,
           COUNT(*) FILTER (WHERE is_bot) AS bot,
           COUNT(*) FILTER (WHERE is_bot = FALSE) AS insan,
           COUNT(*) FILTER (WHERE is_bot IS NULL) AS etiketsiz
    FROM actors GROUP BY 1 ORDER BY 2 DESC""").df().to_string(index=False))

print("\n=== URLS (kısa link çözümü) ===")
print(con.execute("""
    SELECT dataset_source, COUNT(*) AS satir,
           COUNT(*) FILTER (WHERE is_shortener) AS kisa,
           COUNT(*) FILTER (WHERE kisa_acildi) AS kisa_acildi,
           COUNT(*) FILTER (WHERE is_internal) AS ic_link
    FROM urls GROUP BY 1""").df().to_string(index=False))

print("\n=== INTERACTIONS ===")
print(con.execute("""
    SELECT dataset_source, interaction_type, COUNT(*) AS adet
    FROM interactions GROUP BY 1, 2 ORDER BY 1, 3 DESC""").df().to_string(index=False))

# ---------- 5. TwiBot-22 pilotu: Erol'un ŞÜPHELİ kümeleri ----------
# supheli_kumeler_t22: train etiketlerinde bot oranı >= %50 olan kümeler (README)
kumeler = con.execute(f"""
    SELECT kume, boyut, bot_orani_train
    FROM '{GRAF}/supheli_kumeler_t22.parquet' ORDER BY bot_orani_train DESC, boyut DESC
""").df()
print("\n=== Seçilen şüpheli TwiBot-22 kümeleri ===")
print(kumeler.to_string(index=False))
kume_listesi = ", ".join(f"'{k}'" for k in kumeler["kume"])

con.execute(f"""
CREATE OR REPLACE TEMP TABLE secili AS
SELECT actor_id, pagerank_score, betweenness_score, cluster_id
FROM graph_scores
WHERE dataset_source = 'twibot22' AND cluster_id IN ({kume_listesi})
""")

con.execute(f"""
COPY (
    SELECT a.*, s.pagerank_score, s.betweenness_score, s.cluster_id
    FROM actors a JOIN secili s USING (actor_id)
    WHERE a.dataset_source = 'twibot22'
) TO '{OUT_DIR}/t22_actors.parquet' (FORMAT PARQUET)
""")
con.execute(f"""
COPY (
    SELECT * EXCLUDE (rn) FROM (
        SELECT c.*, ROW_NUMBER() OVER (PARTITION BY c.actor_id ORDER BY c.created_at DESC) AS rn
        FROM contents c JOIN secili s USING (actor_id)
        WHERE c.dataset_source = 'twibot22'
    ) WHERE rn <= 20
) TO '{OUT_DIR}/t22_contents.parquet' (FORMAT PARQUET)
""")
con.execute(f"""
COPY (
    SELECT u.* FROM urls u JOIN secili s USING (actor_id)
    WHERE u.dataset_source = 'twibot22'
) TO '{OUT_DIR}/t22_urls.parquet' (FORMAT PARQUET)
""")

print("\n=== t22_pilot_v2 ===")
for f in ["t22_actors", "t22_contents", "t22_urls"]:
    n = con.execute(f"SELECT COUNT(*) FROM '{OUT_DIR}/{f}.parquet'").fetchone()[0]
    print(f"{f}.parquet: {n:,} satır")
print(con.execute(f"""
    SELECT split, COUNT(*) AS hesap, COUNT(*) FILTER (WHERE is_bot) AS bot
    FROM '{OUT_DIR}/t22_actors.parquet' GROUP BY 1 ORDER BY 1""").df().to_string(index=False))

con.close()
print("\n[OK] Ortak şema v2 hazır. t22_pilot_v2 klasöründeki 3 dosyayı botnet-db'ye indir.")
