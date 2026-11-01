"""Reddit ham verisi (Arctic Shift) → takma kimlikli Parquet (plan: docs/plans/2026-11-01-reddit-parquet.md).

Girdi : <ham klasör>/<subreddit>_<posts|comments>_<ay başı>_<sonraki ay başı>.jsonl.gz (src/reddit_pilot.py); yalnız
        reddit_pilot.SUBREDDITS. Her dosyanın SHA-256'sı data/raw/MANIFEST.csv ile karşılaştırılır; farklıysa durur.
Çıktı : <İŞLENMİŞ>/reddit_temiz/
          post.parquet      id (t3_…), author_id, created_at, subreddit, title, selftext, url, score, num_comments,
                            flair, metin_durumu, mention_ids
          comment.parquet   id (t1_…), author_id, created_at, subreddit, link_id, parent_id, body, score, moderator,
                            metin_durumu, mention_ids
          author.parquet    author_id, gonderi, yorum, moderator_yorum, ilk, son, subreddit_sayisi, ad_bot_kalibi
          url.parquet       kaynak_id, author_id, created_at, subreddit, kaynak, url, domain, url_norm, reddit_ici,
                            kisaltici (normalizasyon twibot_tweets.url_sql — TwiBot/Bluesky ile aynı)
          kontrol.json      sayılar
        Yerel çalışma klasöründe üretilir, .tmp adıyla kopyalanır, adı değiştirilir. Her çalıştırmada baştan üretilir.
Gizlilik: author_id = 'r_' + sha256(tuz + küçük harf ad)[:12]; tuz PSEUDONYM_SALT ortam değişkeninden (Colab gizli
        anahtarı), yoksa data/interim/.pseudonym_salt. Tuz SQL metnine girmez (parametreli değişken). Metindeki u/ad
        bahisleri ve reddit.com/u|user/ad linkleri '[kullanici]' ile maskelenir; silinmiş/kaldırılmış metin NULL
        (durumu metin_durumu'nda). author_fullname alınmaz. Ekrana yalnız sayılar basılır.

Kullanım:
    python src/reddit_parquet.py <ham reddit klasörü> <İŞLENMİŞ klasörü> <yerel çalışma klasörü>
"""
import csv
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

from reddit_pilot import ROOT, SUBREDDITS
from twibot_tweets import SHORTENERS, connect, one, q, rows, url_sql

MANIFEST = ROOT / "data" / "raw" / "MANIFEST.csv"
SALT_FILE = ROOT / "data" / "interim" / ".pseudonym_salt"
REDDIT_HOSTS = ("reddit.com", "redd.it", "redditmedia.com", "reddit.app.link")
# u/ad bahsi (önünde harf, rakam, _ veya / yok) ve reddit.com/u|user/ad profil linki; Reddit adı 3–20 karakter
MENTION_RE = r"(?i)(^|[^A-Za-z0-9_/])(/?u/)([A-Za-z0-9_-]{3,20})"
PROFILE_RE = r"(?i)(reddit\.com/(?:u|user)/)([A-Za-z0-9_-]{3,20})"
URL_RE = r"https?://[^\s<>\]\)\"'*|]+"  # reddit_pilot_analyze.py ile aynı
COLUMNS = {
    "posts": {"id": "VARCHAR", "created_utc": "BIGINT", "author": "VARCHAR", "subreddit": "VARCHAR",
              "title": "VARCHAR", "selftext": "VARCHAR", "url": "VARCHAR", "score": "BIGINT",
              "num_comments": "BIGINT", "link_flair_text": "VARCHAR"},
    "comments": {"id": "VARCHAR", "created_utc": "BIGINT", "author": "VARCHAR", "subreddit": "VARCHAR",
                 "link_id": "VARCHAR", "parent_id": "VARCHAR", "body": "VARCHAR", "score": "BIGINT",
                 "distinguished": "VARCHAR"},
}


def lit(s: str) -> str:
    """Metni SQL dize sabitine çevirir."""
    return "'" + s.replace("'", "''") + "'"


def salt() -> str:
    value = os.environ.get("PSEUDONYM_SALT") or (SALT_FILE.read_text(encoding="utf-8") if SALT_FILE.exists() else "")
    if not value.strip():
        raise SystemExit("tuz yok: PSEUDONYM_SALT ortam değişkeni (Colab gizli anahtarı) veya data/interim/.pseudonym_salt")
    return value.strip()


def check_files(ham: Path) -> tuple:
    """Kullanılacak dosyalar ve manifest karşılaştırması; özeti farklı dosya varsa durur."""
    with MANIFEST.open(encoding="utf-8") as f:
        manifest = {r["path"]: r["sha256"] for r in csv.DictReader(f)}
    files = {"posts": [], "comments": []}
    stats = {"kullanilan": 0, "subreddit_disi": 0, "manifestte_yok": [], "ozet_farkli": []}
    for p in sorted(ham.glob("*.jsonl.gz")):
        sub, kind = p.name.split("_")[:2]
        if sub not in SUBREDDITS or kind not in files:
            stats["subreddit_disi"] += 1
            continue
        expected = manifest.get(f"reddit-arcticshift/{p.name}")
        if expected is None:
            stats["manifestte_yok"].append(p.name)
        elif hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            stats["ozet_farkli"].append(p.name)
        files[kind].append(p)
        stats["kullanilan"] += 1
    if stats["ozet_farkli"]:
        raise SystemExit(f"manifestle özeti farklı dosyalar (bozuk yükleme?): {stats['ozet_farkli']}")
    return files, stats


def setup(con, key: str) -> None:
    con.execute("SET VARIABLE tuz = ?", [key])  # SQL metnine girmesin
    con.execute("""CREATE TEMP MACRO pid(a) AS CASE WHEN a IS NULL OR a IN ('[deleted]', '[removed]', '') THEN NULL
                   ELSE 'r_' || left(sha256(getvariable('tuz') || lower(a)), 12) END""")
    con.execute(f"""CREATE TEMP MACRO maske(t) AS regexp_replace(regexp_replace(t, {lit(MENTION_RE)}, '\\1\\2[kullanici]', 'g'),
                                                                {lit(PROFILE_RE)}, '\\1[kullanici]', 'g')""")
    con.execute(f"""CREATE TEMP MACRO bahis(t) AS list_distinct([pid(x) FOR x IN list_concat(
                        regexp_extract_all(coalesce(t, ''), {lit(MENTION_RE)}, 3),
                        regexp_extract_all(coalesce(t, ''), {lit(PROFILE_RE)}, 2))])""")
    con.execute("""CREATE TEMP MACRO durum(t) AS CASE WHEN t = '[removed]' THEN 'kaldirildi' WHEN t = '[deleted]' THEN 'silindi'
                   WHEN t IS NULL OR t = '' THEN 'bos' ELSE 'dolu' END""")


def build(con, files: dict) -> None:
    for kind, paths in files.items():
        cols = "{" + ", ".join(f"{k}: '{v}'" for k, v in COLUMNS[kind].items()) + "}"
        con.execute(f"""CREATE TEMP TABLE raw_{kind} AS SELECT * FROM read_json([{', '.join(q(p) for p in paths)}],
                        format='newline_delimited', columns={cols})""")
    con.execute("""CREATE TEMP TABLE post AS
        SELECT 't3_' || id AS id, pid(author) AS author_id, to_timestamp(created_utc) AS created_at, subreddit,
               maske(title) AS title, CASE WHEN durum(selftext) = 'dolu' THEN maske(selftext) END AS selftext,
               maske(nullif(url, '')) AS url, score, num_comments, link_flair_text AS flair, durum(selftext) AS metin_durumu,
               bahis(title || ' ' || coalesce(selftext, '') || ' ' || coalesce(url, '')) AS mention_ids
        FROM raw_posts""")
    con.execute("""CREATE TEMP TABLE comment AS
        SELECT 't1_' || id AS id, pid(author) AS author_id, to_timestamp(created_utc) AS created_at, subreddit,
               link_id, parent_id, CASE WHEN durum(body) = 'dolu' THEN maske(body) END AS body, score,
               coalesce(distinguished = 'moderator', false) AS moderator, durum(body) AS metin_durumu,
               bahis(body) AS mention_ids
        FROM raw_comments""")
    con.execute("""CREATE TEMP TABLE author AS
        WITH a AS (SELECT author, to_timestamp(created_utc) AS created_at, subreddit, 1 AS g, 0 AS y, 0 AS m
                   FROM raw_posts
                   UNION ALL
                   SELECT author, to_timestamp(created_utc), subreddit, 0, 1, coalesce(distinguished = 'moderator', false)::INT
                   FROM raw_comments)
        SELECT pid(author) AS author_id, sum(g)::BIGINT AS gonderi, sum(y)::BIGINT AS yorum,
               sum(m)::BIGINT AS moderator_yorum, min(created_at) AS ilk, max(created_at) AS son,
               count(DISTINCT subreddit) AS subreddit_sayisi,
               bool_or(lower(author) = 'automoderator' OR ends_with(lower(author), 'bot')) AS ad_bot_kalibi
        FROM a WHERE pid(author) IS NOT NULL GROUP BY 1""")
    # linkler: gönderi linki, gönderi metni, yorum metni; ham metinden çıkarılıp link üzerinde maskelenir
    # (maskeli metinden çıkarılsa '[kullanici]' içindeki ']' linki keserdi); içerik başına tekil
    hosts = " OR ".join(f"domain = '{h}' OR ends_with(domain, '.{h}')" for h in REDDIT_HOSTS)
    src = f"""
        WITH m AS (
            SELECT 't3_' || id AS kaynak_id, author, created_utc, subreddit, 'gonderi_linki' AS kaynak, [url] AS urls
            FROM raw_posts WHERE url <> ''
            UNION ALL
            SELECT 't3_' || id, author, created_utc, subreddit, 'gonderi_metni', regexp_extract_all(selftext, {lit(URL_RE)})
            FROM raw_posts WHERE durum(selftext) = 'dolu'
            UNION ALL
            SELECT 't1_' || id, author, created_utc, subreddit, 'yorum', regexp_extract_all(body, {lit(URL_RE)})
            FROM raw_comments WHERE durum(body) = 'dolu'
        )
        SELECT kaynak_id, pid(author) AS author_id, to_timestamp(created_utc) AS created_at, subreddit, kaynak,
               unnest(list_distinct([maske(rtrim(replace(replace(x, '\\', ''), '&amp;', '&'), '.,;:!?')) FOR x IN urls])) AS url
        FROM m"""
    con.execute(f"""CREATE TEMP TABLE url AS
        SELECT *, {hosts} AS reddit_ici, domain IN ({', '.join(lit(d) for d in SHORTENERS)}) AS kisaltici
        FROM ({url_sql(src, "kaynak_id, author_id, created_at, subreddit, kaynak")})""")


def checks(con, file_stats: dict) -> dict:
    out = {"dosya": file_stats}
    for kind, raw, text in (("gonderi", "raw_posts", "selftext"), ("yorum", "raw_comments", "body")):
        t = "post" if kind == "gonderi" else "comment"
        out[kind] = {
            "satir": one(con, f"SELECT count(*) FROM {t}"),
            "tekrar_id": one(con, f"SELECT count(*) - count(DISTINCT id) FROM {t}"),
            "silinmis_yazar": one(con, f"SELECT count(*) FROM {t} WHERE author_id IS NULL"),
            "metin_durumu": dict(rows(con, f"SELECT metin_durumu, count(*) FROM {t} GROUP BY 1 ORDER BY 1")),
            "bahisli_satir": one(con, f"SELECT count(*) FROM {t} WHERE len(mention_ids) > 0"),
            "created_at_aralik": rows(con, f"SELECT CAST(min(created_at) AS VARCHAR), CAST(max(created_at) AS VARCHAR) FROM {t}")[0],
        }
    out["yorum"]["moderator"] = one(con, "SELECT count(*) FROM comment WHERE moderator")
    out["yorum"]["gonderisi_veride"] = one(con, "SELECT count(*) FROM comment SEMI JOIN post ON link_id = post.id")
    out["yorum"]["ust_ogesi_veride"] = one(con, """SELECT count(*) FROM comment c
        WHERE parent_id IN (SELECT id FROM post UNION ALL SELECT id FROM comment)""")
    out["subreddit"] = {"sutunlar": ["subreddit", "gonderi", "yorum"], "satirlar": rows(con, """
        SELECT subreddit, count(*) FILTER (k = 'g'), count(*) FILTER (k = 'y')
        FROM (SELECT subreddit, 'g' AS k FROM post UNION ALL SELECT subreddit, 'y' FROM comment) GROUP BY 1 ORDER BY 1""")}
    names = """SELECT author FROM raw_posts UNION SELECT author FROM raw_comments"""
    out["yazar"] = {
        "tekil_ad_kucuk_harf": one(con, f"SELECT count(DISTINCT lower(author)) FROM ({names}) WHERE pid(author) IS NOT NULL"),
        "tekil_author_id": one(con, "SELECT count(*) FROM author"),
        "ad_bot_kalibi": one(con, "SELECT count(*) FROM author WHERE ad_bot_kalibi"),
        "iki_tabloda": one(con, "SELECT count(*) FROM author WHERE gonderi > 0 AND yorum > 0"),
    }
    out["yazar"]["takma_kimlik_cakismasi"] = out["yazar"]["tekil_ad_kucuk_harf"] - out["yazar"]["tekil_author_id"]
    # maskelemeden sonra metinde kalan bahis/profil linki (0 olmalı)
    texts = "SELECT title AS t FROM post UNION ALL SELECT selftext FROM post UNION ALL SELECT url FROM post " \
            "UNION ALL SELECT body FROM comment UNION ALL SELECT url FROM url UNION ALL SELECT url_norm FROM url"
    out["maskeden_kalan"] = one(con, f"""SELECT count(*) FROM ({texts})
        WHERE regexp_matches(t, {lit(MENTION_RE)}) OR regexp_matches(t, {lit(PROFILE_RE)})""")
    out["url"] = {
        "satir": dict(rows(con, "SELECT kaynak, count(*) FROM url GROUP BY 1 ORDER BY 1")),
        "reddit_ici": one(con, "SELECT count(*) FROM url WHERE reddit_ici"),
        "kisaltici": one(con, "SELECT count(*) FROM url WHERE kisaltici"),
        "dis_link_tekil_url_norm": one(con, "SELECT count(DISTINCT url_norm) FROM url WHERE NOT reddit_ici"),
        "dis_link_tekil_domain": one(con, "SELECT count(DISTINCT domain) FROM url WHERE NOT reddit_ici"),
        "dis_link_paylasan_yazar": one(con, "SELECT count(DISTINCT author_id) FROM url WHERE NOT reddit_ici"),
    }
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    ham, processed, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    t0 = time.time()
    files, file_stats = check_files(ham)
    if not files["posts"] or not files["comments"]:
        print(f"{ham} içinde gönderi/yorum dosyası yok")
        return 1
    work.mkdir(parents=True, exist_ok=True)
    con = connect(work)
    setup(con, salt())
    build(con, files)
    out = work / "reddit_temiz"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for table in ("post", "comment", "author", "url"):
        con.execute(f"COPY {table} TO {q(out / f'{table}.parquet')} (FORMAT parquet)")
    stats = checks(con, file_stats)
    con.close()
    stats["sure_dk"] = round((time.time() - t0) / 60, 1)
    (out / "kontrol.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    dst = processed / "reddit_temiz"
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(out, tmp)
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    shutil.rmtree(out)
    print(json.dumps(stats, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
