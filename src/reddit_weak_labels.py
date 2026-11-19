"""Reddit zayıf etiket skoru (plan: docs/plans/2026-11-19-zayif-etiket.md).

Yazar başına dört bağımsız sinyal + skor; "en az iki sinyal = şüpheli" (karar 4, 7) ve altın set katmanları için.
Reddit'te iddia "bot" değil, "şüpheli / koordineli hesap".

Girdi : <İŞLENMİŞ>/reddit_temiz/  author, post, comment, url .parquet + edge_turetilmis/
        <İŞLENMİŞ>/kisaltici.parquet, <İŞLENMİŞ>/reddit_hesap_yasi.parquet
        --osint   url_archive.sqlite (HAM/osint-feeds/; yoksa OSINT eşleşmesi atlanır)
        --metamask MetaMask eth-phishing-detect src/config.json (commit METAMASK_COMMIT; SHA-256 kontrol edilir)
Çıktı : <İŞLENMİŞ>/reddit_temiz/zayif_etiket.parquet          yazar başına sinyaller, skor
        <İŞLENMİŞ>/reddit_temiz/zayif_etiket_kontrol.json     sayılar, örtüşme, doğrulama, eşik duyarlılığı
⛔ Döngüsellik: bu tablodaki sütunlar ve sinyali üreten bilgi modele özellik olarak verilmez.
Önce .tmp'ye yazar, bitince adını değiştirir; hedef varsa atlar. Ekrana yalnız sayılar basılır (metin ve link yok).

Kullanım: python src/reddit_weak_labels.py <İŞLENMİŞ klasörü> --metamask <config.json> [--osint <url_archive.sqlite>] [--out <klasör>]
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import duckdb

from twibot_tweets import q, url_sql

METAMASK_COMMIT = "86642e99513b04fca6df31c98e101eddbc64cd97"
METAMASK_SHA256 = "4f2d632a260f18e87149fdc06ee4ff63c390f3964c8c9ca33d49c64fe1aa8dcc"
METAMASK_URL = f"https://raw.githubusercontent.com/MetaMask/eth-phishing-detect/{METAMASK_COMMIT}/src/config.json"

GENC_GUN, GUNLUK_ICERIK, MIN_ICERIK = 30, 5, 5   # s_genc_hizli
KOPYA_KARAKTER, KOPYA_YAZAR = 80, 3             # s_kopya_metin
CO_URL_AGIRLIK = 2                              # s_koordinasyon (es_zamanli her zaman)
SINYALLER = ["s_zararli_link", "s_genc_hizli", "s_kopya_metin", "s_koordinasyon"]
DUYARLILIK = {"genc_gun": [30, 90], "gunluk_icerik": [5, 10], "kopya_yazar": [3, 5], "co_url_agirlik": [1, 2, 3]}


def rows(con, sql: str) -> list:
    return con.execute(sql).fetchall()


def load(con, root: Path, metamask: Path, osint: Path | None, report: dict) -> None:
    R = root / "reddit_temiz"
    for name in ("author", "post", "comment", "url"):
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet({q(R / f'{name}.parquet')})")
    con.execute(f"CREATE VIEW kenar AS SELECT * FROM read_parquet({q(R / 'edge_turetilmis' / '*' / '*.parquet')}, "
                "hive_partitioning=true)")
    con.execute(f"CREATE VIEW kisaltici AS SELECT * FROM read_parquet({q(root / 'kisaltici.parquet')})")
    con.execute(f"CREATE VIEW hesap_yasi AS SELECT * FROM read_parquet({q(root / 'reddit_hesap_yasi.parquet')})")

    raw = metamask.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != METAMASK_SHA256:
        raise SystemExit(f"MetaMask config.json SHA-256 farklı ({digest[:12]}…); beklenen commit {METAMASK_COMMIT[:7]}")
    cfg = json.loads(raw)
    con.execute("CREATE TABLE mm_black AS SELECT DISTINCT lower(unnest(?::VARCHAR[])) AS dom", [cfg["blacklist"]])
    con.execute("CREATE TABLE mm_white AS SELECT DISTINCT lower(unnest(?::VARCHAR[])) AS dom", [cfg["whitelist"]])
    report["metamask"] = {"commit": METAMASK_COMMIT, "sha256": digest, "kara_liste": len(cfg["blacklist"]),
                          "beyaz_liste": len(cfg["whitelist"])}

    if osint and osint.is_file():
        con.execute("INSTALL sqlite; LOAD sqlite")
        con.execute(f"ATTACH {q(osint)} AS osint (TYPE sqlite, READ_ONLY)")
        con.execute(f"CREATE TABLE osint_url AS {url_sql('SELECT url, source FROM osint.urls', 'source')}")
        report["osint"] = {"kaynak": dict(rows(con, "SELECT source, count(*) FROM osint_url GROUP BY 1 ORDER BY 1")),
                           "ilk_son": [str(x) for x in rows(con, "SELECT min(first_seen), max(first_seen) FROM osint.urls")[0]]}
    else:
        con.execute("CREATE TABLE osint_url (url_norm VARCHAR, source VARCHAR)")
        report["osint"] = "dosya yok, atlandı"


def signals(con, report: dict) -> None:
    # dış linkler: kısa linkler açılmış hedefle
    con.execute("""CREATE TABLE link AS
        SELECT u.author_id, coalesce(k.hedef_url_norm, u.url_norm) AS n, coalesce(k.hedef_domain, u.domain) AS d
        FROM url u LEFT JOIN kisaltici k USING (url_norm)
        WHERE NOT u.reddit_ici AND u.author_id IS NOT NULL""")
    # alan adı ve üst alan adları (en az iki etiket): a.b.c.com → a.b.c.com, b.c.com, c.com
    con.execute("""CREATE TABLE link_dom AS
        SELECT DISTINCT d, unnest([array_to_string(list_slice(p, i, len(p)), '.') FOR i IN range(1, len(p))]) AS ust
        FROM (SELECT DISTINCT d, string_split(d, '.') AS p FROM link WHERE d LIKE '%.%')""")
    con.execute("""CREATE TABLE zararli_dom AS
        SELECT DISTINCT d FROM link_dom WHERE ust IN (SELECT dom FROM mm_black)
        EXCEPT SELECT DISTINCT d FROM link_dom WHERE ust IN (SELECT dom FROM mm_white)""")
    con.execute("""CREATE TABLE z_link AS
        SELECT author_id,
               count(DISTINCT d) FILTER (d IN (SELECT d FROM zararli_dom)) AS metamask_alan_adi,
               count(DISTINCT n) FILTER (n IN (SELECT url_norm FROM osint_url)) AS osint_url
        FROM link GROUP BY 1""")

    con.execute("""CREATE TABLE z_yas AS
        SELECT a.author_id, a.gonderi + a.yorum AS icerik,
               date_diff('day', h.ilk_etkinlik, a.ilk) AS yas_gun_ilkte,
               (a.gonderi + a.yorum) / greatest(date_diff('day', a.ilk, a.son) + 1, 1) AS gunluk_icerik
        FROM author a LEFT JOIN hesap_yasi h USING (author_id)""")

    con.execute(f"""CREATE TABLE metin AS
        SELECT author_id, trim(regexp_replace(lower(txt), '[^a-z0-9]+', ' ', 'g')) AS m FROM (
            SELECT author_id, body AS txt FROM comment
            WHERE metin_durumu = 'dolu' AND author_id IS NOT NULL AND NOT coalesce(moderator, false)
            UNION ALL
            SELECT author_id, concat_ws(' ', title, selftext) FROM post WHERE author_id IS NOT NULL)
        WHERE author_id NOT IN (SELECT author_id FROM author WHERE ad_bot_kalibi)""")
    con.execute(f"""CREATE TABLE kopya AS
        SELECT m, count(DISTINCT author_id) AS yazar FROM metin WHERE length(m) >= {KOPYA_KARAKTER}
        GROUP BY 1 HAVING count(DISTINCT author_id) >= 2""")
    con.execute("""CREATE TABLE z_kopya AS
        SELECT t.author_id, max(k.yazar) AS kopya_max_yazar FROM metin t JOIN kopya k USING (m) GROUP BY 1""")

    con.execute("""CREATE TABLE z_koord AS
        SELECT x AS author_id, count(*) FILTER (relation = 'es_zamanli') AS es_zamanli_kenar,
               max(weight) FILTER (relation = 'co_url') AS co_url_max_agirlik,
               count(*) FILTER (relation = 'co_url') AS co_url_kenar
        FROM (SELECT relation, weight, source_id AS x FROM kenar WHERE relation IN ('co_url', 'es_zamanli')
              UNION ALL SELECT relation, weight, target_id FROM kenar WHERE relation IN ('co_url', 'es_zamanli'))
        GROUP BY 1""")

    con.execute("""CREATE TABLE z_kald AS
        SELECT author_id, avg(CAST(metin_durumu = 'kaldirildi' AS DOUBLE)) AS kaldirilma_orani FROM (
            SELECT author_id, metin_durumu FROM comment UNION ALL SELECT author_id, metin_durumu FROM post)
        WHERE author_id IS NOT NULL GROUP BY 1""")

    con.execute(f"""CREATE TABLE ham AS
        SELECT a.author_id, y.icerik, y.yas_gun_ilkte, y.gunluk_icerik,
               coalesce(l.metamask_alan_adi, 0) AS metamask_alan_adi, coalesce(l.osint_url, 0) AS osint_url,
               coalesce(k.kopya_max_yazar, 0) AS kopya_max_yazar,
               coalesce(c.es_zamanli_kenar, 0) AS es_zamanli_kenar, coalesce(c.co_url_kenar, 0) AS co_url_kenar,
               coalesce(c.co_url_max_agirlik, 0) AS co_url_max_agirlik,
               a.ad_bot_kalibi AS bot_adi, d.kaldirilma_orani
        FROM author a JOIN z_yas y USING (author_id) LEFT JOIN z_link l USING (author_id)
        LEFT JOIN z_kopya k USING (author_id) LEFT JOIN z_koord c USING (author_id) LEFT JOIN z_kald d USING (author_id)""")


def flags(genc_gun=GENC_GUN, gunluk=GUNLUK_ICERIK, kopya_yazar=KOPYA_YAZAR, co_url=CO_URL_AGIRLIK) -> str:
    """Sinyal ifadeleri (eşik duyarlılığı aynı ifadeyle hesaplanır)."""
    return f"""metamask_alan_adi > 0 OR osint_url > 0 AS s_zararli_link,
        coalesce(yas_gun_ilkte <= {genc_gun} AND gunluk_icerik >= {gunluk} AND icerik >= {MIN_ICERIK}, false) AS s_genc_hizli,
        kopya_max_yazar >= {kopya_yazar} AS s_kopya_metin,
        es_zamanli_kenar > 0 OR co_url_max_agirlik >= {co_url} AS s_koordinasyon"""


def write(con, out: Path) -> None:
    skor = " + ".join(f"CAST({s} AS INT)" for s in SINYALLER)
    con.execute(f"""CREATE TABLE zayif AS
        SELECT *, {skor} AS skor, {skor} >= 2 AS supheli FROM (
            SELECT author_id, {flags()}, icerik, yas_gun_ilkte, gunluk_icerik, metamask_alan_adi, osint_url,
                   kopya_max_yazar, es_zamanli_kenar, co_url_kenar, co_url_max_agirlik, bot_adi, kaldirilma_orani
            FROM ham)""")
    con.execute(f"COPY (SELECT * FROM zayif ORDER BY author_id) TO {q(out)} (FORMAT parquet)")


def check(con, report: dict) -> None:
    n = rows(con, "SELECT count(*), count(*) FILTER (icerik >= 5) FROM zayif")[0]
    report["yazar"] = {"tum": n[0], "en_az_5_icerik": n[1],
                       "hesap_yasi_yok": rows(con, "SELECT count(*) FROM zayif WHERE yas_gun_ilkte IS NULL")[0][0]}
    report["sinyal"] = {s: rows(con, f"SELECT count(*) FILTER ({s}) FROM zayif")[0][0] for s in SINYALLER}
    report["sinyal_ayrinti"] = dict(zip(
        ["metamask_yazar", "osint_yazar", "metamask_alan_adi", "es_zamanli_yazar", "co_url_esik_yazar"],
        rows(con, f"""SELECT count(*) FILTER (metamask_alan_adi > 0), count(*) FILTER (osint_url > 0),
                             (SELECT count(*) FROM zararli_dom WHERE d IN (SELECT d FROM link)),
                             count(*) FILTER (es_zamanli_kenar > 0), count(*) FILTER (co_url_max_agirlik >= {CO_URL_AGIRLIK})
                      FROM zayif""")[0]))
    report["ortusme"] = {f"{a} & {b}": rows(con, f"SELECT count(*) FILTER ({a} AND {b}) FROM zayif")[0][0]
                         for i, a in enumerate(SINYALLER) for b in SINYALLER[i + 1:]}
    report["skor"] = {str(k): v for k, v in rows(con, "SELECT skor, count(*) FROM zayif GROUP BY 1 ORDER BY 1")}
    report["supheli"] = rows(con, "SELECT count(*) FILTER (supheli) FROM zayif")[0][0]
    report["bot_adi"] = {"yazar": rows(con, "SELECT count(*) FILTER (bot_adi) FROM zayif")[0][0],
                         "sinyalli": rows(con, "SELECT count(*) FILTER (bot_adi AND skor > 0) FROM zayif")[0][0]}

    # doğrulama: ≥5 içerikli yazarlarda kaldırılma oranı (karar 8'in mantığı)
    base = rows(con, "SELECT avg(kaldirilma_orani) FROM zayif WHERE icerik >= 5")[0][0]
    dog = {"taban_ortalama": None if base is None else round(base, 4)}
    for s in SINYALLER + ["supheli", "bot_adi"]:
        cnt, avg = rows(con, f"SELECT count(*), avg(kaldirilma_orani) FROM zayif WHERE icerik >= 5 AND {s}")[0]
        dog[s] = {"yazar": cnt, "ortalama": None if avg is None else round(avg, 4),
                  "taban_orani": None if avg is None or not base else round(avg / base, 2)}
    report["dogrulama_kaldirilma"] = dog

    sens = {}
    for key, values in DUYARLILIK.items():
        for v in values:
            kw = {"genc_gun": "genc_gun", "gunluk_icerik": "gunluk", "kopya_yazar": "kopya_yazar",
                  "co_url_agirlik": "co_url"}[key]
            sig = {"genc_gun": "s_genc_hizli", "gunluk_icerik": "s_genc_hizli", "kopya_yazar": "s_kopya_metin",
                   "co_url_agirlik": "s_koordinasyon"}[key]
            sens[f"{key}={v}"] = rows(con, f"SELECT count(*) FILTER ({sig}) FROM (SELECT {flags(**{kw: v})} FROM ham)")[0][0]
    report["esik_duyarlilik"] = sens


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("islenmis", type=Path)
    ap.add_argument("--metamask", type=Path, required=True)
    ap.add_argument("--osint", type=Path)
    ap.add_argument("--out", type=Path, help="çıktı klasörü (varsayılan: <İŞLENMİŞ>/reddit_temiz)")
    a = ap.parse_args()
    out_dir = a.out or a.islenmis / "reddit_temiz"
    out, ctl = out_dir / "zayif_etiket.parquet", out_dir / "zayif_etiket_kontrol.json"
    if out.exists():
        print(f"{out} zaten var, atlandı (yeniden yazmak için önce sil)")
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    report = {"esikler": {"genc_gun": GENC_GUN, "gunluk_icerik": GUNLUK_ICERIK, "min_icerik": MIN_ICERIK,
                          "kopya_karakter": KOPYA_KARAKTER, "kopya_yazar": KOPYA_YAZAR, "co_url_agirlik": CO_URL_AGIRLIK}}
    load(con, a.islenmis, a.metamask, a.osint, report)
    signals(con, report)
    tmp = out.with_name(out.name + ".tmp")
    write(con, tmp)
    check(con, report)
    con.close()
    ctl.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(out)

    print(f"yazar {report['yazar']['tum']:,} (≥5 içerik {report['yazar']['en_az_5_icerik']:,}) · "
          f"hesap yaşı yok {report['yazar']['hesap_yasi_yok']:,}")
    print("sinyal:", report["sinyal"], "· ayrıntı:", report["sinyal_ayrinti"])
    print("örtüşme:", report["ortusme"])
    print("skor:", report["skor"], "· şüpheli (≥2):", report["supheli"], "· bot adı:", report["bot_adi"])
    print("kaldırılma (≥5 içerik; taban oranı):",
          {k: v if k == "taban_ortalama" else (v["yazar"], v["taban_orani"]) for k, v in report["dogrulama_kaldirilma"].items()})
    print("eşik duyarlılığı:", report["esik_duyarlilik"])
    print("Bitti →", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
