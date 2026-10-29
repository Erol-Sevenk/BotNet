"""TwiBot-22 / TwiBot-20-Format22 → Parquet (plan: docs/plans/2026-10-25-twibot-parquet.md).

Girdi klasöründe label.csv, split.csv, edge.csv ve user.json zorunlu; list.json, hashtag.json varsa işlenir.
TwiBot-20-Format22'de user.json yok: kullanıcılar tweet'lerle birlikte node.json'da → yalnız 'u…' kayıtları,
ilk kullanıcı kaydının alanlarıyla alınır (TwiBot-22 user.parquet ile aynı sütunlar).
Tweet'ler bu betiğin kapsamında değil (docs/plans/2026-10-24-twibot-yukleme.md 7. adım).

Çıktı:
    label.parquet          id, label, split (label.csv ile split.csv birleşimi)
    edge/relation=<tip>/   source_id, target_id
                           okuma: read_parquet('edge/*/*.parquet', hive_partitioning=true)
    user.parquet           public_metrics sütunlara açık, created_at zaman damgası, iç içe alanlar JSON metni
    list.parquet, hashtag.parquet
Önce <çıktı>.tmp'ye yazar, bitince adını değiştirir; hedef varsa durur. Ekrana yalnız sayılar basılır.

Kullanım: python src/twibot_to_parquet.py <ham_klasörü> <çıktı_klasörü>
"""
import json
import shutil
import sys
from pathlib import Path

import duckdb

REQUIRED = ["label.csv", "split.csv", "edge.csv"]
USER_SOURCES = ["user.json", "node.json"]  # biri yeterli; node.json = TwiBot-20-Format22
OPTIONAL_JSON = ["list.json", "hashtag.json"]
NESTED = ("STRUCT", "MAP", "[]", "JSON", "UNION")  # Parquet'e JSON metni olarak yazılır


def q(path: Path) -> str:
    """Dosya yolunu SQL dize sabitine çevirir."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def labels(con, src: Path, out: Path) -> None:
    con.execute(f"""COPY (
        SELECT COALESCE(l.id, s.id) AS id, l.label, s.split
        FROM read_csv({q(src / 'label.csv')}, header=true, all_varchar=true) l
        FULL OUTER JOIN read_csv({q(src / 'split.csv')}, header=true, all_varchar=true) s ON l.id = s.id
    ) TO {q(out / 'label.parquet')} (FORMAT parquet)""")
    t = f"read_parquet({q(out / 'label.parquet')})"
    n, no_label, no_split = con.execute(
        f"SELECT count(*), count(*) - count(label), count(*) - count(split) FROM {t}").fetchone()
    print(f"label.parquet: {n:,} satır · label'sız {no_label:,} · split'siz {no_split:,}", flush=True)
    for split, label, c in con.execute(f"SELECT split, label, count(*) FROM {t} GROUP BY ALL ORDER BY ALL").fetchall():
        print(f"   {split} / {label}: {c:,}")


def edges(con, src: Path, out: Path) -> None:
    csv = f"read_csv({q(src / 'edge.csv')}, header=true, all_varchar=true)"
    cols = {d[0] for d in con.execute(f"SELECT * FROM {csv} LIMIT 0").description}
    if not {"source_id", "relation", "target_id"} <= cols:
        raise SystemExit(f"edge.csv başlığı beklenmedik: {sorted(cols)}")
    # sütunlar adla seçilir: TwiBot-22'de sıra readme'den farklı (source_id,relation,target_id)
    con.execute(f"COPY (SELECT source_id, target_id, relation FROM {csv}) "
                f"TO {q(out / 'edge')} (FORMAT parquet, PARTITION_BY (relation))")
    rows = con.execute(f"SELECT relation, count(*) FROM read_parquet({q(out / 'edge' / '*' / '*.parquet')}, "
                       f"hive_partitioning=true) GROUP BY 1 ORDER BY 2 DESC").fetchall()
    print(f"edge/: {sum(c for _, c in rows):,} kenar, {len(rows)} ilişki tipi", flush=True)
    for rel, c in rows:
        print(f"   {rel}: {c:,}")


def first_user(path: Path) -> dict:
    """Tek satırlık dizinin başından ilk kullanıcı kaydını (id 'u…') okur."""
    with path.open(encoding="utf-8") as f:
        head = f.read(1 << 22)
    dec, i = json.JSONDecoder(), head.index("[") + 1
    try:
        while True:
            while head[i] in " \r\n\t,":
                i += 1
            obj, i = dec.raw_decode(head, i)
            if str(obj.get("id", "")).startswith("u"):
                return obj
    except (ValueError, IndexError):
        raise SystemExit(f"{path.name}: ilk 4 MB'ta kullanıcı kaydı bulunamadı")


def json_table(con, src: Path, out: Path, name: str, target: str = "", users_only: bool = False) -> None:
    """Tek satırlık JSON dizisini Parquet'e yazar; şema tüm dosya taranarak çıkarılır.

    users_only: yalnız 'u…' kayıtları ve ilk kullanıcı kaydındaki alanlar (karışık node.json için).
    """
    rel = f"read_json({q(src / name)}, format='array', sample_size=-1)"
    sample = first_user(src / name) if users_only else None
    types = {col: typ for col, typ, *_ in con.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall()}
    select = []
    for col in (sample if sample is not None else types):  # node.json: tweet'e özgü alanlar alınmaz, sıra kullanıcınınki
        c, typ = ident(col), types[col]
        if col == "public_metrics" and typ.startswith("STRUCT"):
            if sample is None:
                select.append(f"UNNEST({c})")  # followers_count, following_count, tweet_count, listed_count
            else:  # birleşik şemada tweet metrikleri de var → yalnız kullanıcınınkiler
                select += [f"{c}.{ident(k)} AS {ident(k)}" for k in sample[col]]
        elif col == "created_at" and typ == "VARCHAR":
            # TwiBot-22: '2009-04-21 01:24:56+00:00'; TwiBot-20: Twitter v1.1 'Tue Apr 21 01:24:56 +0000 2009 '
            select.append(f"COALESCE(TRY_CAST({c} AS TIMESTAMPTZ), "
                          f"try_strptime(trim({c}), '%a %b %d %H:%M:%S %z %Y')) AS {c}")
        elif "NULL" in typ or any(k in typ for k in NESTED):  # yalnız null içeren alan ('"NULL"') de
            select.append(f"CAST(to_json({c}) AS VARCHAR) AS {c}")
        else:
            select.append(c)
    target = out / (target or name.replace(".json", ".parquet"))
    where = " WHERE id LIKE 'u%'" if users_only else ""
    con.execute(f"COPY (SELECT {', '.join(select)} FROM {rel}{where}) TO {q(target)} (FORMAT parquet)")
    t = f"read_parquet({q(target)})"
    cols = [d[0] for d in con.execute(f"SELECT * FROM {t} LIMIT 0").description]
    n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    extra = ""
    if "created_at" in cols:
        extra = f" · created_at boş {con.execute(f'SELECT count(*) - count(created_at) FROM {t}').fetchone()[0]:,}"
    print(f"{target.name}: {n:,} satır, {len(cols)} sütun{extra}", flush=True)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    missing = [f for f in REQUIRED if not (src / f).is_file()]
    if not any((src / f).is_file() for f in USER_SOURCES):
        missing.append(" / ".join(USER_SOURCES))
    if missing:
        print("Eksik dosya:", ", ".join(missing))
        return 1
    if out.exists():
        print(f"{out} zaten var; silip yeniden çalıştır")
        return 1
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)

    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")  # büyük COPY'lerde bellek kullanımını düşürür
    con.execute("SET TimeZone = 'UTC'")
    labels(con, src, tmp)
    edges(con, src, tmp)
    if (src / "user.json").is_file():
        json_table(con, src, tmp, "user.json")
    else:
        json_table(con, src, tmp, "node.json", target="user.parquet", users_only=True)
    for name in OPTIONAL_JSON:
        if (src / name).is_file():
            json_table(con, src, tmp, name)
        else:
            print(f"{name} yok, atlandı")
    con.close()

    tmp.rename(out)
    print("Bitti →", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
