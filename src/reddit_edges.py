"""Reddit türetilmiş kenarlar (plan: docs/plans/2026-11-06-reddit-kenar.md).

TwiBot-22 edge_turetilmis/ ile aynı şema (source_id, target_id, weight; relation klasör adından) ve aynı Co-URL kuralları.
Girdi <İŞLENMİŞ>/reddit_temiz/ (post, comment, url); varsa <İŞLENMİŞ>/bluesky/url_*.parquet ve
<İŞLENMİŞ>/kisaltici.parquet (açılan kısa linkler hedef url_norm ile kullanılır, açılmayanlar dışarıda).
      reddit_temiz/edge_turetilmis/relation=yanit/           yönlü: yorum yazarı → yanıtlanan yazar, weight = yanıt
      reddit_temiz/edge_turetilmis/relation=bahis/           yönlü: yazar → bahsedilen hesap, weight = bahis
      reddit_temiz/edge_turetilmis/relation=co_url/          yönsüz (source_id < target_id), weight = ortak link
      reddit_temiz/edge_turetilmis/relation=es_zamanli/      co_url alt kümesi: ilk paylaşımlar aralık içinde
      reddit_temiz/edge_turetilmis/relation=reddit_bluesky/  r_… → b_…: aynı link ≤ 24 saat arayla, weight = link
      reddit_temiz/edge_turetilmis/kontrol.json              filtre sayıları, aralık, eşik başına kenar ve kapsam
Ağırlık eşiği uygulanmaz (modelde seçilir). Her çalıştırmada yeniden hesaplanır (aylık yenileme). Ekrana yalnız sayılar.

Kullanım:
    python src/reddit_edges.py <İŞLENMİŞ> <yerel çalışma klasörü>
"""
import json
import shutil
import sys
import time
from pathlib import Path

from twibot_co_url import INTERVAL_Q, K_MAX, K_MIN, THRESHOLDS
from twibot_tweets import connect, one, place, q, rows

PAIR_WINDOW = 24 * 3600  # reddit_bluesky: iki platformda "aynı dönemde"
RELATIONS = ("yanit", "bahis", "co_url", "es_zamanli", "reddit_bluesky")


def links(con, src: str, kisa: str, name: str) -> dict:
    """Link × hesap (ilk paylaşım) tablosu; kısa linkler açıldıysa hedefle. → filtre sayıları."""
    con.execute(f"""CREATE TEMP TABLE {name}_satir AS
        SELECT coalesce(k.hedef_url_norm, s.url_norm) AS url_norm, s.author_id, s.created_at,
               coalesce(s.ic, false) AS ic, coalesce(s.kisaltici, false) AND k.hedef_url_norm IS NULL AS kisa_acilmadi
        FROM ({src}) s LEFT JOIN {kisa} k ON k.kisa = s.url_norm
        WHERE s.author_id IS NOT NULL AND s.url_norm IS NOT NULL""")
    ana = "NOT regexp_matches(url_norm, '[/?]')"  # url_norm = domain (açılan linkte hedefin kendi domain'i)
    n, ic, kisa_n, ana_n = con.execute(f"""SELECT count(*), count(*) FILTER (ic),
        count(*) FILTER (NOT ic AND kisa_acilmadi), count(*) FILTER (NOT ic AND NOT kisa_acilmadi AND {ana})
        FROM {name}_satir""").fetchall()[0]
    con.execute(f"""CREATE TEMP TABLE {name} AS SELECT url_norm, author_id, min(created_at) AS ilk FROM {name}_satir
                    WHERE NOT ic AND NOT kisa_acilmadi AND NOT {ana} GROUP BY 1, 2""")
    con.execute(f"DROP TABLE {name}_satir")
    return {"url_satir": n, "filtre_cikan": {"ic_link": ic, "kisaltici_acilmamis": kisa_n, "ana_sayfa": ana_n},
            "link_hesap": one(con, f"SELECT count(*) FROM {name}"),
            "link": one(con, f"SELECT count(DISTINCT url_norm) FROM {name}")}


def coverage(con, table: str, authors: int) -> list:
    out = []
    for t in THRESHOLDS:
        e, dug = con.execute(f"""WITH e AS (SELECT * FROM {table} WHERE weight >= {t})
            SELECT (SELECT count(*) FROM e),
                   (SELECT count(*) FROM (SELECT source_id AS d FROM e UNION SELECT target_id FROM e)
                    WHERE starts_with(d, 'r_'))""").fetchall()[0]
        out.append([t, e, dug, round(dug / authors, 4) if authors else None])
    return out


def edges(processed: Path, work: Path) -> int:
    R = processed / "reddit_temiz"
    dst = R / "edge_turetilmis"
    check = dst / "kontrol.json"
    check.unlink(missing_ok=True)  # yarım kalırsa eski kontrol dosyası yanıltmasın
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    con = connect(work)
    post, comment, url = (f"read_parquet({q(R / f)})" for f in ("post.parquet", "comment.parquet", "url.parquet"))
    authors = one(con, f"SELECT count(*) FROM read_parquet({q(R / 'author.parquet')})")
    out = {"reddit_yazar": authors}

    # yanıt ve bahis (yönlü)
    con.execute(f"""CREATE TEMP TABLE yanit AS
        WITH oge AS (SELECT id, author_id FROM {post} UNION ALL SELECT id, author_id FROM {comment})
        SELECT c.author_id AS source_id, o.author_id AS target_id, count(*) AS weight
        FROM {comment} c JOIN oge o ON o.id = c.parent_id
        WHERE c.author_id IS NOT NULL AND o.author_id IS NOT NULL AND c.author_id <> o.author_id
        GROUP BY 1, 2""")
    con.execute(f"""CREATE TEMP TABLE bahis AS
        WITH m AS (SELECT author_id, unnest(mention_ids) AS hedef FROM {post} WHERE author_id IS NOT NULL
                   UNION ALL
                   SELECT author_id, unnest(mention_ids) FROM {comment} WHERE author_id IS NOT NULL)
        SELECT author_id AS source_id, hedef AS target_id, count(*) AS weight
        FROM m WHERE hedef IS NOT NULL AND hedef <> author_id GROUP BY 1, 2""")

    # Co-URL: link × hesap, k dağılımı, koordinasyon aralığı, çiftler
    K = processed / "kisaltici.parquet"
    kisa = (f"(SELECT url_norm AS kisa, hedef_url_norm FROM read_parquet({q(K)}) "
            f"WHERE durum = 'acildi' AND hedef_url_norm IS NOT NULL)") if K.exists() else \
        "(SELECT NULL::VARCHAR AS kisa, NULL::VARCHAR AS hedef_url_norm WHERE false)"
    out["kisaltici_tablosu"] = K.exists()
    out["reddit_link"] = links(con, f"SELECT author_id, created_at, url_norm, reddit_ici AS ic, kisaltici FROM {url}",
                               kisa, "ua")
    con.execute("CREATE TEMP TABLE uk AS SELECT url_norm, count(*) AS k FROM ua GROUP BY 1")
    bins = "CASE WHEN k = 1 THEN '1' WHEN k <= 5 THEN '2-5' WHEN k <= 20 THEN '6-20' " \
           f"WHEN k <= {K_MAX} THEN '21-{K_MAX}' ELSE '>{K_MAX}' END"
    out["k_dagilimi"] = {"sutunlar": ["k", "link", "link_hesap"],
                         "satirlar": rows(con, f"SELECT {bins}, count(*), sum(k) FROM uk GROUP BY 1 ORDER BY min(k)")}
    con.execute(f"""CREATE TEMP TABLE aday AS
        SELECT url_norm, author_id, ilk FROM ua JOIN uk USING (url_norm) WHERE k BETWEEN {K_MIN} AND {K_MAX}""")
    n, interval, quartiles = con.execute(f"""
        WITH r AS (SELECT url_norm, ilk, row_number() OVER (PARTITION BY url_norm ORDER BY ilk) AS rn FROM aday),
        d AS (SELECT epoch(max(ilk) FILTER (rn = 2) - max(ilk) FILTER (rn = 1)) AS s
              FROM r WHERE rn <= 2 GROUP BY url_norm HAVING count(*) = 2)
        SELECT count(*), quantile_cont(s, {INTERVAL_Q}), quantile_cont(s, [0.25, 0.5, 0.75]) FROM d""").fetchall()[0]
    out["ilk_ikinci_fark_sn"] = {"link": n, "ceyrekler": quartiles}
    out["koordinasyon_araligi_sn"] = interval
    con.execute(f"""CREATE TEMP TABLE pair AS
        SELECT a.author_id AS source_id, b.author_id AS target_id, count(*) AS weight,
               count(*) FILTER (abs(epoch(b.ilk - a.ilk)) <= {interval or 0}) AS weight_es
        FROM aday a JOIN aday b ON a.url_norm = b.url_norm AND a.author_id < b.author_id
        GROUP BY 1, 2""")
    con.execute("CREATE TEMP TABLE co_url AS SELECT source_id, target_id, weight FROM pair")
    con.execute("CREATE TEMP TABLE es_zamanli AS SELECT source_id, target_id, weight_es AS weight FROM pair "
                "WHERE weight_es > 0")

    # Reddit ↔ Bluesky: aynı link, ilk paylaşımlar ≤ 24 saat arayla; k iki platformun toplamı
    bfiles = sorted((processed / "bluesky").glob("url_*.parquet"))
    if bfiles:
        bsrc = "read_parquet([" + ", ".join(q(f) for f in bfiles) + "])"
        out["bluesky_link"] = links(con, f"SELECT author_id, created_at, url_norm, false AS ic, kisaltici FROM {bsrc}",
                                    kisa, "bua")
        lo, hi = con.execute("SELECT min(ilk)::VARCHAR, max(ilk)::VARCHAR FROM bua").fetchall()[0]
        out["donem"] = {"bluesky": [lo, hi], "reddit_son": one(con, "SELECT max(ilk)::VARCHAR FROM ua")}
        con.execute(f"""CREATE TEMP TABLE ortak AS
            SELECT url_norm, uk.k AS k_reddit, b.k AS k_bluesky FROM uk
            JOIN (SELECT url_norm, count(*) AS k FROM bua WHERE url_norm IN (SELECT url_norm FROM uk) GROUP BY 1) b
            USING (url_norm)""")
        out["ortak_link"] = {"hepsi": one(con, "SELECT count(*) FROM ortak"),
                             f"k_toplam_le_{K_MAX}": one(con, f"SELECT count(*) FROM ortak WHERE k_reddit + k_bluesky <= {K_MAX}")}
        con.execute(f"""CREATE TEMP TABLE reddit_bluesky AS
            SELECT r.author_id AS source_id, b.author_id AS target_id, count(*) AS weight
            FROM ua r JOIN bua b USING (url_norm)
            WHERE url_norm IN (SELECT url_norm FROM ortak WHERE k_reddit + k_bluesky <= {K_MAX})
              AND abs(epoch(b.ilk) - epoch(r.ilk)) <= {PAIR_WINDOW}
            GROUP BY 1, 2""")
        out["reddit_bluesky_link_24sa"] = one(con, f"""SELECT count(DISTINCT url_norm) FROM ua r JOIN bua b USING (url_norm)
            WHERE url_norm IN (SELECT url_norm FROM ortak WHERE k_reddit + k_bluesky <= {K_MAX})
              AND abs(epoch(b.ilk) - epoch(r.ilk)) <= {PAIR_WINDOW}""")
    else:
        con.execute("CREATE TEMP TABLE reddit_bluesky (source_id VARCHAR, target_id VARCHAR, weight BIGINT)")

    # yaz + kontrol
    local = work / "reddit_kenar_out"
    shutil.rmtree(local, ignore_errors=True)
    local.mkdir(parents=True)
    dst.mkdir(parents=True, exist_ok=True)
    out["kenar"] = {"sutunlar": ["esik", "kenar", "reddit_dugum", "reddit_yazar_payi"]}
    for rel in RELATIONS:
        con.execute(f"COPY (SELECT source_id, target_id, weight FROM {rel}) TO {q(local / f'{rel}.parquet')} "
                    "(FORMAT parquet)")
        place(local / f"{rel}.parquet", dst / f"relation={rel}")
        out["kenar"][rel] = coverage(con, rel, authors)
    shutil.rmtree(local)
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
    return edges(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    sys.exit(main())
