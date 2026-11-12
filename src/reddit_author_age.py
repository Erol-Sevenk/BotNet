"""Reddit yazarları için hesap yaşı vekili: Arctic Shift'teki ilk yorum ve ilk gönderi tarihleri.
Planlar: docs/plans/2026-10-23-reddit-hesap-yasi.md, docs/plans/2026-11-06-reddit-hesap-yasi-tum.md (tüm yazarlar).

Arctic Shift /api/users/search hesap açılış tarihi vermiyor ve istatistikleri bayat (2025);
bu yüzden yazarın Reddit genelindeki en eski yorum/gönderisi ayrı ayrı sorgulanır (yazar başına 2 istek,
iki isteğin başlangıcı arası en az MIN_INTERVAL).

Sıra: ≥2 içerikli yazarlar (çoktan aza) → tek içerikli ve dış link paylaşmış ya da içeriği kaldırılmış → kalanlar.
Sonuçlar data/interim/reddit_authors.sqlite'ta önbelleklenir (gerçek kullanıcı adları; git'e ve Drive'a girmez);
sorgulanmış yazar tekrar sorgulanmaz, hatalı yazar en çok MAX_TRIES kez denenir, yarıda kesilirse kaldığı yerden sürer.
Ham dosya listesi değişmediyse ve iş kalmadıysa hemen çıkar (saatlik tetikleyici için).

Çıktı (takma kimlikle, reddit_parquet.py ile aynı tuz ve formül): data/processed/reddit_hesap_yasi.parquet;
.env DRIVE_EXPORT_DIR varsa Drive İŞLENMİŞ/reddit_hesap_yasi.parquet. EXPORT_EVERY'de bir ve sonda yazılır.

Kullanım:
    python src/reddit_author_age.py run      # sıradaki yazarları sorgula (Görev Zamanlayıcı)
    python src/reddit_author_age.py export   # yalnız Parquet + Drive
    python src/reddit_author_age.py status
"""
import gzip
import hashlib
import json
import shutil
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I ile çalışınca da kardeş modüller bulunsun
from reddit_pilot import MIN_INTERVAL, OUT as RAW, ROOT, get  # noqa: E402

CACHE = ROOT / "data" / "interim" / "reddit_authors.sqlite"
LOG = ROOT / "data" / "interim" / "reddit_author_age.log"
SALT_FILE = ROOT / "data" / "interim" / ".pseudonym_salt"
OUT = ROOT / "data" / "processed" / "reddit_hesap_yasi.parquet"
SKIP = {"", "[deleted]", "[removed]", "AutoModerator"}
REDDIT_HOSTS = ("reddit.com", "redd.it", "redditmedia.com")
MAX_TRIES = 3
EXPORT_EVERY = 2 * 3600  # sn
# sunucunun "Timeout" retleri ~0,5 sn'de dönüyor ve rastgele; 15/30/45 sn yerine 3/6/12/24 … sn
# (docs/plans/2026-11-12-hesap-yasi-hiz.md). Saniyede en çok 1 istek kuralı (Pacer) değişmez.
BACKOFF = lambda attempt: 3 * 2 ** attempt  # noqa: E731
retries = Counter()


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}"
    if sys.stdout:  # pythonw altında stdout yok
        print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(CACHE)
    con.execute("""CREATE TABLE IF NOT EXISTS authors (
        author TEXT PRIMARY KEY, checked_at TEXT,
        first_comment_utc INTEGER, first_post_utc INTEGER, error TEXT)""")
    if "tries" not in {r[1] for r in con.execute("PRAGMA table_info(authors)")}:
        con.execute("ALTER TABLE authors ADD COLUMN tries INTEGER NOT NULL DEFAULT 1")
    con.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)")
    return con


def fingerprint() -> str:
    files = sorted((p.name, p.stat().st_size) for p in RAW.glob("*.jsonl.gz"))
    return hashlib.sha256(json.dumps(files).encode()).hexdigest()


def external_link(x: dict) -> bool:
    """Gönderi linki Reddit dışı ya da metinde link var (kaba ölçü; yalnız sıralama için)."""
    parts = (x.get("url") or "").lower().split("/")
    if parts[0].startswith("http") and len(parts) > 2 and not any(h in parts[2] for h in REDDIT_HOSTS):
        return True
    text = x.get("selftext") or x.get("body") or ""
    return "http://" in text or "https://" in text


def queue_order() -> list:
    """Ham veriden yazarlar, öncelik sırasıyla (plan: Sıra)."""
    count, flagged = Counter(), set()
    for path in RAW.glob("*.jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                x = json.loads(line)
                a = x.get("author") or ""
                if a in SKIP:
                    continue
                count[a] += 1
                if a not in flagged and ((x.get("selftext") or x.get("body")) == "[removed]" or external_link(x)):
                    flagged.add(a)
    rank = lambda a: (0 if count[a] >= 2 else 1 if a in flagged else 2, -count[a], a)
    return sorted(count, key=rank)


class Pacer:
    def __init__(self):
        self.last = 0.0

    def __call__(self) -> None:
        wait = MIN_INTERVAL - (time.monotonic() - self.last)
        if wait > 0:
            time.sleep(wait)
        self.last = time.monotonic()


def first_seen(kind: str, author: str, pace: Pacer):
    pace()
    page = get(kind, {"author": author, "sort": "asc", "limit": 1, "fields": "created_utc"},
               backoff=BACKOFF, on_retry=lambda msg: retries.update(["tekrar"]))
    return int(page[0]["created_utc"]) if page else None


def run() -> int:
    con = connect()
    fp = fingerprint()
    row = con.execute("SELECT value FROM state WHERE key = 'raw_fingerprint'").fetchone()
    pending = con.execute("SELECT count(*) FROM authors WHERE error IS NOT NULL AND tries < ?", (MAX_TRIES,)).fetchone()[0]
    if row and row[0] == fp and con.execute("SELECT value FROM state WHERE key = 'complete'").fetchone() and not pending:
        return 0  # yapacak iş yok (saatlik tetikleyici)
    order = queue_order()
    done = {a for (a,) in con.execute("SELECT author FROM authors WHERE error IS NULL OR tries >= ?", (MAX_TRIES,))}
    todo = [a for a in order if a not in done]
    con.execute("INSERT OR REPLACE INTO state VALUES ('raw_fingerprint', ?)", (fp,))
    con.execute("DELETE FROM state WHERE key = 'complete'")
    con.commit()
    log(f"{len(order):,} yazar, {len(todo):,} sırada")
    pace, last_export, t0 = Pacer(), time.time(), time.time()
    for i, author in enumerate(todo, 1):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        try:
            vals = (first_seen("comments", author, pace), first_seen("posts", author, pace), None)
        except RuntimeError as e:  # bekle-tekrar dene tükendi veya geçersiz istek: kaydet, sonra yeniden dene
            vals = (None, None, str(e)[:200])
        con.execute("""INSERT INTO authors (author, checked_at, first_comment_utc, first_post_utc, error, tries)
                       VALUES (?, ?, ?, ?, ?, 1)
                       ON CONFLICT(author) DO UPDATE SET checked_at = excluded.checked_at,
                           first_comment_utc = excluded.first_comment_utc, first_post_utc = excluded.first_post_utc,
                           error = excluded.error, tries = authors.tries + 1""", (author, now, *vals))
        con.commit()
        if i % 1000 == 0:
            log(f"  {i:,}/{len(todo):,} ({(time.time() - t0) / i:.2f} sn/yazar, tekrar: {retries['tekrar']:,})")
        if time.time() - last_export > EXPORT_EVERY:
            export()
            last_export = time.time()
    con.execute("INSERT OR REPLACE INTO state VALUES ('complete', ?)", (datetime.now(timezone.utc).isoformat()[:19],))
    con.commit()
    log(f"bitti: {len(todo):,} yazar")
    return export()


def export() -> int:
    import duckdb
    import pandas as pd

    salt = SALT_FILE.read_text(encoding="utf-8").strip()  # reddit_parquet.salt() ile aynı
    con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
    df = pd.read_sql("SELECT author, first_comment_utc, first_post_utc, error, checked_at FROM authors", con)
    df["author_id"] = ["r_" + hashlib.sha256((salt + a.lower()).encode()).hexdigest()[:12] for a in df["author"]]
    df = df.drop(columns="author")
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    db.register("df", df)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    db.execute(f"""COPY (
        SELECT author_id, to_timestamp(first_comment_utc) AS ilk_yorum, to_timestamp(first_post_utc) AS ilk_gonderi,
               to_timestamp(least(first_comment_utc, first_post_utc)) AS ilk_etkinlik,
               CASE WHEN error IS NOT NULL THEN 'hata'
                    WHEN first_comment_utc IS NULL AND first_post_utc IS NULL THEN 'bulunamadi' ELSE 'tamam' END AS durum,
               (checked_at || '+00')::TIMESTAMPTZ AS sorgu_zamani
        FROM df ORDER BY author_id
    ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    tmp.replace(OUT)
    counts = dict(db.execute(f"SELECT durum, count(*) FROM '{OUT.as_posix()}' GROUP BY 1").fetchall())
    log(f"export: {counts} → {OUT.relative_to(ROOT)}")
    from resolve_shorteners import drive_processed

    dest = drive_processed()
    if dest:
        part = dest / (OUT.name + ".tmp")
        shutil.copyfile(OUT, part)
        part.replace(dest / OUT.name)
        log(f"Drive'a kopyalandı: {dest.name}/{OUT.name}")
    return 0


def status() -> int:
    con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
    n, ok, err, last = con.execute("SELECT count(*), count(*) FILTER (WHERE error IS NULL), "
                                   "count(*) FILTER (WHERE error IS NOT NULL), max(checked_at) FROM authors").fetchone()
    print(f"sorgulanan {n:,} · tamam {ok:,} · hata {err:,} · son {last} UTC")
    return 0


def main() -> int:
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    commands = {"run": run, "export": export, "status": status}
    if cmd not in commands:
        print(__doc__)
        return 2
    try:
        return commands[cmd]()
    except Exception as e:  # pythonw altında hata yalnız log'da görünür
        log(f"HATA {type(e).__name__}: {e}")
        raise


if __name__ == "__main__":
    sys.exit(main())
