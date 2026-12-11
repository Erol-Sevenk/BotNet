"""Faruk'un isteği (11 Aralık): taraflı olmayan rastgele küme örneklemi.

Kartı olan 178 Reddit kümesinin her birinden, mevcut pilot dışından, sabit tohumla (20261211)
10 rastgele hesap = 1.780 hesap; içerikleri, linkleri ve türetilmiş kenarlarıyla yüklenir.
actors.secim sütunu: mevcut hesaplar 'pilot', yeniler 'kume_rastgele'.
RAG kanıt paketindeki içerik örnekleri yalnız 'kume_rastgele' hesaplardan alınır.

Girdi: rastgele/ klasörü (Claude hazırladı; seçim kuralı rastgele/secim.json'da).
Tekrar çalıştırmak güvenlidir: önce bu hesapların eski satırları silinir, sonra yazılır.
Kullanım:  py rastgele_yukle.py   (sonra tehdit_yukle.py ve vektorle.py)
"""
import json

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

K = "rastgele/"
KAYNAK, PLATFORM = "reddit_live", "Reddit"
TIPLER = ["yanit", "bahis", "co_url", "es_zamanli", "reddit_bluesky"]
conn = baglan()
cur = conn.cursor()


def say(sql, p=()):
    cur.execute(sql, p)
    return cur.fetchone()


print("Seçim kuralı:", json.load(open(K + "secim.json", encoding="utf-8"))["kural"])

# 0) secim sütunu
cur.execute("ALTER TABLE actors ADD COLUMN IF NOT EXISTS secim VARCHAR(20)")
cur.execute("UPDATE actors SET secim = 'pilot' WHERE secim IS NULL")
cur.execute("CREATE INDEX IF NOT EXISTS idx_actors_secim ON actors (secim)")

a = pd.read_parquet(K + "aktor.parquet")
ids = a.actor_id.tolist()
cakisan = say("SELECT COUNT(*) FROM actors WHERE actor_id = ANY(%s) AND secim = 'pilot'", (ids,))[0]
if cakisan:
    raise SystemExit(f"HATA: {cakisan} hesap zaten pilotta; seçim dosyası eski olabilir. Hiçbir şey değişmedi.")

# 1) Önceki çalıştırmanın satırlarını temizle (yalnız bu hesaplara ait olanlar)
cur.execute("""DELETE FROM interactions WHERE dataset_source = %s AND interaction_type = ANY(%s)
               AND (source_actor_id = ANY(%s) OR target_actor_id = ANY(%s))
               AND source_actor_id NOT IN (SELECT actor_id FROM actors WHERE secim = 'pilot')
               AND COALESCE(target_actor_id, '') NOT IN (SELECT actor_id FROM actors WHERE secim = 'pilot')""",
            (KAYNAK, TIPLER, ids, ids))
cur.execute("DELETE FROM interactions WHERE interaction_type = 'shared_url' AND source_actor_id = ANY(%s)", (ids,))
cur.execute("DELETE FROM urls WHERE actor_id = ANY(%s)", (ids,))
cur.execute("DELETE FROM contents WHERE actor_id = ANY(%s)", (ids,))
cur.execute("DELETE FROM actors WHERE actor_id = ANY(%s)", (ids,))

once = say(f"""SELECT COUNT(*), (SELECT COUNT(*) FROM contents WHERE dataset_source='{KAYNAK}'),
                      (SELECT COUNT(*) FROM urls WHERE dataset_source='{KAYNAK}'),
                      (SELECT COUNT(*) FROM interactions WHERE dataset_source='{KAYNAK}')
               FROM actors WHERE dataset_source='{KAYNAK}'""")
print("ÖNCE  (Reddit hesap, içerik, link, etkileşim):", once)

# 2) Hesaplar (zayıf etikette hiçbiri şüpheli değil -> is_bot NULL)
h = pd.DataFrame({"actor_id": a.actor_id, "platform": PLATFORM, "kaynak": KAYNAK, "created_at": a.ilk_etkinlik,
                  "post_count": a.post_count, "label_type": "weak", "pr": a.pagerank_score,
                  "bt": a.betweenness_score, "kume": a.cluster_id, "secim": "kume_rastgele"})
execute_values(cur, """INSERT INTO actors (actor_id, platform, dataset_source, created_at, post_count, label_type,
                       pagerank_score, betweenness_score, cluster_id, secim) VALUES %s""", satirlar(h), page_size=2000)

# 3) İçerikler
c = pd.read_parquet(K + "icerik.parquet")
c.insert(2, "platform", PLATFORM)
c.insert(3, "dataset_source", KAYNAK)
execute_values(cur, """INSERT INTO contents (content_id, actor_id, platform, dataset_source, content_type,
                       text_content, created_at, engagement_score) VALUES %s
                       ON CONFLICT (content_id) DO NOTHING""", satirlar(c), page_size=2000)

# 4) Linkler + shared_url
u = pd.read_parquet(K + "link.parquet")
u.insert(2, "platform", PLATFORM)
u.insert(3, "dataset_source", KAYNAK)
execute_values(cur, """INSERT INTO urls (content_id, actor_id, platform, dataset_source, url, url_norm, domain,
                       is_shortener, created_at) VALUES %s""", satirlar(u), page_size=2000)
su = pd.DataFrame({"s": u.actor_id, "d": u.domain, "t": "shared_url", "w": 1, "p": PLATFORM, "k": KAYNAK})
execute_values(cur, """INSERT INTO interactions (source_actor_id, target_url, interaction_type, weight,
                       platform, dataset_source) VALUES %s""", satirlar(su), page_size=2000)

# 5) Türetilmiş kenarlar (en az bir ucu yeni hesapta, hiçbir ucu pilotta olmayanlar;
#    pilot uçlu kenarlar Kasım yüklemesinde zaten var)
e = pd.read_parquet(K + "kenar.parquet")
ek = pd.DataFrame({"s": e.source_id, "d": e.target_id, "t": e.tip, "w": e.weight, "p": PLATFORM, "k": KAYNAK})
execute_values(cur, """INSERT INTO interactions (source_actor_id, target_actor_id, interaction_type, weight,
                       platform, dataset_source) VALUES %s""", satirlar(ek), page_size=5000)
conn.commit()

sonra = say(f"""SELECT COUNT(*), (SELECT COUNT(*) FROM contents WHERE dataset_source='{KAYNAK}'),
                       (SELECT COUNT(*) FROM urls WHERE dataset_source='{KAYNAK}'),
                       (SELECT COUNT(*) FROM interactions WHERE dataset_source='{KAYNAK}')
                FROM actors WHERE dataset_source='{KAYNAK}'""")
print("SONRA (Reddit hesap, içerik, link, etkileşim):", sonra)
cur.execute("SELECT secim, dataset_source, COUNT(*), COUNT(*) FILTER (WHERE is_bot) FROM actors GROUP BY 1, 2 ORDER BY 1, 2")
print("secim | kaynak | hesap | şüpheli/bot")
for r in cur.fetchall():
    print(" | ".join(map(str, r)))
print("Rastgele örneklemli küme:", say("SELECT COUNT(DISTINCT cluster_id) FROM actors WHERE secim = 'kume_rastgele'")[0])
print("Vektörsüz içerik (vektorle.py dolduracak):", say("SELECT COUNT(*) FROM contents WHERE embedding IS NULL")[0])
cur.close()
conn.close()
print("[OK] Rastgele küme örneklemi yüklendi.")
