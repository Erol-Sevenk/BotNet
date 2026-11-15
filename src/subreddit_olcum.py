"""Subreddit genişletme ölçümü (plan: docs/plans/2026-11-10-subreddit-olcum.md).

Aday subreddit'ler mevcut 6'ya eklenirse Co-URL ve Reddit↔Bluesky kenarları ne kadar büyür? Kurallar
reddit_parquet.build (link çıkarma) ve reddit_edges.links (Co-URL filtreleri) ile aynı; 2 ≤ k ≤ 100.
Ham örnek data/interim/subreddit_olcum/ham/'a iner (data/raw, MANIFEST ve Drive'a girmez). Ekrana yalnız sayılar.

Kullanım:
    python src/subreddit_olcum.py hacim          # time_series: Nisan–Ekim gönderi/yorum, varlık kontrolü
    python src/subreddit_olcum.py indir [sub…]   # pencere örneği (varsayılan: mevcut 6 + adaylar)
    python src/subreddit_olcum.py olc            # ölçüm → data/interim/subreddit_olcum/sonuc.json
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I ile çalışınca da kardeş modüller bulunsun
from reddit_edges import links  # noqa: E402
from reddit_parquet import build, salt, setup
from reddit_pilot import API, ROOT, SUBREDDITS, UA, download, months
from twibot_co_url import K_MAX, K_MIN
from twibot_tweets import connect, one, q

# 1. adımda düşenler (2026-11-10): airdrops (veri yok), CryptoCurrencies ve CryptoNews (Ekim'de 11 / 21 gönderi)
# 2026-11-15: ethereum ve defi ölçümü geçti, reddit_pilot.SUBREDDITS'e taşındı
ADAYLAR = ["solana", "altcoin", "memecoins", "btc", "CryptoCurrencyTrading", "smallstreetbets", "Shortsqueeze"]
PENCERE = ("2026-10-29", "2026-11-05")  # Bluesky Parquet'iyle aynı
HACIM = ("2026-04-01", "2026-11-01")
PAIR_WINDOW = 24 * 3600
DIR = ROOT / "data" / "interim" / "subreddit_olcum"
HAM = DIR / "ham"
PROCESSED = ROOT / "data" / "processed"


def hacim() -> int:
    out = {}
    for sub in SUBREDDITS + ADAYLAR:
        row = {}
        for kind in ("posts", "comments"):
            params = {"key": f"r/{sub}/{kind}/count", "precision": "month", "after": HACIM[0], "before": HACIM[1]}
            req = urllib.request.Request(f"{API}/time_series?{urllib.parse.urlencode(params)}",
                                         headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r).get("data") or []
            row[kind] = sum(x["value"] for x in data)
            row[f"{kind}_son_ay"] = data[-1]["value"] if data else 0
            time.sleep(1)
        out[sub] = row
        print(f"{sub:24} gönderi {row['posts']:>9,}  yorum {row['comments']:>10,}  "
              f"(Ekim {row['posts_son_ay']:,} / {row['comments_son_ay']:,})", flush=True)
    mevcut = {k: sum(out[s][k] for s in SUBREDDITS) for k in ("posts", "comments")}
    print(f"{'mevcut 6 toplam':24} gönderi {mevcut['posts']:>9,}  yorum {mevcut['comments']:>10,}")
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "hacim.json").write_text(json.dumps({"donem": HACIM, "subreddit": out, "mevcut_toplam": mevcut},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def indir(subs: list) -> int:
    HAM.mkdir(parents=True, exist_ok=True)
    for sub in subs:
        for a, b in months(*PENCERE):
            for kind in ("posts", "comments"):
                download(sub, kind, a, b, HAM)
    return 0


def sl(subs) -> str:
    return "(" + ", ".join("'" + s.lower() + "'" for s in subs) + ")"


def metrics(con, subs: list, name: str) -> dict:
    """Bir subreddit kümesinde Co-URL ve Reddit↔Bluesky sayıları (reddit_edges ile aynı kurallar)."""
    con.execute(f"""CREATE OR REPLACE TEMP TABLE {name}_yazar AS
        SELECT DISTINCT author_id FROM (SELECT author_id, subreddit FROM post UNION ALL SELECT author_id, subreddit FROM comment)
        WHERE author_id IS NOT NULL AND lower(subreddit) IN {sl(subs)}""")
    out = {"yazar": one(con, f"SELECT count(*) FROM {name}_yazar")}
    con.execute(f"DROP TABLE IF EXISTS {name}")  # links() CREATE TEMP TABLE kullanıyor; aday döngüsünde yeniden
    out.update(links(con, f"""SELECT author_id, created_at, url_norm, reddit_ici AS ic, kisaltici FROM url
                              WHERE lower(subreddit) IN {sl(subs)}""", "kisa", name))
    out["kisaltici_payi"] = one(con, f"""SELECT round(avg(kisaltici::INT), 4) FROM url
                                         WHERE lower(subreddit) IN {sl(subs)} AND NOT reddit_ici""")
    con.execute(f"CREATE OR REPLACE TEMP TABLE {name}_k AS SELECT url_norm, count(*) AS k FROM {name} GROUP BY 1")
    out["link_k_ge2_payi"] = one(con, f"SELECT round(avg((k >= 2)::INT), 4) FROM {name}_k")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE {name}_pair AS
        WITH aday AS (SELECT url_norm, author_id FROM {name} JOIN {name}_k USING (url_norm)
                      WHERE k BETWEEN {K_MIN} AND {K_MAX})
        SELECT a.author_id AS s, b.author_id AS t, count(*) AS w
        FROM aday a JOIN aday b ON a.url_norm = b.url_norm AND a.author_id < b.author_id GROUP BY 1, 2""")
    for esik in (1, 2):
        e, d = con.execute(f"""WITH e AS (SELECT * FROM {name}_pair WHERE w >= {esik})
            SELECT (SELECT count(*) FROM e), (SELECT count(*) FROM (SELECT s FROM e UNION SELECT t FROM e))""").fetchall()[0]
        out[f"co_url_ge{esik}"] = {"cift": e, "yazar": d}
    con.execute(f"""CREATE OR REPLACE TEMP TABLE {name}_rb AS
        SELECT r.url_norm, r.author_id FROM {name} r JOIN bua b USING (url_norm)
        JOIN {name}_k rk USING (url_norm) JOIN bk USING (url_norm)
        WHERE rk.k + bk.k <= {K_MAX} AND abs(epoch(b.ilk) - epoch(r.ilk)) <= {PAIR_WINDOW}""")
    out["bluesky_ortak_link"] = one(con, f"SELECT count(*) FROM {name}_k JOIN bk USING (url_norm)")
    out["reddit_bluesky_24sa"] = {"link": one(con, f"SELECT count(DISTINCT url_norm) FROM {name}_rb"),
                                  "reddit_yazar": one(con, f"SELECT count(DISTINCT author_id) FROM {name}_rb")}
    return out


def olc() -> int:
    files = {"posts": sorted(HAM.glob("*_posts_*.jsonl.gz")), "comments": sorted(HAM.glob("*_comments_*.jsonl.gz"))}
    found = sorted({p.name.split("_")[0] for p in files["posts"]})
    missing = [s for s in SUBREDDITS if s not in found]
    if missing:
        raise SystemExit(f"taban eksik, önce indir: {missing}")
    adaylar = [s for s in found if s not in SUBREDDITS]
    t0 = time.time()
    con = connect(DIR)
    setup(con, salt())
    build(con, files)
    K = PROCESSED / "kisaltici.parquet"
    con.execute(f"""CREATE TEMP TABLE kisa AS SELECT url_norm AS kisa, hedef_url_norm FROM read_parquet({q(K)})
                    WHERE durum = 'acildi' AND hedef_url_norm IS NOT NULL""")
    bfiles = sorted((PROCESSED / "bluesky").glob("url_*.parquet"))
    bsrc = "read_parquet([" + ", ".join(q(f) for f in bfiles) + "])"
    out = {"pencere": PENCERE, "bluesky": links(con, f"SELECT author_id, created_at, url_norm, false AS ic, kisaltici "
                                                       f"FROM {bsrc}", "kisa", "bua")}
    con.execute("CREATE TEMP TABLE bk AS SELECT url_norm, count(*) AS k FROM bua GROUP BY 1")

    taban = metrics(con, SUBREDDITS, "taban")
    out["taban"] = taban
    out["aday"] = {}
    for sub in adaylar:
        tek = metrics(con, [sub], "tek")
        bir = metrics(con, SUBREDDITS + [sub], "bir")
        yeni = one(con, "SELECT count(*) FROM tek_yazar WHERE author_id NOT IN (SELECT author_id FROM taban_yazar)")
        ek = {"yeni_yazar": yeni,
              "co_url_ge1_cift": bir["co_url_ge1"]["cift"] - taban["co_url_ge1"]["cift"],
              "co_url_ge2_cift": bir["co_url_ge2"]["cift"] - taban["co_url_ge2"]["cift"],
              "reddit_bluesky_link": bir["reddit_bluesky_24sa"]["link"] - taban["reddit_bluesky_24sa"]["link"]}
        out["aday"][sub] = {"tek_basina": tek, "marjinal": ek}
        print(f"{sub}: {json.dumps(ek, ensure_ascii=False)}", flush=True)

    # verim: 1.000 (yeni) yazar başına; taban kendi yazarlarıyla
    def per_k(x, n):
        return round(1000 * x / n, 2) if n else None
    tv = {"co_url": per_k(taban["co_url_ge1"]["cift"], taban["yazar"]),
          "reddit_bluesky": per_k(taban["reddit_bluesky_24sa"]["link"], taban["yazar"])}
    out["verim"] = {"taban": tv, "aday": {}}
    for sub, d in out["aday"].items():
        m = d["marjinal"]
        v = {"co_url": per_k(m["co_url_ge1_cift"], m["yeni_yazar"]),
             "reddit_bluesky": per_k(m["reddit_bluesky_link"], m["yeni_yazar"])}
        v["kat"] = {k: (round(v[k] / tv[k], 2) if v[k] is not None and tv[k] else None) for k in ("co_url", "reddit_bluesky")}
        out["verim"]["aday"][sub] = v
    con.close()
    out["sure_dk"] = round((time.time() - t0) / 60, 1)
    (DIR / "sonuc.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({"taban": taban, "verim": out["verim"]}, ensure_ascii=False, indent=1, default=str))
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "hacim":
        return hacim()
    if cmd == "indir":
        return indir(sys.argv[2:] or SUBREDDITS + ADAYLAR)
    if cmd == "olc":
        return olc()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
