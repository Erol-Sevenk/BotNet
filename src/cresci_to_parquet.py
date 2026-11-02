"""Cresci-2017 → Parquet (planlar: docs/plans/2026-11-02-cresci-17.md, docs/plans/2026-11-02-cresci-tam-veri.md).

Girdi : datasets_full.csv.zip (yazarın paylaştığı tam sürüm; ham veri yeniden dağıtılamaz) ya da
        cresci-2017.csv.zip (Botometer kopyası; genuine tweet dosyası yarıda kesik).
        İç içe zip: datasets_full.csv/<grup>.csv.zip → <grup>.csv/users.csv, tweets.csv.
        SHA-256 data/raw/MANIFEST.csv ile karşılaştırılır; farklıysa durur.
Ham veride bilinenler (keşif, planların ilerleme bölümü):
  - tweet dosyalarında bozuk UTF-8 baytları → U+FFFD (dosya başına sayılır)
  - Botometer kopyasında genuine_accounts/tweets.csv yarıda kesik (phpMyAdmin hata satırları; hesapların ~%31'inin tweet'i var)
  - tam sürümde genuine_accounts/tweets.csv MySQL dökümü: başlık yok, kaçış '\\', NULL '\\N', geo enlem / boylam iki sütun
    → sabit sütun listesiyle okunur, '\\N' → 'NULL', enlem / boylam tek `geo` alanı (diğer tweet dosyalarıyla aynı 25 sütun);
    metindeki satır sonları silinir (phpMyAdmin dökümlerinde de silinmiş; kalırsa insanı ele verir)
  - bayraklar '1' / '' / 'NULL' = doğru / yanlış / bilinmiyor; ID alanlarında '0' = yok
  - traditional_spambots_1'de created_at Java long milisaniye ('…000L'), diğerlerinde Twitter v1.1 biçimi
  CSV'ler önce Python csv ile ayrıştırılıp düzgün biçimde yeniden yazılır (alan sayısı uymayan satır atlanır ve sayılır),
  sonra DuckDB okur; satır sayıları iki tarafta eşit olmalı.
Çıktı : <İŞLENMİŞ>/cresci17/
          user.parquet               TwiBot user.parquet sütun adları (+ Cresci'ye özgü profil alanları)
          label.parquet              id, label (genuine → human, diğer gruplar → bot), grup, test_set_1, test_set_2
          tweet.parquet              id, author_id, created_at, text, source, yanıt / retweet alanları, sayaçlar, grup
          crowdflower.parquet        kitle kaynaklı etiketleme, hesap başına (etiketleyici bilgisi yok)
          crowdflower_cevap.parquet  tek tek cevaplar (etiketleyici kimliği, kanal, serbest yorum yok)
          kontrol.json
        Alınmayanlar: etiketleyici dosyası (IP, şehir), tweet geo / place ham değeri (yalnız `konumlu`), hep boş alanlar.
Hata mesajları ham satır içerebileceği için ekrana yalnız sayılar basılır.

Kullanım:
    python src/cresci_to_parquet.py <datasets_full.csv.zip> <İŞLENMİŞ klasörü> <yerel çalışma klasörü>
"""
import codecs
import csv
import hashlib
import io
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

from twibot_tweets import connect, one, q, rows

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "raw" / "MANIFEST.csv"
NO_NULL = "__YOK__"  # DuckDB '' değerini NULL yapmasın: '' (yanlış) ile 'NULL' (bilinmiyor) ayrı
TWITTER_TIME = "%a %b %d %H:%M:%S %z %Y"
LOCAL_TIME = "%Y-%m-%d %H:%M:%S"
# tam sürümdeki başlıksız genuine tweets.csv (MySQL dökümü) sütunları; sıra eski başlıkla aynı, geo iki sütun
MYSQL_TWEET_COLS = ["id", "text", "source", "user_id", "truncated", "in_reply_to_status_id", "in_reply_to_user_id",
                    "in_reply_to_screen_name", "retweeted_status_id", "geo_lat", "geo_long", "place", "contributors",
                    "retweet_count", "reply_count", "favorite_count", "favorited", "retweeted", "possibly_sensitive",
                    "num_hashtags", "num_urls", "num_mentions", "created_at", "timestamp", "crawled_at", "updated"]
csv.field_size_limit(2**31 - 1)

_bad_bytes = [0]


def _count_replace(e):
    _bad_bytes[0] += e.end - e.start
    return "�", e.end


codecs.register_error("cresci_say", _count_replace)


def check_manifest(zip_path: Path) -> str:
    with MANIFEST.open(encoding="utf-8") as f:
        expected = {r["path"]: r["sha256"] for r in csv.DictReader(f)}.get(f"cresci-2017/{zip_path.name}")
    h = hashlib.sha256()
    with zip_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if expected is None:
        return "manifestte yok"
    if h.hexdigest() != expected:
        raise SystemExit("zip'in özeti manifestle farklı (bozuk yükleme?)")
    return "eşleşti"


def extract(zip_path: Path, work: Path) -> dict:
    """İç zip'leri açar, her CSV'yi Python csv ile ayrıştırıp work/<grup>/<dosya>.csv olarak yeniden yazar."""
    stats = {}
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if not info.filename.endswith(".csv.zip"):
                continue
            group = info.filename.split("/")[-1].removesuffix(".csv.zip")
            with zipfile.ZipFile(io.BytesIO(z.read(info))) as inner:
                for j in inner.infolist():
                    name = Path(j.filename).name
                    # klasör kaydı ('<grup>.csv/') da .csv ile bitiyor
                    if j.is_dir() or j.filename.startswith("__MACOSX") or not name.endswith(".csv") or "contributors" in name:
                        continue
                    out = work / group / name
                    out.parent.mkdir(parents=True, exist_ok=True)
                    mysql = is_mysql_dump(inner, j)
                    _bad_bytes[0] = n = bad = text_lf = 0
                    with inner.open(j) as raw, open(out, "w", encoding="utf-8", newline="") as fout:
                        text = io.TextIOWrapper(raw, encoding="utf-8", errors="cresci_say", newline="")
                        writer = csv.writer(fout, quoting=csv.QUOTE_ALL)
                        if mysql:
                            reader = csv.reader(text, escapechar="\\", doublequote=False)
                            head = MYSQL_TWEET_COLS
                            writer.writerow(head[:9] + ["geo"] + head[11:])
                        else:
                            reader = csv.reader(text)
                            head = next(reader)
                            writer.writerow(head)
                        for row in reader:
                            if len(row) != len(head):
                                bad += 1
                                continue
                            if mysql:
                                # phpMyAdmin dökümlerinde (diğer bütün dosyalar) metindeki satır sonları silinmiş;
                                # burada da silinir, yoksa "satır sonu var mı" insanı ele verir (sızıntı)
                                tweet = row[1].replace("\r", "").replace("\n", "")
                                text_lf += tweet != row[1]
                                # kaçış çözülünce '\N' → 'N'; metin hiç NULL değil, "N" gerçek tweet (eski dökümle doğrulandı)
                                row = ["NULL" if v == "N" else v for v in row]
                                row[1] = tweet
                                geo = "NULL" if row[9] == row[10] == "NULL" else f"{row[9]},{row[10]}"
                                row = row[:9] + [geo] + row[11:]
                            writer.writerow(row)
                            n += 1
                    stats[f"{group}/{name}"] = {"satir": n, "alan_sayisi_uymayan": bad, "bozuk_bayt": _bad_bytes[0],
                                                "bicim": "mysql_dokumu" if mysql else "csv_baslikli"}
                    if mysql:
                        stats[f"{group}/{name}"]["text_satir_sonu_silindi"] = text_lf
    return stats


def is_mysql_dump(inner: zipfile.ZipFile, info: zipfile.ZipInfo) -> bool:
    """Başlıksız MySQL dökümü: ilk alan sayı. Yalnız tweets.csv için sütun listesi biliniyor."""
    with inner.open(info) as raw:
        first = raw.readline(4096).decode("utf-8-sig", "replace")
    field = next(csv.reader([first], escapechar="\\", doublequote=False), [""])[0]
    if not field.isdigit():
        return False
    if Path(info.filename).name != "tweets.csv":
        raise SystemExit(f"başlıksız bilinmeyen dosya: {info.filename}")
    return True


def read_all(con, work: Path, name: str, table: str) -> None:
    """Gruplardaki aynı adlı CSV'leri sütun adına göre birleştirir (sütunlar gruptan gruba değişiyor)."""
    parts = [f"""SELECT *, '{p.parent.name}' AS grup FROM read_csv({q(p)}, header=true, all_varchar=true, delim=',',
                 quote='"', escape='"', nullstr='{NO_NULL}', strict_mode=true)"""
             for p in sorted(work.glob(f"*/{name}"))]
    con.execute(f"CREATE TEMP TABLE {table} AS " + " UNION ALL BY NAME ".join(parts))


def macros(con) -> None:
    con.execute("CREATE TEMP MACRO metin(x) AS CASE WHEN x IS NULL OR x = 'NULL' OR trim(x) = '' THEN NULL ELSE trim(x) END")
    con.execute("CREATE TEMP MACRO bayrak(x) AS CASE x WHEN '1' THEN true WHEN '' THEN false WHEN '0' THEN false END")
    con.execute("CREATE TEMP MACRO sayi(x) AS TRY_CAST(nullif(x, 'NULL') AS BIGINT)")
    con.execute("CREATE TEMP MACRO kimlik(x, p) AS CASE WHEN length(x) > 1 AND x <> 'NULL' THEN p || x END")
    # traditional_spambots_1: Java long milisaniye ('1183552203000L'); yerel timestamp sütunuyla 1–2 saat fark (CET/CEST) doğrulandı
    con.execute(f"""CREATE TEMP MACRO tw_zaman(x) AS CASE WHEN regexp_matches(x, '^[0-9]{{13}}L$')
                    THEN to_timestamp(CAST(left(x, 13) AS BIGINT) / 1000) ELSE try_strptime(nullif(x, 'NULL'), '{TWITTER_TIME}') END""")
    con.execute(f"CREATE TEMP MACRO yerel_zaman(x) AS try_strptime(nullif(x, 'NULL'), '{LOCAL_TIME}')")


def build(con) -> None:
    con.execute("""CREATE TEMP TABLE usr AS SELECT
        'u' || id AS id, tw_zaman(created_at) AS created_at, metin(screen_name) AS username, metin(name) AS name,
        metin(description) AS description, metin(location) AS location, metin(url) AS url,
        metin(profile_image_url) AS profile_image_url, bayrak(verified) AS verified, bayrak(protected) AS protected,
        sayi(followers_count) AS followers_count, sayi(friends_count) AS following_count,
        sayi(statuses_count) AS tweet_count, sayi(listed_count) AS listed_count, sayi(favourites_count) AS favourites_count,
        metin(lang) AS lang, metin(time_zone) AS time_zone, sayi(utc_offset) AS utc_offset,
        bayrak(default_profile) AS default_profile, bayrak(default_profile_image) AS default_profile_image,
        bayrak(geo_enabled) AS geo_enabled, bayrak(is_translator) AS is_translator,
        bayrak(profile_use_background_image) AS profile_use_background_image,
        bayrak(profile_background_tile) AS profile_background_tile, metin(profile_banner_url) AS profile_banner_url,
        metin(profile_background_image_url) AS profile_background_image_url,
        metin(profile_background_color) AS profile_background_color, metin(profile_text_color) AS profile_text_color,
        metin(profile_link_color) AS profile_link_color, metin(profile_sidebar_border_color) AS profile_sidebar_border_color,
        metin(profile_sidebar_fill_color) AS profile_sidebar_fill_color,
        yerel_zaman(crawled_at) AS crawled_at, yerel_zaman(updated) AS updated,
        created_at AS _created_raw
        FROM raw_users""")
    con.execute("""CREATE TEMP TABLE lbl AS SELECT 'u' || id AS id,
        CASE WHEN grup = 'genuine_accounts' THEN 'human' ELSE 'bot' END AS label, grup,
        coalesce(test_set_1 = '1', false) AS test_set_1, coalesce(test_set_2 = '1', false) AS test_set_2
        FROM raw_users""")
    con.execute("""CREATE TEMP TABLE tw AS SELECT
        't' || id AS id, 'u' || user_id AS author_id, tw_zaman(created_at) AS created_at, metin(text) AS text,
        metin(source) AS source, kimlik(in_reply_to_status_id, 't') AS in_reply_to_status_id,
        kimlik(in_reply_to_user_id, 'u') AS in_reply_to_user_id, kimlik(retweeted_status_id, 't') AS retweeted_status_id,
        coalesce(retweeted_status_id NOT IN ('0', '', 'NULL'), false) OR coalesce(starts_with(text, 'RT @'), false) AS retweet,
        sayi(retweet_count) AS retweet_count, sayi(favorite_count) AS favorite_count, sayi(reply_count) AS reply_count,
        sayi(num_hashtags) AS num_hashtags, sayi(num_urls) AS num_urls, sayi(num_mentions) AS num_mentions,
        bayrak(possibly_sensitive) AS possibly_sensitive, bayrak(truncated) AS truncated,
        coalesce(metin(geo) IS NOT NULL OR metin(place) IS NOT NULL, false) AS konumlu, grup,
        created_at AS _created_raw, retweeted_status_id AS _rt_raw
        FROM raw_tweets""")
    con.execute("""CREATE TEMP TABLE cf AS SELECT
        crowdflower_id, 'u' || twitter_user_id AS id, metin(class) AS class, TRY_CAST(class_confidence AS DOUBLE) AS class_confidence,
        metin(ground_truth_class) AS ground_truth_class, metin(account_type) AS account_type, metin(dataset) AS dataset,
        sayi(trusted_answers) AS trusted_answers
        FROM raw_crowdflower_results_aggregated""")
    con.execute("""CREATE TEMP TABLE cfc AS SELECT
        crowdflower_id, 'u' || twitter_user_id AS id, metin(class) AS class, TRY_CAST(trust AS DOUBLE) AS trust,
        metin(ground_truth_class) AS ground_truth_class, metin(account_type) AS account_type, metin(dataset) AS dataset
        FROM raw_crowdflower_results_detailed""")


def checks(con, files: dict, manifest: str) -> dict:
    out = {"zip_manifest": manifest, "dosya": files}
    out["kullanici"] = {
        "grup": dict(rows(con, "SELECT grup, count(*) FROM lbl GROUP BY 1 ORDER BY 1")),
        "label": dict(rows(con, "SELECT label, count(*) FROM lbl GROUP BY 1 ORDER BY 1")),
        "tekrar_id": one(con, "SELECT count(*) - count(DISTINCT id) FROM usr"),
        "created_at_okunamadi": one(con, "SELECT count(*) FROM usr WHERE created_at IS NULL AND metin(_created_raw) IS NOT NULL"),
        "created_at_aralik": rows(con, "SELECT CAST(min(created_at) AS VARCHAR), CAST(max(created_at) AS VARCHAR) FROM usr")[0],
        "crawled_at_aralik": rows(con, "SELECT CAST(min(crawled_at) AS VARCHAR), CAST(max(crawled_at) AS VARCHAR) FROM usr")[0],
        "test_set": rows(con, "SELECT grup, count(*) FILTER (test_set_1), count(*) FILTER (test_set_2) FROM lbl "
                              "WHERE test_set_1 OR test_set_2 GROUP BY 1 ORDER BY 1"),
    }
    out["tweet"] = {
        "grup": {"sutunlar": ["grup", "tweet", "yazar", "yazari_kullanici_tablosunda_yok", "retweet",
                              "retweet_id_bilinmiyor", "created_at_okunamadi", "ilk", "son"],
                 "satirlar": rows(con, """
            SELECT grup, count(*), count(DISTINCT author_id), count(*) FILTER (author_id NOT IN (SELECT id FROM usr)),
                   count(*) FILTER (retweet), count(*) FILTER (retweet AND retweeted_status_id IS NULL),
                   count(*) FILTER (created_at IS NULL AND metin(_created_raw) IS NOT NULL),
                   CAST(min(created_at) AS VARCHAR), CAST(max(created_at) AS VARCHAR)
            FROM tw GROUP BY 1 ORDER BY 1""")},
        "tekrar_id": one(con, "SELECT count(*) - count(DISTINCT id) FROM tw"),
        "tweeti_olan_hesap_orani": dict(rows(con, """SELECT l.grup, round(avg((l.id IN (SELECT author_id FROM tw))::INT), 4)
            FROM lbl l GROUP BY 1 ORDER BY 1""")),
    }
    out["crowdflower"] = {"hesap": one(con, "SELECT count(*) FROM cf"), "cevap": one(con, "SELECT count(*) FROM cfc"),
                          "kullanici_tablosunda_yok": one(con, "SELECT count(*) FROM cf WHERE id NOT IN (SELECT id FROM usr)")}
    # Python ile DuckDB satır sayıları eşit olmalı
    duck = {"users.csv": one(con, "SELECT count(*) FROM raw_users"), "tweets.csv": one(con, "SELECT count(*) FROM raw_tweets")}
    py = {k: sum(v["satir"] for f, v in files.items() if f.endswith("/" + k)) for k in duck}
    if duck != py:
        raise SystemExit(f"Python ve DuckDB satır sayıları farklı: {py} / {duck}")
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    zip_path, processed, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    t0 = time.time()
    manifest = check_manifest(zip_path)
    csv_dir = work / "csv"
    shutil.rmtree(csv_dir, ignore_errors=True)
    files = extract(zip_path, csv_dir)
    con = connect(work)
    macros(con)
    for name, table in (("users.csv", "raw_users"), ("tweets.csv", "raw_tweets"),
                        ("crowdflower_results_aggregated.csv", "raw_crowdflower_results_aggregated"),
                        ("crowdflower_results_detailed.csv", "raw_crowdflower_results_detailed")):
        read_all(con, csv_dir, name, table)
    build(con)
    out = work / "cresci17"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for table, file, drop in (("usr", "user", "_created_raw"), ("lbl", "label", None),
                              ("tw", "tweet", "_created_raw, _rt_raw"), ("cf", "crowdflower", None),
                              ("cfc", "crowdflower_cevap", None)):
        cols = f"* EXCLUDE ({drop})" if drop else "*"
        con.execute(f"COPY (SELECT {cols} FROM {table}) TO {q(out / f'{file}.parquet')} (FORMAT parquet)")
    stats = checks(con, files, manifest)
    con.close()
    stats["sure_dk"] = round((time.time() - t0) / 60, 1)
    (out / "kontrol.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    dst = processed / "cresci17"
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(out, tmp)
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    shutil.rmtree(out)
    shutil.rmtree(csv_dir)
    print(json.dumps(stats, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
