"""Kısaltılmış linkleri açar (plan: docs/plans/2026-11-06-kisaltici-acma.md).

Bluesky toplayıcısının veritabanından kısaltıcı linklerini alır; her biri için yalnız kısaltıcı sunucusuna istek atar
ve yanıttaki Location başlığını kaydeder. Yönlendirme izlenmez: hedef site hiç ziyaret edilmez. Location yine bir
kısaltıcıysa en çok MAX_HOPS adım devam edilir. Kısaltıcı başına saniyede en çok 2 istek, kısaltıcılar paralel.

Durum: acildi (3xx + Location) · olu (404/410) · yonlendirme_yok (2xx) · hata (sonraki çalıştırmalarda yeniden,
en çok MAX_TRIES kez). Sonuçlar data/interim/short_urls.sqlite'ta (kişisel veri yok).

Kullanım:
    python src/resolve_shorteners.py run [saat]   # yeni linkleri tara ve aç; saat verilirse o kadar sürede durur
    python src/resolve_shorteners.py export       # → data/processed/kisaltici.parquet (+ .env DRIVE_EXPORT_DIR varsa
                                                  #   Drive İŞLENMİŞ/kisaltici.parquet)
    python src/resolve_shorteners.py daily        # run 20 + export (Görev Zamanlayıcı)
    python src/resolve_shorteners.py status
"""
import http.client
import queue
import shutil
import socket
import sqlite3
import ssl
import sys
import threading
import time
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I ile çalışınca da kardeş modüller bulunsun
from bluesky_pilot import DB as BLUESKY_DB, ROOT, SHORTENERS, UA, host, norm, under  # noqa: E402

DB = ROOT / "data" / "interim" / "short_urls.sqlite"
LOG = ROOT / "data" / "interim" / "resolve_shorteners.log"
OUT = ROOT / "data" / "processed" / "kisaltici.parquet"
PER_HOST_INTERVAL = 0.5  # sn: kısaltıcı başına saniyede en çok 2 istek
MAX_HOPS = 5
MAX_TRIES = 3
TIMEOUT = 15
SCHEMA = """
CREATE TABLE IF NOT EXISTS short (
    key        TEXT PRIMARY KEY,   -- normalize kısa link (tekrarları elemek için)
    url        TEXT NOT NULL,      -- ilk görülen hâli (istek buna atılır)
    domain     TEXT NOT NULL,      -- kısaltıcı
    first_seen TEXT,               -- Bluesky'da ilk görülme (Jetstream zamanı)
    status     TEXT,               -- NULL = sırada
    target     TEXT,               -- son Location (kısaltıcı dışı ilk adres)
    hops       INTEGER,
    http       INTEGER,            -- son yanıtın kodu
    resolved   TEXT,
    tries      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS short_pending ON short(status, tries);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
"""


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}"
    if sys.stdout:
        print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def scan(con) -> int:
    """Bluesky veritabanındaki yeni satırlardan kısaltıcı linklerini sıraya ekler."""
    row = con.execute("SELECT value FROM state WHERE key = 'bluesky_rowid'").fetchone()
    last = int(row[0]) if row else 0
    src = sqlite3.connect(f"file:{BLUESKY_DB}?mode=ro", uri=True)
    added, top = 0, last
    for rowid, url, seen in src.execute("SELECT rowid, url, seen FROM links WHERE rowid > ?", (last,)):
        top = max(top, rowid)
        h = host(url)
        if not under(h, SHORTENERS):
            continue
        key = norm(url)
        if key:
            added += con.execute("INSERT OR IGNORE INTO short (key, url, domain, first_seen) VALUES (?,?,?,?)",
                                 (key, url, h, seen)).rowcount
    con.execute("INSERT OR REPLACE INTO state VALUES ('bluesky_rowid', ?)", (str(top),))
    con.commit()
    return added


def request(url: str):
    """Tek istek, yönlendirme izlenmez, gövde okunmaz. → (HTTP kodu, Location ya da None)."""
    p = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(p.path or "/", safe="/%:@!$&'()*+,;=-._~") + (f"?{p.query}" if p.query else "")
    cls = http.client.HTTPSConnection if p.scheme == "https" else http.client.HTTPConnection
    conn = cls(p.hostname, p.port, timeout=TIMEOUT)
    try:
        conn.request("GET", path, headers={"User-Agent": UA, "Accept": "*/*"})
        r = conn.getresponse()
        return r.status, r.getheader("Location")
    finally:
        conn.close()


def resolve(url: str, pace) -> tuple:
    """→ (durum, hedef, adım, HTTP kodu). pace(host): o kısaltıcı için hız sınırı beklemesi."""
    current, hops = url, 0
    while True:
        pace(base(host(current)))
        code, loc = request(current)
        if code == 429:
            raise RateLimited
        if 300 <= code < 400 and loc:
            nxt, hops = urllib.parse.urljoin(current, loc), hops + 1
            if under(host(nxt), SHORTENERS) and hops < MAX_HOPS and nxt != current:
                current = nxt
                continue
            return "acildi", nxt, hops, code
        if code in (404, 410):
            return "olu", None, hops, code
        if 200 <= code < 300:
            return "yonlendirme_yok", None, hops, code
        return "hata", None, hops, code


class RateLimited(Exception):
    pass


def base(h: str) -> str:
    """Alt alan adı → ana kısaltıcı (ft.trib.al → trib.al): hız sınırı servis başına."""
    return next((d for d in SHORTENERS if h == d or h.endswith("." + d)), h)


def run(hours=None) -> int:
    con = connect()
    log(f"tarama: {scan(con):,} yeni kısa link")
    todo = defaultdict(list)
    for key, url, domain in con.execute("SELECT key, url, domain FROM short WHERE status IS NULL OR "
                                        "(status = 'hata' AND tries < ?) ORDER BY first_seen", (MAX_TRIES,)):
        todo[base(domain)].append((key, url))
    log(f"sırada {sum(map(len, todo.values())):,} link, {len(todo)} kısaltıcı")
    if not todo:
        return 0
    deadline = time.time() + hours * 3600 if hours else None
    stop = threading.Event()
    results = queue.Queue()
    last_call = defaultdict(float)
    locks = defaultdict(threading.Lock)

    def pace(h: str) -> None:
        with locks[h]:  # aynı kısaltıcıya iki iş parçacığı aynı anda gitmesin
            wait = PER_HOST_INTERVAL - (time.monotonic() - last_call[h])
            if wait > 0:
                time.sleep(wait)
            last_call[h] = time.monotonic()

    def worker(domain: str, items: list) -> None:
        backoff = 60
        for key, url in items:
            if stop.is_set() or (deadline and time.time() > deadline):
                return
            for _ in range(3):
                try:
                    results.put((key, *resolve(url, pace)))
                    backoff = 60
                    break
                except RateLimited:
                    log(f"{domain}: 429, {backoff} sn bekleniyor")
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 900)
                except (OSError, ssl.SSLError, socket.timeout, http.client.HTTPException, ValueError, UnicodeError) as e:
                    results.put((key, "hata", type(e).__name__, 0, None))
                    break
            else:
                log(f"{domain}: hız sınırı sürüyor, bu çalıştırmada bırakıldı")
                return

    threads = [threading.Thread(target=worker, args=(d, items), daemon=True) for d, items in todo.items()]
    for t in threads:
        t.start()
    done, counts, last_log = 0, Counter(), time.time()
    try:
        while any(t.is_alive() for t in threads) or not results.empty():
            try:
                key, status, target, hops, code = results.get(timeout=1)
            except queue.Empty:
                continue
            if status == "hata":  # hedef sütununa hata türü yazılmaz
                target = None
            con.execute("UPDATE short SET status = ?, target = ?, hops = ?, http = ?, resolved = ?, tries = tries + 1 "
                        "WHERE key = ?", (status, target, hops, code,
                                          datetime.now(timezone.utc).isoformat()[:19], key))
            done += 1
            counts[status] += 1
            if done % 500 == 0:
                con.commit()
            if time.time() - last_log > 600:
                log(f"  {done:,} işlendi {dict(counts)}")
                last_log = time.time()
    except KeyboardInterrupt:
        stop.set()
    con.commit()
    log(f"bitti: {done:,} işlendi {dict(counts)}")
    return 0


def drive_processed():
    """Drive for Desktop'taki İŞLENMİŞ klasörü (.env DRIVE_EXPORT_DIR = …/02_Veri/HAM/osint-feeds)."""
    from collect_feeds import env

    dest = env("DRIVE_EXPORT_DIR").strip('"')
    if not dest or not Path(dest).exists():
        return None
    data = Path(dest).parents[1]
    nfc = lambda s: unicodedata.normalize("NFC", s)
    return next((p for p in data.iterdir() if nfc(p.name) == nfc("İŞLENMİŞ")), None)


def export() -> int:
    import duckdb
    import pandas as pd
    from twibot_tweets import url_sql

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    s = pd.read_sql("SELECT url, domain AS kisaltici, target, hops, status, http, resolved FROM short "
                    "WHERE status IS NOT NULL", con)
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    db.register("s", s)
    a = url_sql("SELECT * FROM s", "target, hops, status, http, resolved")
    b = url_sql(f"SELECT url_norm AS kisa_norm, domain AS kisa_domain, target AS url, hops, status, http, resolved "
                f"FROM ({a})", "kisa_norm, kisa_domain, hops, status, http, resolved")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    db.execute(f"""COPY (
        SELECT kisa_norm AS url_norm, kisa_domain AS domain, url AS hedef_url, domain AS hedef_domain,
               url_norm AS hedef_url_norm, hops AS adim, status AS durum, http::INTEGER AS http_kodu,
               resolved::TIMESTAMPTZ AS acilma_zamani
        FROM ({b})
        QUALIFY row_number() OVER (PARTITION BY kisa_norm ORDER BY (status = 'acildi') DESC, resolved DESC) = 1
        ORDER BY url_norm
    ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    tmp.replace(OUT)
    n, ok = db.execute(f"SELECT count(*), count(*) FILTER (durum = 'acildi') FROM '{OUT.as_posix()}'").fetchone()
    log(f"export: {n:,} kısa link, {ok:,} açıldı → {OUT.relative_to(ROOT)}")
    dest = drive_processed()
    if dest:
        part = dest / (OUT.name + ".tmp")
        shutil.copyfile(OUT, part)
        part.replace(dest / OUT.name)
        log(f"Drive'a kopyalandı: {dest.name}/{OUT.name}")
    return 0


def status() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("durum:", dict(con.execute("SELECT coalesce(status, 'sırada'), count(*) FROM short GROUP BY 1").fetchall()))
    print("kısaltıcı (açılan / toplam):")
    for d, n, ok in con.execute("SELECT domain, count(*), count(*) FILTER (WHERE status = 'acildi') FROM short "
                                "GROUP BY 1 ORDER BY 2 DESC LIMIT 12"):
        print(f"  {d:15} {ok:>8,} / {n:,}")
    return 0


def main() -> int:
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "run":
        return run(float(sys.argv[2]) if len(sys.argv) > 2 else None)
    if cmd == "export":
        return export()
    if cmd == "daily":
        try:
            run(20)
            return export()
        except Exception as e:  # pythonw altında hata yalnız log'da görünür
            log(f"HATA {type(e).__name__}: {e}")
            raise
    if cmd == "status":
        return status()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
