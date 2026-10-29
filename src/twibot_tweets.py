"""TwiBot tweet'leri → Parquet + URL tablosu (plan: docs/plans/2026-10-29-twibot-tweet.md).

tw22: TwiBot-22 tweet_*.json dosyalarını tek tek işler — Colab yerel diskine kopyala → Parquet → temiz klasöre
      (Drive) .tmp adıyla yaz, adını değiştir → yerel kopyayı sil. Kontrol dosyası en son yazılır; varsa dosya atlanır
      (oturum düşerse kaldığı dosyadan devam).
      <temiz>/tweet/kaynak=tweet_N/data.parquet       id, author_id (u…), created_at, text, lang, source, possibly_sensitive,
                                                      conversation_id (t…), in_reply_to_user_id (u…), like_count,
                                                      retweet_count, hashtags, mention_ids (u…), urls, retweet
      <temiz>/tweet_url/kaynak=tweet_N/data.parquet   tweet–link çiftleri: tweet_id, author_id, created_at, retweet, url,
                                                      domain, url_norm, ic_link, kisaltici
      <temiz>/tweet_kontrol/tweet_N.json              sayılar
      Alınmayanlar: bahsedilen hesapların kullanıcı adları (ID'ler yeterli), geo, medya bilgileri; örneklemde hep boş
      alanlar (attachments, context_annotations, referenced_tweets, reply_settings, withheld, quote/reply_count)
      yalnız kontrol dosyasında sayılır.
tw20: TwiBot-20 tweet'leri (zip içindeki node.json, yalnız id + text) → <temiz>/tweet/data.parquet;
      yazar `post` kenarından. Tweet'lerde zaman ve link alanı yok → URL tablosu yok.

Ekrana yalnız sayılar basılır. Okuma: read_parquet('<temiz>/tweet/*/*.parquet', hive_partitioning=true)

Kullanım:
    python src/twibot_tweets.py tw22 <TwiBot-22 ham klasörü> <twibot22_temiz> <yerel çalışma klasörü>
    python src/twibot_tweets.py tw20 <TwiBot-20-Format22.zip> <twibot20_temiz> <yerel çalışma klasörü>
"""
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

import duckdb

TW22_COLUMNS = {
    "id": "VARCHAR", "author_id": "BIGINT", "conversation_id": "BIGINT", "created_at": "VARCHAR",
    "text": "VARCHAR", "lang": "VARCHAR", "source": "VARCHAR", "possibly_sensitive": "BOOLEAN",
    "in_reply_to_user_id": "BIGINT",
    "public_metrics": "STRUCT(like_count BIGINT, retweet_count BIGINT, quote_count BIGINT, reply_count BIGINT)",
    "entities": "STRUCT(urls STRUCT(expanded_url VARCHAR)[], hashtags STRUCT(text VARCHAR)[], "
                "user_mentions STRUCT(id BIGINT)[])",
    # örneklemde hep boş: tabloya alınmaz, yalnız dolu kayıt sayısı kontrol dosyasına
    "attachments": "JSON", "context_annotations": "JSON", "referenced_tweets": "JSON",
    "reply_settings": "JSON", "withheld": "JSON",
}
EMPTY_IN_SAMPLE = ["attachments", "context_annotations", "referenced_tweets", "reply_settings", "withheld",
                   "public_metrics.quote_count", "public_metrics.reply_count"]
SHORTENERS = ["bit.ly", "t.co", "tinyurl.com", "ow.ly", "buff.ly", "is.gd", "goo.gl", "dlvr.it", "ift.tt", "trib.al",
              "lnkd.in", "fb.me", "j.mp", "bit.do", "shorturl.at", "rebrand.ly", "cutt.ly", "tiny.cc", "amzn.to",
              "wp.me", "su.pr", "tr.im", "v.gd", "soo.gd", "bl.ink", "t.ly"]


def q(path: Path) -> str:
    """Dosya yolunu SQL dize sabitine çevirir."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def one(con, sql: str):
    return con.execute(sql).fetchall()[0][0]


def connect(work: Path):
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")  # büyük COPY'lerde bellek kullanımını düşürür
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"SET temp_directory = {q(work / 'duckdb_tmp')}")
    return con


def place(src: Path, dst: Path) -> None:
    """Yerel dosyayı hedefe .tmp klasörüyle kopyalar, bitince adını değiştirir (yarım klasör kalmasın)."""
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(dst, ignore_errors=True)  # önceki yarım çalıştırmadan kalmış olabilir (kontrol dosyası yoktu)
    tmp.mkdir(parents=True)
    shutil.copy2(src, tmp / "data.parquet")
    tmp.rename(dst)


# Link normalizasyonu (Bluesky pilot planıyla aynı): şema ve #parça atılır, host küçük harf, www. ve port atılır,
# utm_* parametreleri atılır, sondaki / atılır.
URL_SQL = f"""
WITH u AS (
    SELECT id AS tweet_id, author_id, created_at, retweet, unnest(urls) AS url FROM tweet
), s AS (
    SELECT *, regexp_replace(regexp_replace(url, '^[A-Za-z][A-Za-z0-9+.-]*://', ''), '#.*$', '') AS rest FROM u
), p AS (
    SELECT *, regexp_extract(rest, '^([^/?]*)', 1) AS hostport FROM s
), h AS (
    SELECT *, regexp_replace(regexp_replace(lower(hostport), ':[0-9]+$', ''), '^www\\.', '') AS domain,
           rtrim(regexp_extract(rest, '^[^/?]*([^?]*)', 1), '/') AS path,
           array_to_string([x FOR x IN string_split(regexp_extract(rest, '\\?(.*)$', 1), '&')
                            IF x <> '' AND NOT starts_with(lower(x), 'utm_')], '&') AS query
    FROM p
)
SELECT tweet_id, author_id, created_at, retweet, url, domain,
       domain || path || CASE WHEN query <> '' THEN '?' || query ELSE '' END AS url_norm,
       domain IN ('twitter.com', 'x.com') OR ends_with(domain, '.twitter.com') AS ic_link,
       domain IN ({', '.join(f"'{d}'" for d in SHORTENERS)}) AS kisaltici
FROM h
"""


def tw22_file(con, raw: Path, work: Path) -> dict:
    cols = "{" + ", ".join(f"{k}: '{v}'" for k, v in TW22_COLUMNS.items()) + "}"
    con.execute(f"""CREATE OR REPLACE TEMP TABLE tweet AS
        SELECT id,
               'u' || author_id AS author_id,
               TRY_CAST(created_at AS TIMESTAMPTZ) AS created_at,
               text, lang, source, possibly_sensitive,
               't' || conversation_id AS conversation_id,
               'u' || in_reply_to_user_id AS in_reply_to_user_id,
               public_metrics.like_count AS like_count,
               public_metrics.retweet_count AS retweet_count,
               [x.text FOR x IN entities.hashtags] AS hashtags,
               ['u' || x.id FOR x IN entities.user_mentions] AS mention_ids,
               [x.expanded_url FOR x IN entities.urls IF x.expanded_url IS NOT NULL] AS urls,
               coalesce(starts_with(text, 'RT @'), false) OR id IN (SELECT id FROM rt_src) AS retweet,
               created_at AS _created_raw,
               {', '.join(f"{c} IS NOT NULL AS _dolu_{c.replace('.', '_')}" for c in EMPTY_IN_SAMPLE)}
        FROM read_json({q(raw)}, format='array', columns={cols})""")
    out = work / "out"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    keep = ("id, author_id, created_at, text, lang, source, possibly_sensitive, conversation_id, in_reply_to_user_id, "
            "like_count, retweet_count, hashtags, mention_ids, urls, retweet")
    con.execute(f"COPY (SELECT {keep} FROM tweet) TO {q(out / 'tweet.parquet')} (FORMAT parquet)")
    con.execute(f"COPY ({URL_SQL}) TO {q(out / 'tweet_url.parquet')} (FORMAT parquet)")

    n = one(con, "SELECT count(*) FROM tweet")
    u = f"read_parquet({q(out / 'tweet_url.parquet')})"
    stats = {
        "tweet": n,
        "tekrar_id": n - one(con, "SELECT count(DISTINCT id) FROM tweet"),
        "created_at_okunamadi": one(con, "SELECT count(*) FROM tweet WHERE created_at IS NULL AND _created_raw IS NOT NULL"),
        "created_at_aralik": list(con.execute(  # metin: Python'a pytz'siz gelsin
            "SELECT CAST(min(created_at) AS VARCHAR), CAST(max(created_at) AS VARCHAR) FROM tweet").fetchall()[0]),
        "yazari_kullanici_tablosunda_yok": one(con, "SELECT count(*) FROM tweet t ANTI JOIN users USING (author_id)"),
        "retweet": one(con, "SELECT count(*) FROM tweet WHERE retweet"),
        "linkli_tweet": one(con, "SELECT count(*) FROM tweet WHERE len(urls) > 0"),
        "url_satir": one(con, f"SELECT count(*) FROM {u}"),
        "url_ic_link": one(con, f"SELECT count(*) FROM {u} WHERE ic_link"),
        "url_kisaltici": one(con, f"SELECT count(*) FROM {u} WHERE kisaltici"),
        "url_retweet": one(con, f"SELECT count(*) FROM {u} WHERE retweet"),
        "ornekte_bos_alanlar_dolu": dict(zip(EMPTY_IN_SAMPLE, con.execute(
            "SELECT " + ", ".join(f"count(*) FILTER (_dolu_{c.replace('.', '_')})" for c in EMPTY_IN_SAMPLE)
            + " FROM tweet").fetchall()[0])),
    }
    con.execute("DROP TABLE tweet")
    return stats


def tw22(ham: Path, temiz: Path, work: Path) -> int:
    files = sorted(ham.glob("tweet_*.json"))
    if not files:
        print(f"{ham} içinde tweet_*.json yok")
        return 1
    work.mkdir(parents=True, exist_ok=True)
    (temiz / "tweet_kontrol").mkdir(parents=True, exist_ok=True)
    con = connect(work)
    con.execute(f"CREATE TEMP TABLE users AS SELECT id AS author_id FROM read_parquet({q(temiz / 'user.parquet')})")
    con.execute(f"""CREATE TEMP TABLE rt_src AS SELECT DISTINCT source_id AS id
                    FROM read_parquet({q(temiz / 'edge' / 'relation=retweeted' / '*.parquet')})""")
    for raw in files:
        name = raw.stem  # tweet_N
        check = temiz / "tweet_kontrol" / f"{name}.json"
        if check.exists():
            print(f"{name}: hazır, atlandı", flush=True)
            continue
        t0 = time.time()
        local = work / raw.name
        if not local.exists() or local.stat().st_size != raw.stat().st_size:  # yarım kopya yeniden yapılır
            shutil.copy2(raw, local)
        stats = tw22_file(con, local, work)
        place(work / "out" / "tweet.parquet", temiz / "tweet" / f"kaynak={name}")
        place(work / "out" / "tweet_url.parquet", temiz / "tweet_url" / f"kaynak={name}")
        stats["sure_dk"] = round((time.time() - t0) / 60, 1)
        check.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")  # en son: dosya tamam
        local.unlink()
        shutil.rmtree(work / "out")
        print(f"{name}: {stats['tweet']:,} tweet · linkli {stats['linkli_tweet']:,} · url satırı {stats['url_satir']:,} · "
              f"retweet {stats['retweet']:,} · {stats['sure_dk']} dk", flush=True)
    con.close()
    return 0


def tw20(zip_path: Path, temiz: Path, work: Path) -> int:
    dst, check = temiz / "tweet", temiz / "tweet_kontrol.json"
    if check.exists():
        print("TwiBot-20 tweet'leri hazır, atlandı")
        return 0
    work.mkdir(parents=True, exist_ok=True)
    node = work / "node.json"
    with zipfile.ZipFile(zip_path) as z:
        info = next(i for i in z.infolist() if Path(i.filename).name == "node.json")
        if not node.exists() or node.stat().st_size != info.file_size:
            with z.open(info) as f, open(node, "wb") as g:
                shutil.copyfileobj(f, g, 16 << 20)
    con = connect(work)
    t0 = time.time()
    out = work / "out20"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    con.execute(f"""CREATE TEMP TABLE post AS SELECT target_id AS id, source_id AS author_id
                    FROM read_parquet({q(temiz / 'edge' / 'relation=post' / '*.parquet')})""")
    con.execute(f"""COPY (
        SELECT t.id, p.author_id, t.text
        FROM read_json({q(node)}, format='array', columns={{id: 'VARCHAR', text: 'VARCHAR'}}) t
        LEFT JOIN post p USING (id)
        WHERE t.id LIKE 't%'
    ) TO {q(out / 'tweet.parquet')} (FORMAT parquet)""")
    t = f"read_parquet({q(out / 'tweet.parquet')})"
    n = one(con, f"SELECT count(*) FROM {t}")
    stats = {"tweet": n,
             "tekrar_id": n - one(con, f"SELECT count(DISTINCT id) FROM {t}"),
             "yazari_yok": one(con, f"SELECT count(*) FROM {t} WHERE author_id IS NULL"),
             "bos_metin": one(con, f"SELECT count(*) FROM {t} WHERE text IS NULL OR trim(text) = ''"),
             "post_kenari": one(con, "SELECT count(*) FROM post")}
    con.close()
    place(out / "tweet.parquet", dst)
    stats["sure_dk"] = round((time.time() - t0) / 60, 1)
    check.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(out)
    node.unlink()
    print(f"TwiBot-20: {n:,} tweet · yazarı yok {stats['yazari_yok']:,} · tekrar id {stats['tekrar_id']:,} · "
          f"{stats['sure_dk']} dk")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 5 or sys.argv[1] not in ("tw22", "tw20"):
        print(__doc__)
        return 2
    mode, src, temiz, work = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    return tw22(src, temiz, work) if mode == "tw22" else tw20(src, temiz, work)


if __name__ == "__main__":
    sys.exit(main())
