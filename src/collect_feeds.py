"""Zararlı URL listelerini (URLhaus, OpenPhish, PhishTank) çekip arşive ekler.

Her çalıştırmada listeler indirilir; her URL için ilk/son görülme zamanı
data/interim/url_archive.sqlite dosyasında tutulur. Yalnız standart kütüphane.

Kullanım:
    python src/collect_feeds.py
"""
import bz2
import csv
import io
import re
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "interim" / "url_archive.sqlite"
LOG = ROOT / "data" / "interim" / "collect_feeds.log"
UA = "veri-madenciligi-research/0.1 (academic; Afyon Kocatepe University)"

SCHEMA = """
CREATE TABLE IF NOT EXISTS urls (
    url        TEXT NOT NULL,
    source     TEXT NOT NULL,
    listed_at  TEXT,          -- kaynağın kendi eklenme zamanı (varsa, UTC)
    first_seen TEXT NOT NULL, -- bizim ilk gördüğümüz zaman (UTC)
    last_seen  TEXT NOT NULL,
    threat     TEXT,          -- URLhaus: threat, PhishTank: target
    tags       TEXT,
    PRIMARY KEY (url, source)
);
CREATE TABLE IF NOT EXISTS runs (
    run_at  TEXT NOT NULL,
    source  TEXT NOT NULL,
    fetched INTEGER,
    new     INTEGER,
    error   TEXT
);
"""


def env(name: str) -> str:
    path = ROOT / ".env"
    if not path.exists():
        return ""
    found = re.search(rf"^{name}=(.*)$", path.read_text(encoding="utf-8"), re.M)
    return found.group(1).strip() if found else ""


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def urlhaus():
    key = env("URLHAUS_AUTH_KEY")
    if not key:
        raise RuntimeError("URLHAUS_AUTH_KEY .env'de yok")
    text = fetch(f"https://urlhaus-api.abuse.ch/v2/files/exports/{key}/recent.csv").decode("utf-8", "replace")
    rows = csv.reader(line for line in io.StringIO(text) if not line.startswith("#"))
    # id,dateadded,url,url_status,last_online,threat,tags,urlhaus_link,reporter
    for r in rows:
        if len(r) >= 7:
            yield r[2], r[1], r[5], r[6]


def openphish():
    text = fetch("https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt").decode("utf-8", "replace")
    for line in text.splitlines():
        if line.strip():
            yield line.strip(), None, None, None


def phishtank():
    data = bz2.decompress(fetch("https://data.phishtank.com/data/online-valid.csv.bz2")).decode("utf-8", "replace")
    # phish_id,url,phish_detail_url,submission_time,verified,verification_time,online,target
    for r in csv.DictReader(io.StringIO(data)):
        yield r["url"], r["submission_time"], r["target"], None


SOURCES = {"urlhaus": urlhaus, "openphish": openphish, "phishtank": phishtank}


def main() -> int:
    DB.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    failed = 0
    lines = []
    for name, func in SOURCES.items():
        fetched = new = 0
        error = None
        try:
            for url, listed_at, threat, tags in func():
                fetched += 1
                cur = con.execute(
                    "INSERT OR IGNORE INTO urls VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (url, name, listed_at, now, now, threat, tags),
                )
                if cur.rowcount:
                    new += 1
                else:
                    con.execute("UPDATE urls SET last_seen = ? WHERE url = ? AND source = ?", (now, url, name))
        except Exception as e:  # bir kaynağın hatası diğerlerini durdurmasın
            error = f"{type(e).__name__}: {e}"
            failed += 1
        con.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?)", (now, name, fetched, new, error))
        con.commit()
        lines.append(f"{now} {name}: {fetched} çekildi, {new} yeni" + (f", HATA {error}" if error else ""))
    con.close()
    with LOG.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
