"""Reddit yazarları için hesap yaşı vekili: Arctic Shift'teki ilk yorum ve ilk gönderi tarihleri.

Arctic Shift /api/users/search hesap açılış tarihi vermiyor ve istatistikleri bayat (2025);
bu yüzden yazarın Reddit genelindeki en eski yorum/gönderisi ayrı ayrı sorgulanır (yazar başına 2 istek).

Sonuçlar data/interim/reddit_authors.sqlite'ta önbelleklenir; sorgulanmış yazar tekrar sorgulanmaz,
yarıda kesilirse kaldığı yerden devam eder. Önbellekte gerçek kullanıcı adları var (git'e girmez).

Kullanım:
    python src/reddit_author_age.py [adet] [yazarlar.csv]
        yazarlar.csv verilirse 'author' sütunu, verilmezse ham veriden en aktif yazarlar; varsayılan adet 1000
"""
import csv
import gzip
import json
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from reddit_pilot import MIN_INTERVAL, OUT as RAW, ROOT, get

CACHE = ROOT / "data" / "interim" / "reddit_authors.sqlite"
SKIP = {"[deleted]", "AutoModerator"}


def active_authors() -> list:
    """Ham gönderi + yorumlarda en çok içerik üreten yazarlar (çoktan aza)."""
    count = Counter()
    for path in RAW.glob("*.jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            count.update(json.loads(line)["author"] for line in f)
    return [a for a, _ in count.most_common()]


def first_seen(kind: str, author: str):
    page = get(kind, {"author": author, "sort": "asc", "limit": 1, "fields": "created_utc"})
    time.sleep(MIN_INTERVAL)
    return int(page[0]["created_utc"]) if page else None


def main() -> int:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    if len(sys.argv) > 2:
        with open(sys.argv[2], encoding="utf-8") as f:
            authors = [r["author"] for r in csv.DictReader(f)]
    else:
        authors = active_authors()
    con = sqlite3.connect(CACHE)
    con.execute("""CREATE TABLE IF NOT EXISTS authors (
        author TEXT PRIMARY KEY, checked_at TEXT,
        first_comment_utc INTEGER, first_post_utc INTEGER, error TEXT)""")
    done = {a for (a,) in con.execute("SELECT author FROM authors WHERE error IS NULL")}
    todo = list(dict.fromkeys(a for a in authors if a not in SKIP and a not in done))[:limit]
    print(f"{len(todo)} yazar sorgulanacak (~{len(todo) * 2 * (MIN_INTERVAL + 1.5) / 60:.0f} dk)", flush=True)
    for i, author in enumerate(todo, 1):
        row = [author, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")]
        try:
            row += [first_seen("comments", author), first_seen("posts", author), None]
        except RuntimeError as e:  # bekle-tekrar dene tükendi veya geçersiz istek: kaydet, sonraki çalıştırmada yeniden dene
            row += [None, None, str(e)[:200]]
        con.execute("INSERT OR REPLACE INTO authors VALUES (?,?,?,?,?)", row)
        con.commit()
        if i % 50 == 0 or i == len(todo):
            print(f"{i}/{len(todo)}", flush=True)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
