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
    python src/bluesky_pilot.py profiles   # kripto yazarların profil sayıları (public AppView) → profiles tablosu
    python src/bluesky_pilot.py report     # pilot raporu sayıları (yalnız toplu) → data/interim/bluesky_pilot_report.json
    python src/bluesky_pilot.py export [başlangıç bitiş UTC]   # takma kimlikli tablo → data/processed/bluesky/
                                                               # (Drive İŞLENMİŞ/bluesky/'e; varsayılan pilot penceresi)
"""
import asyncio
import gzip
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
# Sunucu geri sarmada yavaş okuyanı kesebiliyor (2026-11-11: sınırla 10–25 sn'de kopma, sınırsız kopmuyor) →
# geri sararken kopunca canlıya yetişene kadar sınır kapanır (docs/plans/2026-11-11-bluesky-geri-sarma.md).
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
    last_minute = store.con.execute("SELECT max(minute) FROM minutes").fetchone()[0]
    if until and last_minute and last_minute >= until:  # saatlik tetikleyici bitişten sonra pencere dışı satır eklemesin
        log(f"bitiş zamanı ({until}) geçilmiş, bağlanmadan çıkılıyor")
        return 0
    backoff = 2
    throttle = True  # geri sarmada hız sınırı; sunucu kesince canlıya yetişene kadar kapalı
    while True:
        seq = store.cursor()
        url = JETSTREAM + (f"&cursor={seq}" if seq else "")
        last = None
        pace = None  # geri sarma başlangıcı: (monotonic saat, olay zamanı)
        try:
            async with websockets.connect(url, max_size=2**22, user_agent_header=UA, ping_timeout=60) as ws:
                log(f"bağlandı (cursor {seq or 'canlı'})")
                backoff, last_commit, last = 2, time.time(), None
                async for raw in ws:
                    p = json.loads(raw).get("payload") or {}
                    if "seq" not in p:
                        continue
                    t = datetime.fromisoformat(p["time"][:19]).replace(tzinfo=timezone.utc)
                    if datetime.now(timezone.utc) - t > LIVE_LAG:
                        if throttle:
                            pace = pace or (time.monotonic(), t)
                            ahead = (t - pace[1]).total_seconds() / REPLAY_SPEED - (time.monotonic() - pace[0])
                            if ahead > 0:  # okumayı yavaşlatmak TCP üzerinden sunucuyu da yavaşlatır
                                await asyncio.sleep(ahead)
                    else:
                        pace = None
                        if not throttle:
                            log("canlıya yetişildi, geri sarma sınırı yeniden açık")
                            throttle = True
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
            if pace:  # sınırlı geri sararken koptu: sunucu yavaş okuyanı kesiyor
                throttle = False
                log("geri sarma sınırı kapatıldı (canlıya yetişene kadar)")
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


# ---------------------------------------------------------------- pilot sonu (plan §3)
PILOT = ("2026-10-29T15:20", "2026-11-05T16:00")  # toplama penceresi (UTC); sonrası saatlik yeniden başlatma artığı
PAIR_WINDOW = 24 * 3600  # iki platformda "aynı dönemde" = 24 saat içinde
REDDIT_DIR = ROOT / "data" / "raw" / "reddit-arcticshift"
REDDIT_UNTIL = "2026-11-06T00:00"  # Reddit tarafı (plan §2); başı pencereden 24 sa önce
REPORT = ROOT / "data" / "interim" / "bluesky_pilot_report.json"
EXPORT_DIR = ROOT / "data" / "processed" / "bluesky"  # Drive İŞLENMİŞ/bluesky/ (Colab'da yeniden üretilemez: kaynak yerel)
APPVIEW = "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfiles"
# Başarı ölçütünde sayılmayan yaygın domain'ler (alt alan adları dahil)
COMMON = ("youtube.com", "youtu.be", "x.com", "twitter.com", "google.com", "wikipedia.org", "facebook.com",
          "instagram.com", "tiktok.com", "reddit.com", "github.com", "linkedin.com", "apple.com", "amazon.com",
          "t.me", "discord.gg", "discord.com", "imgur.com", "giphy.com", "tenor.com", "spotify.com", "twitch.tv")
# Kısaltıcılar ve Reddit link kalıbı ekipteki tablolarla aynı (twibot_tweets.SHORTENERS, reddit_parquet.URL_RE)
SHORTENERS = ("bit.ly", "t.co", "tinyurl.com", "ow.ly", "buff.ly", "is.gd", "goo.gl", "dlvr.it", "ift.tt", "trib.al",
              "lnkd.in", "fb.me", "j.mp", "bit.do", "shorturl.at", "rebrand.ly", "cutt.ly", "tiny.cc", "amzn.to",
              "wp.me", "su.pr", "tr.im", "v.gd", "soo.gd", "bl.ink", "t.ly",
              "hubs.ly", "zpr.io", "nyti.ms", "etsy.me", "instagr.am", "mailchi.mp")
REDDIT_HOSTS = ("reddit.com", "redd.it", "redditmedia.com")
URL_RE = re.compile(r"https?://[^\s<>\]\)\"'*|]+")


def under(h: str, domains) -> bool:
    return any(h == d or h.endswith("." + d) for d in domains)


def norm(url: str):
    """twibot_tweets.url_sql ile aynı kural: şema, port, #parça, www. ve utm_* atılır, host küçük harf, sondaki / atılır."""
    try:
        p = urllib.parse.urlsplit(url.strip())
        h = (p.hostname or "").lower()
    except ValueError:
        return None
    if not h or "." not in h:
        return None
    h = h[4:] if h.startswith("www.") else h
    q = "&".join(kv for kv in p.query.split("&") if kv and not kv.lower().startswith("utm_"))
    return h + p.path.rstrip("/") + (f"?{q}" if q else "")


def epoch(iso: str) -> int:
    return int(datetime.fromisoformat(iso[:19]).replace(tzinfo=timezone.utc).timestamp())


def reddit_shares(lo: int, hi: int) -> dict:
    """[lo, hi) aralığında Reddit gönderi/yorumlarındaki dış linkler: norm url → paylaşım zamanları."""
    out = {}
    for f in sorted(REDDIT_DIR.glob("*.jsonl.gz")):
        a, b = f.name[:-len(".jsonl.gz")].rsplit("_", 2)[1:]
        if epoch(b) <= lo or epoch(a) >= hi:
            continue
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                x = json.loads(line)
                t = int(x["created_utc"])
                if not lo <= t < hi:
                    continue
                # reddit_parquet.py ile aynı: gönderi linki + metindeki linkler; markdown \ ve &amp; temizlenir
                found = [x["url"]] if x.get("url") else []
                found += URL_RE.findall(str(x.get("selftext") or x.get("body") or ""))
                found = [u.replace("\\", "").replace("&amp;", "&").rstrip(".,;:!?") for u in found]
                for u in {norm(m) for m in found} - {None}:
                    if not under(u.split("/", 1)[0].split("?", 1)[0], REDDIT_HOSTS):
                        out.setdefault(u, []).append(t)
    return out


def coverage(con, lo: str, hi: str) -> dict:
    mins = [m for (m,) in con.execute("SELECT minute FROM minutes WHERE minute >= ? AND minute < ? ORDER BY 1", (lo, hi))]
    total = (epoch(hi) - epoch(lo)) // 60
    gaps, prev = [], epoch(lo) - 60
    for m in mins + [hi]:
        t = epoch(m)
        if t - prev > 60:
            gaps.append({"from": datetime.fromtimestamp(prev + 60, timezone.utc).isoformat()[:16],
                         "minutes": (t - prev) // 60 - 1})
        prev = t
    gaps.sort(key=lambda g: -g["minutes"])
    return {"window_minutes": total, "covered_minutes": len(mins), "coverage_pct": round(100 * len(mins) / total, 2),
            "gaps": len(gaps), "gap_minutes": sum(g["minutes"] for g in gaps), "longest_gaps": gaps[:5],
            "events": con.execute("SELECT sum(events) FROM minutes WHERE minute >= ? AND minute < ?", (lo, hi)).fetchone()[0]}


def quantiles(xs: list) -> dict:
    if not xs:
        return {}
    xs = sorted(xs)
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]
    return {"n": len(xs), "p10": q(.1), "p25": q(.25), "median": q(.5), "p75": q(.75), "p90": q(.9)}


def report() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    lo, hi = PILOT
    res = {"window_utc": PILOT, "coverage": coverage(con, lo, hi)}
    print("kapsama:", res["coverage"], flush=True)

    reddit = reddit_shares(epoch(lo) - PAIR_WINDOW, epoch(REDDIT_UNTIL))
    r_hosts = {u.split("/", 1)[0].split("?", 1)[0] for u in reddit}
    print(f"Reddit: {len(reddit):,} farklı dış link, {len(r_hosts):,} domain", flush=True)

    daily, url_author, b_times, b_hosts, matched_authors = {}, {}, {}, Counter(), set()
    short = 0
    rows = con.execute("SELECT url, author, seen, crypto, post_key FROM links WHERE seen >= ? AND seen < ?", (lo, hi))
    for url, author, seen, crypto, key in rows:
        d = daily.setdefault(seen[:10], {"rows": 0, "crypto_rows": 0, "posts": set()})
        d["rows"] += 1
        d["crypto_rows"] += crypto
        d["posts"].add(hash(key))
        u = norm(url)
        if not u:
            continue
        h = u.split("/", 1)[0].split("?", 1)[0]
        b_hosts[h] += 1
        short += under(h, SHORTENERS)
        k, a = hash(u), hash(author)
        prev = url_author.get(k)
        url_author[k] = a if prev in (None, a) else -1  # -1: ≥2 farklı hesap
        if u in reddit:
            b_times.setdefault(u, []).append(epoch(seen))
            matched_authors.add(author)
    res["daily"] = {day: {"rows": d["rows"], "posts": len(d["posts"]), "crypto_rows": d["crypto_rows"]}
                    for day, d in sorted(daily.items())}
    n_rows = sum(d["rows"] for d in res["daily"].values())
    n_posts = sum(d["posts"] for d in res["daily"].values())
    res["bluesky"] = {
        "rows": n_rows, "posts": n_posts, "linked_posts_per_event": round(n_posts / res["coverage"]["events"], 4),
        "crypto_rows": sum(d["crypto_rows"] for d in res["daily"].values()),
        "distinct_urls": len(url_author), "distinct_domains": len(b_hosts),
        "urls_shared_by_2plus_accounts": sum(v == -1 for v in url_author.values()),
        "shortener_rows": short, "top_shorteners": Counter({h: c for h, c in b_hosts.items() if under(h, SHORTENERS)}).most_common(10),
    }
    del url_author, daily

    pairs, first_diff = [], []
    for u, bt in b_times.items():
        rt = sorted(reddit[u])
        best = min(abs(b - r) for b in bt for r in rt) if len(bt) * len(rt) < 10**6 else min(abs(min(bt) - r) for r in rt)
        first_diff.append((min(bt) - rt[0]) / 3600)
        if best <= PAIR_WINDOW:
            pairs.append(u)
    uncommon = [u for u in pairs if not under(u.split("/", 1)[0].split("?", 1)[0], COMMON)]
    shared_hosts = r_hosts & set(b_hosts)
    res["cross"] = {
        "reddit_distinct_urls": len(reddit), "reddit_distinct_domains": len(r_hosts),
        "exact_url_overlap": len(b_times), "within_24h": len(pairs), "within_24h_uncommon": len(uncommon),
        "within_24h_uncommon_domains": Counter(u.split("/", 1)[0].split("?", 1)[0] for u in uncommon).most_common(25),
        "domain_overlap": len(shared_hosts),
        "domain_overlap_uncommon": len([h for h in shared_hosts if not under(h, COMMON)]),
        "first_share_diff_hours_bluesky_minus_reddit": quantiles(first_diff),
        "bluesky_authors_on_matched_urls": len(matched_authors),
    }
    res["success"] = {"uncommon_links_24h": len(uncommon), "coverage_pct": res["coverage"]["coverage_pct"],
                      "passed": len(uncommon) >= 30 and res["coverage"]["coverage_pct"] >= 90}

    one = lambda q, *a: con.execute(q, a).fetchone()[0]
    res["moderation"] = {
        "flagged_accounts": dict(con.execute("SELECT status, count(*) FROM moderation GROUP BY 1").fetchall()),
        "authors_with_links": one("SELECT count(DISTINCT author) FROM links WHERE seen >= ? AND seen < ?", lo, hi),
        "flagged_authors_with_links": one("SELECT count(DISTINCT l.author) FROM links l JOIN moderation m USING(author) "
                                          "WHERE l.seen >= ? AND l.seen < ?", lo, hi),
        "crypto_authors": one("SELECT count(DISTINCT author) FROM links WHERE crypto = 1 AND seen >= ? AND seen < ?", lo, hi),
        "flagged_crypto_authors": one("SELECT count(DISTINCT l.author) FROM links l JOIN moderation m USING(author) "
                                      "WHERE l.crypto = 1 AND l.seen >= ? AND l.seen < ?", lo, hi),
    }
    if one("SELECT count(*) FROM sqlite_master WHERE name = 'profiles'"):
        def prof(where: str, authors=None) -> dict:
            ps = con.execute(f"SELECT author, created, followers, follows, posts FROM profiles {where}").fetchall()
            if authors is not None:
                ps = [p for p in ps if p[0] in authors]
            found = [p for p in ps if p[1]]
            age = [(epoch(PILOT[1]) - epoch(p[1])) / 86400 for p in found]
            return {"requested": len(ps), "found": len(found), "age_days": quantiles(age),
                    "followers": quantiles([p[2] for p in found]), "follows": quantiles([p[3] for p in found]),
                    "posts": quantiles([p[4] for p in found])}
        res["profiles"] = {"crypto_authors": prof(""),
                           "crypto_authors_flagged": prof("WHERE author IN (SELECT author FROM moderation)"),
                           "crypto_authors_on_matched_urls": prof("", matched_authors)}
    REPORT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "daily"}, ensure_ascii=False, indent=1))
    print(f"→ {REPORT.relative_to(ROOT)}")
    return 0


def profiles() -> int:
    """Kripto yazarların (dids tablosu) açılış tarihi ve sayıları; DID yerelde kalır, tabloya takma kimlikle yazılır."""
    import urllib.request

    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS profiles (author TEXT PRIMARY KEY, created TEXT, followers INTEGER, "
                "follows INTEGER, posts INTEGER, fetched TEXT NOT NULL)")
    todo = con.execute("SELECT author, did FROM dids WHERE author NOT IN (SELECT author FROM profiles)").fetchall()
    print(f"{len(todo):,} profil çekilecek", flush=True)
    now = datetime.now(timezone.utc).isoformat()[:19]
    for i in range(0, len(todo), 25):
        batch = dict((did, a) for a, did in todo[i:i + 25])
        qs = urllib.parse.urlencode([("actors", d) for d in batch])
        req = urllib.request.Request(f"{APPVIEW}?{qs}", headers={"User-Agent": UA})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    got = {p["did"]: p for p in json.load(r).get("profiles", [])}
                break
            except OSError as e:
                print(f"  hata ({e}), yeniden deneniyor", flush=True)
                time.sleep(2 ** attempt * 5)
        else:
            print("  vazgeçildi; tekrar çalıştırınca kaldığı yerden sürer")
            return 1
        rows = []
        for did, a in batch.items():  # bulunamayan (silinmiş/askıda) hesap: created NULL
            p = got.get(did) or {}
            rows.append((a, p.get("createdAt"), p.get("followersCount"), p.get("followsCount"), p.get("postsCount"), now))
        con.executemany("INSERT OR REPLACE INTO profiles VALUES (?,?,?,?,?,?)", rows)
        con.commit()
        if i // 25 % 40 == 0:
            print(f"  {i + len(batch):,}/{len(todo):,}", flush=True)
        time.sleep(1.0)
    print("tamam")
    return 0


def export(lo: str = PILOT[0], hi: str = PILOT[1]) -> int:
    """[lo, hi) penceresindeki takma kimlikli satırlar → İŞLENMİŞ/bluesky/url_<lo>_<hi>.parquet (veri sözlüğü §9).
    Link sütunları Reddit url.parquet ve TwiBot tweet_url ile aynı kuralla (twibot_tweets.url_sql).
    Karar 8: moderasyon işaretli hesapların satırları dışarı çıkmaz; dids ve profiles tabloları yerelde kalır."""
    import duckdb
    import pandas as pd

    sys.path.insert(0, str(ROOT / "src"))
    from twibot_tweets import url_sql

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    df = pd.read_sql("SELECT post_key, url, author, posted, seen, lang, crypto FROM links WHERE seen >= ? AND seen < ? "
                     "AND author NOT IN (SELECT author FROM moderation)", con, params=(lo, hi))
    shorteners = ", ".join(f"'{d}'" for d in SHORTENERS)
    out = EXPORT_DIR / f"url_{lo[:10]}_{hi[:10]}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    db.register("df", df)
    db.execute(f"""COPY (
        SELECT post_key AS post_id, author AS author_id, seen::TIMESTAMPTZ AS created_at,
               try_cast(posted AS TIMESTAMPTZ) AS posted_at, lang, crypto::BOOLEAN AS crypto,
               url, domain, url_norm, domain IN ({shorteners}) AS kisaltici
        FROM ({url_sql("SELECT * FROM df", "post_key, author, seen, posted, lang, crypto")})
        ORDER BY created_at
    ) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    tmp.replace(out)
    n, authors, short = db.execute(f"SELECT count(*), count(DISTINCT author_id), sum(kisaltici::INT) "
                                   f"FROM '{out.as_posix()}'").fetchone()
    print(f"{n:,} satır, {authors:,} yazar, kısaltıcı {short:,} → {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.0f} MB)")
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
    if cmd == "export":
        return export(*sys.argv[2:4])
    if cmd in ("report", "profiles"):
        return {"report": report, "profiles": profiles}[cmd]()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
