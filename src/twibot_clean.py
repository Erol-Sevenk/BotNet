"""TwiBot Parquet → temiz katman (plan: docs/plans/2026-10-29-twibot-temizlik.md).

Girdi: twibot_to_parquet.py çıktıları <klasör>/twibot22, <klasör>/twibot20 (dokunulmaz; hangisi varsa).
Çıktı: <klasör>/<ad>_temiz/
    user.parquet           verified/protected BOOLEAN; metinler kırpılmış, '' / 'None' / 'null' → NULL;
                           2006 öncesi created_at → NULL + tarih_gecersiz bayrağı; yalnız NULL içeren sütunlar atılır
    user_features.parquet  id + türetilmiş özellikler (etiket yok; label.parquet ile id üzerinden birleştirilir)
    label.parquet          kopya
    edge/relation=<tip>/   tekrarlayan kenarlar ve öz döngüler atılmış
                           okuma: read_parquet('edge/*/*.parquet', hive_partitioning=true)
    list.parquet, hashtag.parquet  varsa kopya
    kontrol.json           tüm sayılar (atılan sütunlar, kenar kontrolleri, referans tarih, takip sınırı histogramı)
<klasör>/twibot_ortak_hesap.parquet  iki temiz katman da varsa: ortak hesaplar, iki setteki etiket ve split
Önce <çıktı>.tmp'ye yazar, bitince adını değiştirir; hedef varsa atlar. Ekrana yalnız sayılar basılır.

Kullanım: python src/twibot_clean.py <işlenmiş_klasörü>
"""
import json
import shutil
import sys
from pathlib import Path

import duckdb

DATASETS = ["twibot22", "twibot20"]
BOOL_COLS = ["verified", "protected"]
NULL_TEXT = ("", "None", "null")
MIN_DATE = "2006-01-01"  # Twitter 2006'da açıldı; öncesi (1970 vb.) varsayılan değer
FOLLOW_LIMIT = (4990, 5010)  # takip sınırı (5.000) bandı; kontrol.json'daki histogramla doğrulanır
FOLLOW_PAIRS = [("following", "followers"), ("friend", "follow")]
NODE_TABLES = {"u": "user.parquet", "l": "list.parquet", "h": "hashtag.parquet"}  # tweet'ler henüz Parquet'te yok


def q(path: Path) -> str:
    """Dosya yolunu SQL dize sabitine çevirir."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def one(con, sql: str):
    return con.execute(sql).fetchall()[0][0]


def users(con, src: Path, out: Path, report: dict, skip: tuple = ()) -> None:
    """skip: çıktıya alınmayacak sütunlar (Cresci: toplama zamanı)."""
    exclude = f" EXCLUDE ({', '.join(map(ident, skip))})" if skip else ""
    con.execute(f"CREATE OR REPLACE TEMP VIEW raw_user AS SELECT *{exclude} FROM read_parquet({q(src / 'user.parquet')})")
    select = []
    for col, typ, *_ in con.execute("DESCRIBE raw_user").fetchall():
        c = ident(col)
        if col in BOOL_COLS and typ != "BOOLEAN":  # TwiBot-20: 'True ' / 'False '
            v = f"lower(trim(CAST({c} AS VARCHAR)))"
            select.append(f"CASE WHEN {v} IN ('true', '1') THEN true WHEN {v} IN ('false', '0') THEN false END AS {c}")
        elif col == "created_at":
            select.append(f"CASE WHEN {c} >= TIMESTAMPTZ '{MIN_DATE}' THEN {c} END AS {c}")
            select.append(f"({c} IS NULL OR {c} < TIMESTAMPTZ '{MIN_DATE}') AS tarih_gecersiz")
        elif typ == "VARCHAR" and col != "id":
            nulls = ", ".join(f"'{s}'" for s in NULL_TEXT)
            select.append(f"CASE WHEN trim({c}) IN ({nulls}) THEN NULL ELSE trim({c}) END AS {c}")
        else:
            select.append(c)
    con.execute(f"CREATE OR REPLACE TEMP TABLE clean_user AS SELECT {', '.join(select)} FROM raw_user")

    cols = [d[0] for d in con.execute("SELECT * FROM clean_user LIMIT 0").description]
    raw_cols = [d[0] for d in con.execute("SELECT * FROM raw_user LIMIT 0").description]
    after = dict(zip(cols, con.execute("SELECT " + ", ".join(f"count({ident(c)})" for c in cols)
                                       + " FROM clean_user").fetchall()[0]))
    before = dict(zip(raw_cols, con.execute("SELECT " + ", ".join(f"count({ident(c)})" for c in raw_cols)
                                            + " FROM raw_user").fetchall()[0]))
    dropped = [c for c in cols if after[c] == 0]
    keep = [c for c in cols if c not in dropped]
    con.execute(f"COPY (SELECT {', '.join(map(ident, keep))} FROM clean_user) TO {q(out / 'user.parquet')} (FORMAT parquet)")

    n = one(con, "SELECT count(*) FROM clean_user")
    nulled = {c: before[c] - after[c] for c in keep if c in before and before[c] != after[c]}
    bad_dates = one(con, "SELECT count(*) FROM clean_user WHERE tarih_gecersiz")
    report["user"] = {"satir": n, "atilan_sutunlar": dropped, "null_yapilan": nulled, "tarih_gecersiz": bad_dates}
    print(f"user.parquet: {n:,} satır, {len(keep)} sütun · atılan {dropped} · NULL yapılan {nulled} · "
          f"tarih_gecersiz {bad_dates:,}", flush=True)


def features(con, out: Path, report: dict) -> None:
    ref = one(con, "SELECT CAST(max(created_at) AS VARCHAR) FROM clean_user")  # metin: Python'a pytz'siz gelsin
    lo, hi = FOLLOW_LIMIT
    con.execute(f"""COPY (
        SELECT id,
               followers_count / (following_count + 1.0) AS takipci_takip_orani,
               date_diff('day', created_at, TIMESTAMPTZ '{ref}') AS hesap_yasi_gun,
               year(created_at) AS acilis_yili,
               description IS NOT NULL AS aciklama_var,
               location IS NOT NULL AS konum_var,
               url IS NOT NULL AS link_var,
               coalesce(profile_image_url ILIKE '%default_profile%', false) AS varsayilan_resim,
               length(username) AS kullanici_adi_uzunluk,
               length(regexp_replace(username, '[^0-9]', '', 'g')) / greatest(length(username), 1)
                   AS kullanici_adi_rakam_orani,
               length(name) AS ad_uzunluk,
               following_count BETWEEN {lo} AND {hi} AS takip_siniri
        FROM clean_user
    ) TO {q(out / 'user_features.parquet')} (FORMAT parquet)""")
    hist = con.execute("""SELECT 10 * (following_count // 10) AS kova, count(*) FROM clean_user
                          WHERE following_count BETWEEN 4900 AND 5099 GROUP BY 1 ORDER BY 1""").fetchall()
    limit = one(con, f"SELECT count(*) FROM read_parquet({q(out / 'user_features.parquet')}) WHERE takip_siniri")
    report["ozellik"] = {"referans_tarih": ref,"takip_siniri_bandi": list(FOLLOW_LIMIT),
                         "takip_siniri_hesap": limit, "takip_4900_5100_histogram": {str(k): c for k, c in hist}}
    print(f"user_features.parquet: referans tarih {ref[:10]} · takip sınırında {limit:,} hesap", flush=True)


def edges(con, src: Path, out: Path, report: dict) -> None:
    con.execute(f"CREATE OR REPLACE TEMP VIEW raw_edge AS SELECT * FROM "
                f"read_parquet({q(src / 'edge' / '*' / '*.parquet')}, hive_partitioning=true)")
    nodes = [f"SELECT id FROM read_parquet({q(out / f)})" for f in NODE_TABLES.values() if (out / f).is_file()]
    con.execute(f"CREATE OR REPLACE TEMP TABLE node_id AS {' UNION ALL '.join(nodes)}")
    known = ", ".join(f"'{p}'" for p, f in NODE_TABLES.items() if (out / f).is_file())

    stats = {}
    rels = con.execute("SELECT relation, count(*), count(*) FILTER (source_id = target_id) "
                       "FROM raw_edge GROUP BY 1 ORDER BY 2 DESC").fetchall()
    for rel, n, self_loops in rels:  # ilişki başına: DISTINCT belleğe sığsın
        target = out / "edge" / f"relation={rel}"
        target.mkdir(parents=True)
        con.execute(f"""COPY (SELECT DISTINCT source_id, target_id FROM raw_edge
                              WHERE relation = '{rel}' AND source_id <> target_id)
                        TO {q(target / 'data_0.parquet')} (FORMAT parquet)""")
        e = f"read_parquet({q(target / 'data_0.parquet')})"
        kept = one(con, f"SELECT count(*) FROM {e}")
        dangling = {end: one(con, f"SELECT count(*) FROM {e} x ANTI JOIN node_id n ON x.{end} = n.id "
                                  f"WHERE left(x.{end}, 1) IN ({known})")
                    for end in ("source_id", "target_id")}
        stats[rel] = {"once": n, "oz_dongu": self_loops, "tekrar": n - self_loops - kept, "sonra": kept,
                      "kopuk_kaynak": dangling["source_id"], "kopuk_hedef": dangling["target_id"]}
        print(f"   {rel}: {n:,} → {kept:,} · öz döngü {self_loops:,} · tekrar {n - self_loops - kept:,} · "
              f"kopuk uç {dangling['source_id']:,} / {dangling['target_id']:,}", flush=True)
    report["edge"] = stats
    report["kopuk_uc_kontrol_edilen_onekler"] = known

    pairs = {}
    for a, b in FOLLOW_PAIRS:
        if a in stats and b in stats:
            ea, eb = (f"read_parquet({q(out / 'edge' / f'relation={r}' / 'data_0.parquet')})" for r in (a, b))
            pairs[f"{a}(x,y) & {b}(y,x)"] = one(
                con, f"SELECT count(*) FROM {ea} p JOIN {eb} r ON p.source_id = r.target_id AND p.target_id = r.source_id")
            pairs[f"{a}(x,y) & {b}(x,y)"] = one(
                con, f"SELECT count(*) FROM {ea} p JOIN {eb} r ON p.source_id = r.source_id AND p.target_id = r.target_id")
    report["takip_cifti"] = pairs
    print(f"edge/: {sum(s['sonra'] for s in stats.values()):,} kenar · takip çifti {pairs}", flush=True)


def clean(src: Path, out: Path) -> None:
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")  # büyük COPY'lerde bellek kullanımını düşürür
    con.execute("SET TimeZone = 'UTC'")
    report = {"kaynak": src.name}
    for name in ("label.parquet", "list.parquet", "hashtag.parquet"):
        if (src / name).is_file():
            shutil.copy2(src / name, tmp / name)
    users(con, src, tmp, report)
    features(con, tmp, report)
    edges(con, src, tmp, report)
    con.close()
    (tmp / "kontrol.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.rename(out)
    print("Bitti →", out, flush=True)


def overlap(root: Path) -> None:
    out = root / "twibot_ortak_hesap.parquet"
    l22, l20 = (q(root / f"{ds}_temiz" / "label.parquet") for ds in DATASETS)
    con = duckdb.connect()
    con.execute(f"""COPY (
        SELECT id, b.label AS label_20, b.split AS split_20, a.label AS label_22, a.split AS split_22,
               coalesce(b.label <> a.label, false) AS etiket_celisik,
               coalesce(a.split IN ('val', 'test'), false) AS twibot22_degerlendirme
        FROM read_parquet({l22}) a JOIN read_parquet({l20}) b USING (id)
    ) TO {q(out.with_name(out.name + '.tmp'))} (FORMAT parquet)""")
    out.with_name(out.name + ".tmp").rename(out)
    n, both, conflict = con.execute(f"""SELECT count(*), count(*) FILTER (label_20 IS NOT NULL AND label_22 IS NOT NULL),
                                               count(*) FILTER (etiket_celisik) FROM read_parquet({q(out)})""").fetchall()[0]
    print(f"{out.name}: {n:,} ortak hesap · ikisinde de etiketli {both:,} · etiket çelişkili {conflict:,}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    for ds in DATASETS:
        src, out = root / ds, root / f"{ds}_temiz"
        if not src.is_dir():
            print(f"{src} yok, atlandı")
        elif out.exists():
            print(f"{out} zaten var, atlandı (yeniden yazmak için önce sil)")
        else:
            print(f"── {ds}", flush=True)
            clean(src, out)
    if all((root / f"{ds}_temiz").is_dir() for ds in DATASETS):
        if (root / "twibot_ortak_hesap.parquet").exists():
            print("twibot_ortak_hesap.parquet zaten var, atlandı")
        else:
            overlap(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
