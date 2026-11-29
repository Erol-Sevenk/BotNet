"""MetaMask kara listesiyle link eşleşmesi: Reddit + Bluesky + TwiBot-22 → threat_score (plan: docs/plans/2026-11-29-metamask-tehdit.md).

Eşleşme alan adı düzeyinde (alan adı ya da üst alan adı kara listede, hiçbiri beyaz listede değil; fuzzylist yok; metamask.py).
Reddit ve Bluesky kısa linkleri kisaltici.parquet hedefiyle; TwiBot-22 kısa linkleri açılmadı (~%15, eşleşme kaçar).
Çıktı yalnız eşleşen linkler (threat_score = 1); tabloda olmayan link = 0. Ekrana ve özete yalnız toplu sayı.
⚠️ Reddit'te zayıf etiket MetaMask'tan → Reddit'te threat_score modele özellik olarak verilmez.

Kullanım:
    python src/metamask_tehdit.py <İŞLENMİŞ> --metamask <config.json> --out <klasör>
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb

import metamask as mm
from twibot_tweets import q


def linkler(con, root: Path) -> None:
    """link(platform, author_id, url_norm, d, crypto): dış linkler; Reddit / Bluesky kısa linkleri açılmış hedefin alan adıyla."""
    k = q(root / "kisaltici.parquet")
    con.execute(f"""CREATE TABLE link AS
        SELECT 'reddit' AS platform, u.author_id, u.url_norm, coalesce(k.hedef_domain, u.domain) AS d, NULL::BOOLEAN AS crypto
        FROM read_parquet({q(root / 'reddit_temiz' / 'url.parquet')}) u LEFT JOIN read_parquet({k}) k USING (url_norm)
        WHERE NOT u.reddit_ici
        UNION ALL
        SELECT 'bluesky', u.author_id, u.url_norm, coalesce(k.hedef_domain, u.domain), u.crypto
        FROM read_parquet({q(root / 'bluesky' / 'url_*.parquet')}) u LEFT JOIN read_parquet({k}) k USING (url_norm)
        UNION ALL
        SELECT 'twibot22', author_id, url_norm, domain, NULL
        FROM read_parquet({q(root / 'twibot22_temiz' / 'tweet_url' / '*' / '*.parquet')})
        WHERE NOT ic_link""")


def uret(root: Path, metamask_yolu: Path, out: Path) -> dict:
    con = duckdb.connect()
    ozet = {"metamask": mm.yukle(con, metamask_yolu)}
    linkler(con, root)
    mm.zararli_alan_adlari(con, "SELECT DISTINCT d FROM link WHERE d IS NOT NULL")
    con.execute("CREATE TABLE es AS SELECT l.*, z.eslesen FROM link l JOIN zararli_dom z USING (d)")

    kaynak = f"metamask:{mm.METAMASK_COMMIT[:7]}"
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "metamask_url.parquet.tmp"
    con.execute(f"""COPY (SELECT DISTINCT platform, url_norm, d AS domain, eslesen AS eslesen_alan_adi,
                                 1 AS threat_score, '{kaynak}' AS kaynak
                          FROM es ORDER BY platform, url_norm) TO {q(tmp)} (FORMAT parquet)""")
    tmp.replace(out / "metamask_url.parquet")

    ozet["platform"] = {p: {"satir": s, "eslesen_satir": es, "eslesen_link": l, "eslesen_alan_adi": a, "eslesen_yazar": y}
                        for p, s, es, l, a, y in con.execute("""
        SELECT platform, count(*), count(z.d), count(DISTINCT url_norm) FILTER (z.d IS NOT NULL),
               count(DISTINCT z.d), count(DISTINCT author_id) FILTER (z.d IS NOT NULL)
        FROM link LEFT JOIN zararli_dom z USING (d) GROUP BY 1 ORDER BY 1""").fetchall()}
    ozet["en_sik_alan_adi"] = {p: dict(con.execute(  # alan adı = kamuya açık kara liste girdisi, hesap değil
        "SELECT eslesen, count(DISTINCT url_norm) n FROM es WHERE platform = ? GROUP BY 1 ORDER BY n DESC, 1 LIMIT 10", [p]).fetchall())
        for p in ozet["platform"]}

    # TwiBot-22: eşleşen yazarların bot oranı (split başına) ve taban — MetaMask etiketli veride sinyal veriyor mu?
    con.execute(f"CREATE TABLE etiket AS SELECT id AS author_id, label, split FROM read_parquet({q(root / 'twibot22_temiz' / 'label.parquet')})")
    con.execute("""CREATE TABLE tw_yazar AS SELECT author_id, bool_or(z.d IS NOT NULL) AS eslesti
                   FROM link LEFT JOIN zararli_dom z USING (d) WHERE platform = 'twibot22' GROUP BY 1""")
    ozet["twibot22_bot_orani"] = {s: {"linkli_yazar": n, "linkli_bot_orani": round(t, 4), "eslesen_yazar": ne,
                                      "eslesen_bot_orani": None if ne == 0 else round(te, 4)}
                                  for s, n, t, ne, te in con.execute("""
        SELECT split, count(*), avg((label = 'bot')::INT), count(*) FILTER (eslesti),
               avg((label = 'bot')::INT) FILTER (eslesti)
        FROM tw_yazar JOIN etiket USING (author_id) GROUP BY 1 ORDER BY 1""").fetchall()}

    # Bluesky: eşleşen linklerin crypto bayrağıyla örtüşmesi (satır düzeyinde)
    t, c, et, ec = con.execute("""SELECT count(*), count(*) FILTER (crypto), count(z.d), count(z.d) FILTER (crypto)
        FROM link LEFT JOIN zararli_dom z USING (d) WHERE platform = 'bluesky'""").fetchone()
    ozet["bluesky_crypto"] = {"satir": t, "crypto_satir": c, "eslesen_satir": et, "eslesen_ve_crypto": ec,
                              "eslesenlerde_crypto_orani": None if et == 0 else round(ec / et, 4),
                              "tabanda_crypto_orani": round(c / t, 4) if t else None}
    con.close()
    (out / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    return ozet


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("islenmis", type=Path)
    ap.add_argument("--metamask", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    x = ap.parse_args()
    print(json.dumps(uret(x.islenmis, x.metamask, x.out), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
