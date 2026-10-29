"""Bluesky pilotu (plan: docs/plans/2026-10-29-bluesky-pilot.md).

Jetstream v2'yi dinler; yalnız linkli gönderilerin linklerini data/interim/bluesky.sqlite'a yazar.
Metin saklanmaz (kripto bayrağı hesaplanıp atılır); yazar tuzlu hash'le takma kimlik (b_…).
Gerçek DID yalnız kripto bayraklı yazarlar için ayrı tabloda (sonda profil çekmek için); bilgisayardan çıkmaz.

Silme ve hesap olayları (docs/kararlar.md, karar 8):
    gönderi silindi                  → satırları silinir
    deleted / deactivated            → hesabın tüm satırları silinir
    takendown, throttled vb.         → satırlar kalır, hesap moderation tablosunda işaretlenir
    hesap yeniden aktif              → işaret kalkar

Son işlenen seq veriyle aynı işlemde kaydedilir; kopma ya da yeniden başlatmada oradan devam edilir
(Jetstream ≥24 saat geri sarıyor). Kapsama, dakika başına olay sayısından ölçülür.

Kullanım:
    python src/bluesky_pilot.py run [bitiş UTC, ör. 2026-11-06T00:00]   # bitiş zamanına gelince çıkar
    python src/bluesky_pilot.py status                                  # günlük kontrol (yalnız sayılar)
"""
import asyncio
import hashlib
import json
import re
import sqlite3
import sys
import time
import traceback
import urllib.parse
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "interim" / "bluesky.sqlite"
LOG = ROOT / "data" / "interim" / "bluesky_pilot.log"
SALT_FILE = ROOT / "data" / "interim" / ".pseudonym_salt"  # Reddit takma kimlikleriyle aynı tuz
JETSTREAM = ("wss://jetstream.us-east.bsky.network/xrpc/network.bsky.jetstream.subscribeEvents"
             "?collections=app.bsky.feed.post&kinds=commit&kinds=account")
UA = "veri-madenciligi-research/0.1 (academic; Afyon Kocatepe University)"
COMMIT_EVERY = 5.0  # sn
# Geri sararken (geride kalınca) en çok gerçek zamanın 3 katı hızla oku: sınırsız okuma ev hattını dolduruyor
# (2026-10-29: 4,8 Mbit/s, oyunda ping 140). 3 kat: 24 saatlik açık 12 saatte kapanır, geri sarma penceresinden düşmez.
REPLAY_SPEED = 3.0
LIVE_LAG = timedelta(minutes=1)  # bundan az geride = canlı akış, sınır yok
SELF_DELETED = {"deleted", "deactivated"}
SKIP_HOSTS = ("bsky.app", "bsky.social", "go.bsky.app")
CRYPTO_RE = re.compile(
    r"\b(crypto|cryptocurrency|bitcoin|btc|ethereum|solana|memecoin|meme coin|airdrop|altcoin|defi|nft|"
    r"presale|binance|coinbase|usdt|xrp|dogecoin|web3|blockchain|pump\.fun)\b|\$[A-Za-z]{2,6}\b", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    post_key TEXT NOT NULL,   -- hash(did/rkey): silme olayını eşlemek için
    url      TEXT NOT NULL,
    author   TEXT NOT NULL,   -- b_… takma kimlik
    posted   TEXT,            -- kaydın createdAt'i (istemci saati)
    seen     TEXT NOT NULL,   -- Jetstream zamanı (UTC)
    lang     TEXT,
    crypto   INTEGER NOT NULL,
    PRIMARY KEY (post_key, url)
);
CREATE INDEX IF NOT EXISTS links_author ON links(author);
CREATE TABLE IF NOT EXISTS dids (author TEXT PRIMARY KEY, did TEXT NOT NULL);   -- yalnız kripto yazarlar
CREATE TABLE IF NOT EXISTS moderation (author TEXT PRIMARY KEY, status TEXT NOT NULL, since TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS minutes (minute TEXT PRIMARY KEY, events INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
"""


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}"
    if sys.stdout:  # pythonw (Görev Zamanlayıcı, pencere yok) altında stdout yok
        print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def hasher():
    salt = SALT_FILE.read_text(encoding="utf-8").strip()
    return lambda s: hashlib.sha256((salt + s).encode()).hexdigest()


def host(url: str) -> str:
    try:
        h = (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def links(rec: dict) -> set:
    """Gönderideki linkler: metin içi bağlantılar (facet) + dış bağlantı önizlemesi (embed)."""
    out = set()
    for fac in rec.get("facets") or []:
        for feat in fac.get("features") or []:
            if feat.get("$type") == "app.bsky.richtext.facet#link" and feat.get("uri"):
                out.add(feat["uri"])
    emb = rec.get("embed") or {}
    for e in (emb, emb.get("media") or {}):
        if e.get("$type") == "app.bsky.embed.external" and (e.get("external") or {}).get("uri"):
            out.add(e["external"]["uri"])
    return {u for u in out if u.startswith("http") and not host(u).endswith(SKIP_HOSTS)}


class Store:
    def __init__(self):
        DB.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(DB)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(SCHEMA)
        self.h = hasher()
        self.minutes = Counter()

    def author(self, did: str) -> str:
        return "b_" + self.h(did)[:12]

    def cursor(self):
        row = self.con.execute("SELECT value FROM state WHERE key = 'seq'").fetchone()
        return int(row[0]) if row else None

    def handle(self, p: dict) -> None:
        self.minutes[p["time"][:16]] += 1
        did = p["did"]
        if "account" in p:
            self.account(did, p["account"], p["time"])
            return
        if p.get("collection") != "app.bsky.feed.post":
            return
        key = self.h(f"{did}/{p['rkey']}")[:16]
        if p["operation"] in ("delete", "update"):
            self.con.execute("DELETE FROM links WHERE post_key = ?", (key,))
        if p["operation"] in ("create", "update"):
            rec = p.get("record") or {}
            urls = links(rec)
            if not urls:
                return
            crypto = bool(CRYPTO_RE.search(rec.get("text") or "")) or any(CRYPTO_RE.search(u) for u in urls)
            author = self.author(did)
            lang = ",".join(map(str, rec.get("langs") or [])) or None  # nadiren listede sayı geliyor
            self.con.executemany("INSERT OR REPLACE INTO links VALUES (?,?,?,?,?,?,?)",
                                 [(key, u, author, rec.get("createdAt"), p["time"], lang, int(crypto)) for u in urls])
            if crypto:
                self.con.execute("INSERT OR IGNORE INTO dids VALUES (?,?)", (author, did))

    def account(self, did: str, acc: dict, when: str) -> None:
        author = self.author(did)
        status = acc.get("status")
        if acc.get("active"):
            self.con.execute("DELETE FROM moderation WHERE author = ?", (author,))
        elif status in SELF_DELETED:
            for table in ("links", "dids", "moderation"):
                self.con.execute(f"DELETE FROM {table} WHERE author = ?", (author,))
        else:  # moderasyon kararı (takendown, throttled, suspended …) — durum bilinmiyorsa da işaretlenir
            self.con.execute("INSERT INTO moderation VALUES (?,?,?) ON CONFLICT(author) DO UPDATE SET status = excluded.status",
                             (author, status or "unknown", when))

    def commit(self, seq: int) -> None:
        self.con.executemany("INSERT INTO minutes VALUES (?,?) ON CONFLICT(minute) DO UPDATE SET events = events + excluded.events",
                             self.minutes.items())
        self.minutes.clear()
        self.con.execute("INSERT OR REPLACE INTO state VALUES ('seq', ?)", (str(seq),))
        self.con.commit()


async def run(until) -> int:
    import websockets

    store = Store()
    backoff = 2
    while True:
        seq = store.cursor()
        url = JETSTREAM + (f"&cursor={seq}" if seq else "")
        last = None
        try:
            async with websockets.connect(url, max_size=2**22, user_agent_header=UA, ping_timeout=60) as ws:
                log(f"bağlandı (cursor {seq or 'canlı'})")
                backoff, last_commit, last = 2, time.time(), None
                pace = None  # geri sarma başlangıcı: (monotonic saat, olay zamanı)
                async for raw in ws:
                    p = json.loads(raw).get("payload") or {}
                    if "seq" not in p:
                        continue
                    t = datetime.fromisoformat(p["time"][:19]).replace(tzinfo=timezone.utc)
                    if datetime.now(timezone.utc) - t > LIVE_LAG:
                        pace = pace or (time.monotonic(), t)
                        ahead = (t - pace[1]).total_seconds() / REPLAY_SPEED - (time.monotonic() - pace[0])
                        if ahead > 0:  # okumayı yavaşlatmak TCP üzerinden sunucuyu da yavaşlatır
                            await asyncio.sleep(ahead)
                    else:
                        pace = None
                    try:
                        store.handle(p)
                    except Exception:  # biçimi beklenmedik tek olay toplamayı durdurmasın
                        log(f"olay atlandı (seq {p['seq']}):\n" + traceback.format_exc(limit=2))
                    last = p
                    if time.time() - last_commit > COMMIT_EVERY:
                        store.commit(p["seq"])
                        last_commit = time.time()
                        if until and p["time"] >= until:
                            log(f"bitiş zamanına gelindi ({until}), çıkılıyor")
                            return 0
        except (OSError, asyncio.TimeoutError, websockets.exceptions.WebSocketException) as e:
            log(f"bağlantı koptu: {type(e).__name__}: {str(e)[:150]} → {backoff} sn sonra yeniden")
        except Exception:  # beklenmeyen hata: süreç ölmesin, log'a yaz, son kaydedilen seq'ten devam
            log("HATA:\n" + traceback.format_exc())
            store.con.rollback()
            store.minutes.clear()  # geri alınan olaylar yeniden sayılacak
            last = None
        if last:
            store.commit(last["seq"])  # yarım kalan toplu işi kaydet; aynı seq'ten devam (tekrarlar zararsız)
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 120)


def status() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    one = lambda q: con.execute(q).fetchone()[0]
    now = datetime.now(timezone.utc)
    day_ago = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    first, last = con.execute("SELECT min(minute), max(minute) FROM minutes").fetchone()
    start = max(first, day_ago)  # pilot 24 saatten kısaysa pencere başlangıçtan itibaren
    covered = one(f"SELECT count(*) FROM minutes WHERE minute >= '{start}'")
    window = (now - datetime.fromisoformat(start).replace(tzinfo=timezone.utc)) // timedelta(minutes=1) + 1  # içinde bulunulan dakika dahil
    print(f"Satır {one('SELECT count(*) FROM links'):,} · gönderi {one('SELECT count(DISTINCT post_key) FROM links'):,} · "
          f"yazar {one('SELECT count(DISTINCT author) FROM links'):,}")
    print(f"Kripto satır {one('SELECT count(*) FROM links WHERE crypto = 1'):,} · kripto yazar (DID'li) {one('SELECT count(*) FROM dids'):,}")
    print("Moderasyon işaretli hesap:", dict(con.execute("SELECT status, count(*) FROM moderation GROUP BY 1").fetchall()))
    print(f"İlk/son olay dakikası: {first} / {last} (UTC) · son {window / 60:.1f} saat kapsama %{100 * covered / max(window, 1):.1f}")
    print(f"Veritabanı {DB.stat().st_size / 1e6:.0f} MB")
    return 0


def main() -> int:
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "run":
        until = sys.argv[2] if len(sys.argv) > 2 else None
        return asyncio.run(run(until))
    if cmd == "status":
        return status()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
