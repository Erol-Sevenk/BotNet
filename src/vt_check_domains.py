"""Domain listesini VirusTotal Public API ile kontrol eder (4 istek/dk, 500/gün).

Sonuçlar data/interim/vt_domains.sqlite'ta önbelleklenir; aynı domain tekrar sorgulanmaz.

Kullanım:
    python src/vt_check_domains.py <domains.csv> [adet]   # 'domain' sütunu; varsayılan adet 100
"""
import csv
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "interim" / "vt_domains.sqlite"
INTERVAL = 15.5  # 4 istek/dk

# Bilinen, yaygın domain'ler kotayı harcamasın diye atlanır (pilot için kaba liste).
SKIP = {
    "x.com", "twitter.com", "youtube.com", "youtu.be", "google.com", "docs.google.com", "drive.google.com",
    "forms.gle", "sites.google.com", "share.google", "github.com", "raw.githubusercontent.com", "linkedin.com",
    "tiktok.com", "t.co", "t.me", "discord.gg", "discord.com", "imgur.com", "i.imgur.com", "wikipedia.org",
    "en.wikipedia.org", "medium.com", "substack.com", "sec.gov", "finance.yahoo.com", "yahoo.com",
    "bloomberg.com", "reuters.com", "cnbc.com", "wsj.com", "ft.com", "fortune.com", "forbes.com",
    "coindesk.com", "cointelegraph.com", "theblock.co", "decrypt.co", "tradingview.com", "coinmarketcap.com",
    "coingecko.com", "robinhood.com", "kraken.com", "support.kraken.com", "coinbase.com", "binance.com",
    "etherscan.io", "globenewswire.com", "prnewswire.com", "businesswire.com", "accessnewswire.com",
    "nasdaq.com", "marketwatch.com", "investing.com", "apple.com", "apps.apple.com", "play.google.com",
    "amazon.com", "facebook.com", "instagram.com", "nytimes.com", "cnn.com", "bbc.com", "bbc.co.uk",
}


def env(name: str) -> str:
    found = re.search(rf"^{name}=(.*)$", (ROOT / ".env").read_text(encoding="utf-8"), re.M)
    return found.group(1).strip() if found else ""


def main() -> int:
    src, limit = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 100
    key = env("VIRUSTOTAL_API_KEY")
    if not key:
        print("VIRUSTOTAL_API_KEY .env'de yok")
        return 1
    con = sqlite3.connect(CACHE)
    con.execute("""CREATE TABLE IF NOT EXISTS domains (
        domain TEXT PRIMARY KEY, checked_at TEXT, http_status INTEGER,
        malicious INTEGER, suspicious INTEGER, harmless INTEGER, undetected INTEGER,
        reputation INTEGER, categories TEXT, creation_date INTEGER)""")
    done = {d for (d,) in con.execute("SELECT domain FROM domains")}
    with src.open(encoding="utf-8") as f:
        todo = [r["domain"] for r in csv.DictReader(f) if r["domain"] not in SKIP and r["domain"] not in done]
    todo = todo[:limit]
    print(f"{len(todo)} domain sorgulanacak (~{len(todo) * INTERVAL / 60:.0f} dk)", flush=True)
    for i, dom in enumerate(todo, 1):
        started = time.time()
        req = urllib.request.Request(f"https://www.virustotal.com/api/v3/domains/{dom}", headers={"x-apikey": key})
        row = [dom, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")]
        try:
            for attempt in range(5):  # geçici ağ/DNS hatalarında bekle ve tekrar dene
                try:
                    with urllib.request.urlopen(req, timeout=60) as r:
                        a = json.load(r)["data"]["attributes"]
                    break
                except (urllib.error.URLError, TimeoutError) as e:
                    if isinstance(e, urllib.error.HTTPError) or attempt == 4:
                        raise
                    print(f"  ağ hatası ({e}), {60 * (attempt + 1)} sn bekleniyor", flush=True)
                    time.sleep(60 * (attempt + 1))
            s = a.get("last_analysis_stats", {})
            row += [200, s.get("malicious"), s.get("suspicious"), s.get("harmless"), s.get("undetected"),
                    a.get("reputation"), json.dumps(a.get("categories", {}), ensure_ascii=False), a.get("creation_date")]
        except urllib.error.HTTPError as e:
            if e.code in (401, 429):  # anahtar hatası veya kota doldu: dur
                print(f"HTTP {e.code} — durduruldu ({i - 1} sorgu yapıldı)")
                break
            row += [e.code] + [None] * 7
        con.execute("INSERT OR REPLACE INTO domains VALUES (?,?,?,?,?,?,?,?,?,?)", row)
        con.commit()
        print(f"{i}/{len(todo)} {dom}: malicious={row[3]} suspicious={row[4]}", flush=True)
        time.sleep(max(0.0, INTERVAL - (time.time() - started)))
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
