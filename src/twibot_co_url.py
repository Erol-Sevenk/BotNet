"""TwiBot-22 türetilmiş kenarlar: Co-URL ve eş zamanlı paylaşım (plan: docs/plans/2026-10-30-co-url.md).

Girdi: <temiz>/tweet_url/ (twibot_tweets.py tw22) + label.parquet.
Aday satırlar: iç link, kısaltıcı (ek marka kısaltıcıları dahil), retweet ve ana sayfa linkleri dışarıda. Link × hesap
tablosunda hesabın o linki ilk paylaşma zamanı; yalnız 2 ≤ k ≤ 100 hesabın paylaştığı linkler.
      <temiz>/edge_turetilmis/relation=co_url/data.parquet      source_id < target_id, weight = ortak link sayısı
      <temiz>/edge_turetilmis/relation=es_zamanli/data.parquet  ilk paylaşımları koordinasyon aralığı içinde olan
                                                                ortak link sayısı (co_url çiftlerinin alt kümesi)
      <temiz>/edge_turetilmis/kontrol.json                      filtre sayıları, aralık, train etiketli değerlendirme
Koordinasyon aralığı: 2 ≤ k ≤ 100 linklerde ilk ve ikinci hesabın ilk paylaşımı arasındaki süre; q = 0,1 dilimi.
Değerlendirme yalnız train etiketleriyle (val/test'e bakılmaz). Kontrol dosyası en son yazılır; varsa iş atlanır.
Ekrana yalnız sayılar basılır.

Kullanım:
    python src/twibot_co_url.py <twibot22_temiz> <yerel çalışma klasörü>
"""
import json
import shutil
import sys
import time
from pathlib import Path

from twibot_tweets import SHORTENERS, connect, one, place, q, rows

K_MIN, K_MAX = 2, 100  # k > 100 popüler linkler ham çiftlerin %82'sini üretiyordu (tweet_ozet.json)
INTERVAL_Q = 0.1
THRESHOLDS = (1, 2, 3, 5)
# sırayla uygulanır; her biri önceki filtrelerden kalan satırlardan çıkardığını sayar
FILTERS = [("ic_link", "ic_link"),
           ("kisaltici", "kisaltici"),
           ("retweet", "retweet"),
           ("ek_kisaltici", f"domain IN ({', '.join(repr(d) for d in SHORTENERS)})"),
           ("ana_sayfa", "url_norm = domain")]


def evaluate(con) -> dict:
    """Her kenar tipi ve ağırlık eşiği için train etiketli sayılar."""
    bots, humans = con.execute("SELECT count(*) FILTER (bot), count(*) FILTER (NOT bot) FROM tr").fetchall()[0]
    out = []
    for rel, col in (("co_url", "weight"), ("es_zamanli", "weight_es")):
        for t in THRESHOLDS:
            n, tt, bb, p, kb, kh = con.execute(f"""
                WITH e AS (SELECT source_id, target_id FROM pair WHERE {col} >= {t}),
                tt AS (SELECT source_id, target_id, s.bot AND d.bot AS bb
                       FROM e JOIN tr s ON s.author_id = source_id JOIN tr d ON d.author_id = target_id),
                dug AS (SELECT source_id AS author_id FROM tt UNION SELECT target_id FROM tt),
                kom AS (SELECT source_id AS author_id FROM e UNION SELECT target_id FROM e)
                SELECT (SELECT count(*) FROM e), (SELECT count(*) FROM tt), (SELECT count(*) FILTER (bb) FROM tt),
                       (SELECT avg(bot::INT) FROM tr JOIN dug USING (author_id)),
                       (SELECT count(*) FILTER (bot) FROM tr JOIN kom USING (author_id)),
                       (SELECT count(*) FILTER (NOT bot) FROM tr JOIN kom USING (author_id))""").fetchall()[0]
            share = bb / tt if tt else None
            expected = p * p if p is not None else None
            out.append([rel, t, n, tt, bb, share and round(share, 4), expected and round(expected, 4),
                        round(share / expected, 2) if share is not None and expected else None,
                        round(kb / bots, 4) if bots else None, round(kh / humans, 4) if humans else None])
    return {"train_bot": bots, "train_insan": humans,
            "sutunlar": ["kenar_tipi", "esik", "kenar", "train_cift", "bot_bot", "bot_bot_payi", "beklenen",
                         "oran", "kapsam_bot", "kapsam_insan"],
            "satirlar": out}


def co_url(temiz: Path, work: Path) -> int:
    dst = temiz / "edge_turetilmis"
    check = dst / "kontrol.json"
    if check.exists():
        print(f"hazır, atlandı ({check.name} var)")
        return 0
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    con = connect(work)
    ur = f"read_parquet({q(temiz / 'tweet_url' / '*' / '*.parquet')})"
    out = {}

    # aday satırlar: her filtrenin çıkardığı satır sayısı
    conds = [f"coalesce({c}, false)" for _, c in FILTERS]
    counts = con.execute("SELECT count(*), " + ", ".join(
        f"count(*) FILTER ({' AND '.join(['NOT ' + p for p in conds[:i]] + [c])})" for i, c in enumerate(conds))
        + f" FROM {ur}").fetchall()[0]
    keep = " AND ".join("NOT " + c for c in conds)
    out["url_satir"] = counts[0]
    out["filtre_cikan"] = dict(zip([name for name, _ in FILTERS], counts[1:]))
    out["aday_satir"] = counts[0] - sum(counts[1:])

    # link × hesap (ilk paylaşım zamanı) ve link başına hesap sayısı k
    con.execute(f"""CREATE TEMP TABLE ua AS
        SELECT url_norm, author_id, min(created_at) AS ilk FROM {ur} WHERE {keep} GROUP BY 1, 2""")
    con.execute("CREATE TEMP TABLE uk AS SELECT url_norm, count(*) AS k FROM ua GROUP BY 1")
    bins = "CASE WHEN k = 1 THEN '1' WHEN k <= 5 THEN '2-5' WHEN k <= 20 THEN '6-20' " \
           f"WHEN k <= {K_MAX} THEN '21-{K_MAX}' WHEN k <= 1000 THEN '{K_MAX + 1}-1000' ELSE '>1000' END"
    out["k_dagilimi"] = {"sutunlar": ["k", "link", "link_hesap"],
                         "satirlar": rows(con, f"SELECT {bins}, count(*), sum(k) FROM uk GROUP BY 1 ORDER BY min(k)")}
    con.execute(f"""CREATE TEMP TABLE aday AS
        SELECT url_norm, author_id, ilk FROM ua JOIN uk USING (url_norm) WHERE k BETWEEN {K_MIN} AND {K_MAX}""")
    con.execute("DROP TABLE ua")
    out["aday_link_hesap"] = {"satir": one(con, "SELECT count(*) FROM aday"),
                              "link": one(con, "SELECT count(DISTINCT url_norm) FROM aday"),
                              "hesap": one(con, "SELECT count(DISTINCT author_id) FROM aday"),
                              "zamani_yok": one(con, "SELECT count(*) FROM aday WHERE ilk IS NULL")}

    # koordinasyon aralığı: ilk ve ikinci hesabın ilk paylaşımı arasındaki süre (sn)
    n, interval, quartiles, lo, hi = con.execute(f"""
        WITH r AS (SELECT url_norm, ilk, row_number() OVER (PARTITION BY url_norm ORDER BY ilk) AS rn
                   FROM aday WHERE ilk IS NOT NULL),
        d AS (SELECT epoch(max(ilk) FILTER (rn = 2) - max(ilk) FILTER (rn = 1)) AS s
              FROM r WHERE rn <= 2 GROUP BY url_norm HAVING count(*) = 2)
        SELECT count(*), quantile_cont(s, {INTERVAL_Q}), quantile_cont(s, [0.25, 0.5, 0.75]), min(s), max(s)
        FROM d""").fetchall()[0]
    out["ilk_ikinci_fark_sn"] = {"link": n, "min": lo, "ceyrekler": quartiles, "max": hi}
    out["koordinasyon_araligi_sn"] = interval

    # çiftler: yönsüz, source_id < target_id
    con.execute(f"""CREATE TEMP TABLE pair AS
        SELECT a.author_id AS source_id, b.author_id AS target_id, count(*) AS weight,
               count(*) FILTER (abs(epoch(b.ilk - a.ilk)) <= {interval or 0}) AS weight_es
        FROM aday a JOIN aday b ON a.url_norm = b.url_norm AND a.author_id < b.author_id
        GROUP BY 1, 2""")
    out["cift"] = {"co_url": one(con, "SELECT count(*) FROM pair"),
                   "es_zamanli": one(con, "SELECT count(*) FROM pair WHERE weight_es > 0")}

    local = work / "co_url_out"
    shutil.rmtree(local, ignore_errors=True)
    local.mkdir(parents=True)
    con.execute(f"COPY (SELECT source_id, target_id, weight FROM pair) TO {q(local / 'co_url.parquet')} (FORMAT parquet)")
    con.execute(f"""COPY (SELECT source_id, target_id, weight_es AS weight FROM pair WHERE weight_es > 0)
                    TO {q(local / 'es_zamanli.parquet')} (FORMAT parquet)""")
    dst.mkdir(parents=True, exist_ok=True)
    place(local / "co_url.parquet", dst / "relation=co_url")
    place(local / "es_zamanli.parquet", dst / "relation=es_zamanli")
    shutil.rmtree(local)

    con.execute(f"""CREATE TEMP TABLE tr AS SELECT id AS author_id, label = 'bot' AS bot
                    FROM read_parquet({q(temiz / 'label.parquet')}) WHERE split = 'train' AND label IS NOT NULL""")
    out["degerlendirme_train"] = evaluate(con)
    con.close()
    out["sure_dk"] = round((time.time() - t0) / 60, 1)
    check.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")  # en son: iş tamam
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    return co_url(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    sys.exit(main())
