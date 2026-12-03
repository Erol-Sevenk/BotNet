"""Arctic Shift API'den seçili subreddit'lerin gönderi ve yorumlarını indirir (pilot + asıl toplama).

Çıktı: data/raw/reddit-arcticshift/<subreddit>_<kind>_<ay başı>_<sonraki ay başı>.jsonl.gz
Aralık takvim aylarına bölünür; var olan aylık dosya atlanır (kesilen indirme kaldığı aydan sürer).
Yalnız standart kütüphane.

Kullanım:
    python src/reddit_pilot.py [after] [before] [subreddit ...]
    # varsayılan: 2026-04-01 2026-10-01, SUBREDDITS (docs/plans/2026-10-24-reddit-asil-toplama.md)
"""
import gzip
import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "reddit-arcticshift"
API = "https://arctic-shift.photon-reddit.com/api"
UA = "veri-madenciligi-research/0.1 (academic; Afyon Kocatepe University)"

# pilot (Eylül 2026): CryptoCurrency, SatoshiStreetBets, pennystocks
SUBREDDITS = ["CryptoCurrency", "pennystocks", "Bitcoin", "CryptoMarkets", "stocks", "CryptoMoonShots",
              "ethereum", "defi"]  # son ikisi 2026-11-15'te eklendi (docs/plans/2026-11-15-ethereum-defi-ekleme.md)
FIELDS = {
    # API her alanı kabul etmiyor (ör. domain, is_self, permalink, removed_by_category geçersiz)
    "posts": "id,created_utc,author,author_fullname,subreddit,title,selftext,url,"
             "score,num_comments,link_flair_text",
    "comments": "id,created_utc,author,author_fullname,subreddit,link_id,parent_id,body,score,distinguished",
}
MIN_INTERVAL = 1.0  # saniyede en fazla 1 istek


def to_epoch(day: str) -> int:
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def get(kind: str, params: dict, backoff=lambda attempt: 15 * (attempt + 1),
        on_retry=lambda msg: print(msg, flush=True)) -> list:
    """backoff: sunucu "timeout"/5xx sonrası bekleme (sn); 429 ve ağ hatası beklemeleri sabit."""
    url = f"{API}/{kind}/search?{urllib.parse.urlencode(params)}"
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                body = json.load(r)
            if body.get("data") is not None:
                return body["data"]
            if "timeout" not in str(body.get("error", "")).lower():
                raise RuntimeError(f"API hatası: {body.get('error')}")
            wait = backoff(attempt)  # sunucu yoğun: "Timeout. Maybe slow down a bit"
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")
            if e.code == 429:
                wait = int(e.headers.get("X-RateLimit-Reset", "30")) + 1
            elif e.code >= 500 or "timeout" in msg.lower():
                wait = backoff(attempt)
            else:
                raise RuntimeError(f"HTTP {e.code}: {msg[:200]}") from None
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, json.JSONDecodeError):
            # HTTPException: RemoteDisconnected, IncompleteRead; ConnectionError: bağlantı sıfırlandı
            wait = 30 * (attempt + 1)
        on_retry(f"    bekleniyor {wait}s (deneme {attempt + 1})")
        time.sleep(wait)
    raise RuntimeError(f"istek başarısız: {url}")


def download(sub: str, kind: str, after: str, before: str, out: Path = OUT) -> None:
    dst = out / f"{sub}_{kind}_{after}_{before}.jsonl.gz"
    if dst.exists():
        print(f"{dst.name} zaten var, atlanıyor")
        return
    tmp = dst.with_suffix(".tmp")
    cursor, end = to_epoch(after), to_epoch(before)
    seen, total, last_call = set(), 0, 0.0
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        while True:
            time.sleep(max(0.0, MIN_INTERVAL - (time.time() - last_call)))
            last_call = time.time()
            # Aynı saniyedeki kayıtlar kaçmasın diye imleç 1 sn geriden başlar; tekrarlar id ile elenir.
            # `before` gönderilmez: ay sonunda kayıt az olunca sunucu `before`'lu sorguda hep
            # "Timeout" veriyor (2026-11-03). Ay sınırı burada uygulanır.
            page = get(kind, {"subreddit": sub, "after": cursor - 1,
                              "limit": "auto", "sort": "asc", "fields": FIELDS[kind]})
            fresh = [x for x in page if x["id"] not in seen and int(x["created_utc"]) < end]
            for x in fresh:
                seen.add(x["id"])
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
            total += len(fresh)
            if not fresh or any(int(x["created_utc"]) >= end for x in page):
                break
            cursor = max(int(x["created_utc"]) for x in page)
            day = datetime.fromtimestamp(cursor, timezone.utc).strftime("%Y-%m-%d %H:%M")
            print(f"  {sub} {kind}: {total} ({day})", flush=True)
    tmp.rename(dst)
    print(f"{dst.name}: {total} kayıt", flush=True)


def months(after: str, before: str) -> list:
    """[after, before) aralığını takvim aylarına böler."""
    start, end = datetime.strptime(after, "%Y-%m-%d"), datetime.strptime(before, "%Y-%m-%d")
    out = []
    while start < end:
        nxt = (start.replace(day=1) + timedelta(days=32)).replace(day=1)
        out.append((start.strftime("%Y-%m-%d"), min(nxt, end).strftime("%Y-%m-%d")))
        start = nxt
    return out


def main() -> None:
    after, before = (sys.argv[1:3] + ["2026-04-01", "2026-10-01"][len(sys.argv[1:3]):])
    subs = sys.argv[3:] or SUBREDDITS
    OUT.mkdir(parents=True, exist_ok=True)
    for sub in subs:
        for a, b in months(after, before):
            for kind in ("posts", "comments"):
                download(sub, kind, a, b)


if __name__ == "__main__":
    main()
