"""Reddit pilot analizi: yanıt grafiği istatistikleri, URL çıkarımı, zararlı URL arşivi eşleşmesi.

Girdi : data/raw/reddit-arcticshift/*.jsonl.gz, data/interim/url_archive.sqlite
Çıktı : data/processed/reddit_pilot_edges.csv   (takma kimlikli yanıt kenarları)
        data/processed/reddit_pilot_domains.csv (dış domain'ler, arşiv eşleşmesi)
        data/processed/reddit_pilot_stats.json
Yalnız standart kütüphane. Kullanıcı adları çıktılara yazılmaz (tuzlu SHA-256 takma kimlik).

Kullanım:
    python src/reddit_pilot_analyze.py
"""
import csv
import gzip
import hashlib
import json
import re
import secrets
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "reddit-arcticshift"
ARCHIVE = ROOT / "data" / "interim" / "url_archive.sqlite"
SALT_FILE = ROOT / "data" / "interim" / ".pseudonym_salt"
OUT = ROOT / "data" / "processed"

DELETED = {"[deleted]", "[removed]", None, ""}
URL_RE = re.compile(r"https?://[^\s<>\]\)\"'*|]+", re.I)
REDDIT_HOSTS = ("reddit.com", "redd.it", "redditmedia.com", "reddit.app.link")


def pseudonymizer():
    if not SALT_FILE.exists():
        SALT_FILE.write_text(secrets.token_hex(16), encoding="utf-8")
    salt = SALT_FILE.read_text(encoding="utf-8").strip()
    return lambda name: "u_" + hashlib.sha256((salt + name).encode()).hexdigest()[:12]


def is_bot(name: str) -> bool:
    n = name.lower()
    return n == "automoderator" or n.endswith("bot") or n.endswith("_bot") or n.endswith("-bot")


def host(url: str) -> str:
    try:
        h = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def load(sub: str, kind: str) -> list:
    rows = []
    for path in sorted(RAW.glob(f"{sub}_{kind}_*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            rows.extend(json.loads(line) for line in f)
    return rows


def components(edges) -> list:
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    sizes = Counter(find(x) for x in parent)
    return sorted(sizes.values(), reverse=True)


def archive_index():
    if not ARCHIVE.exists():
        return set(), {}
    con = sqlite3.connect(ARCHIVE)
    urls, hosts = set(), defaultdict(set)
    for url, source in con.execute("SELECT url, source FROM urls"):
        urls.add(url)
        h = host(url)
        if h:
            hosts[h].add(source)
    con.close()
    return urls, hosts


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pid = pseudonymizer()
    subs = sorted({p.name.split("_")[0] for p in RAW.glob("*.jsonl.gz")})
    mal_urls, mal_hosts = archive_index()

    stats = {"subreddits": {}}
    all_edges = Counter()
    url_uses = []  # (url, author, subreddit)

    for sub in subs:
        posts, comments = load(sub, "posts"), load(sub, "comments")
        author_of = {"t3_" + p["id"]: p.get("author") for p in posts}
        author_of.update({"t1_" + c["id"]: c.get("author") for c in comments})

        authors = Counter(x.get("author") for x in posts + comments)
        deleted = sum(n for a, n in authors.items() if a in DELETED)
        bot_items = sum(n for a, n in authors.items() if a not in DELETED and is_bot(a))
        bot_accounts = sorted(a for a in authors if a not in DELETED and is_bot(a))

        edges, unresolved, self_loops, deleted_edges = Counter(), 0, 0, 0
        for c in comments:
            src, dst = c.get("author"), author_of.get(c.get("parent_id"))
            if c.get("parent_id") not in author_of:
                unresolved += 1
            elif src in DELETED or dst in DELETED:
                deleted_edges += 1
            elif src == dst:
                self_loops += 1
            else:
                edges[(src, dst)] += 1
        human_edges = {e: w for e, w in edges.items() if not (is_bot(e[0]) or is_bot(e[1]))}
        nodes = {a for e in human_edges for a in e}
        comps = components(human_edges)
        reciprocal = sum(1 for (a, b) in human_edges if (b, a) in human_edges)
        in_deg = Counter()
        for (a, b), w in human_edges.items():
            in_deg[b] += w
        all_edges.update(human_edges)

        for p in posts:
            if p.get("url"):  # metin gönderilerinde url = kendi reddit bağlantısı, aşağıda elenir
                url_uses.append((p["url"], p.get("author"), sub))
            for u in URL_RE.findall(p.get("selftext") or ""):
                url_uses.append((u, p.get("author"), sub))
        for c in comments:
            for u in URL_RE.findall(c.get("body") or ""):
                url_uses.append((u, c.get("author"), sub))

        stats["subreddits"][sub] = {
            "posts": len(posts),
            "comments": len(comments),
            "unique_authors": len([a for a in authors if a not in DELETED]),
            "deleted_author_share": round(deleted / max(1, len(posts) + len(comments)), 4),
            "bot_like_accounts": bot_accounts,
            "bot_like_item_share": round(bot_items / max(1, len(posts) + len(comments)), 4),
            "reply_graph": {
                "comments_unresolved_parent": unresolved,
                "edges_dropped_deleted": deleted_edges,
                "self_loops": self_loops,
                "nodes": len(nodes),
                "edges_unique": len(human_edges),
                "interactions": sum(human_edges.values()),
                "reciprocity": round(reciprocal / max(1, len(human_edges)), 4),
                "components": len(comps),
                "largest_component_share": round(comps[0] / max(1, len(nodes)), 4) if comps else 0,
                "top10_in_degree": [[pid(a), n] for a, n in in_deg.most_common(10)],
            },
        }

    with (OUT / "reddit_pilot_edges.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "weight"])
        for (a, b), n in all_edges.most_common():
            w.writerow([pid(a), pid(b), n])

    # URL / domain analizi
    url_uses = [(u.rstrip(".,;:!?"), a, s) for u, a, s in url_uses]
    external = [(u, a, s) for u, a, s in url_uses
                if host(u) and not any(host(u) == r or host(u).endswith("." + r) for r in REDDIT_HOSTS)]
    by_domain = defaultdict(lambda: {"mentions": 0, "urls": set(), "authors": set(), "subs": set()})
    for u, a, s in external:
        d = by_domain[host(u)]
        d["mentions"] += 1
        d["urls"].add(u)
        d["subs"].add(s)
        if a not in DELETED:
            d["authors"].add(a)
    exact = {u for u, _, _ in external if u in mal_urls}
    with (OUT / "reddit_pilot_domains.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "mentions", "unique_urls", "distinct_authors", "subreddits",
                    "archive_host_match", "archive_exact_url_matches"])
        for dom, d in sorted(by_domain.items(), key=lambda kv: -kv[1]["mentions"]):
            w.writerow([dom, d["mentions"], len(d["urls"]), len(d["authors"]), "|".join(sorted(d["subs"])),
                        "|".join(sorted(mal_hosts.get(dom, ()))), len(d["urls"] & exact)])

    stats["urls"] = {
        "url_mentions_total": len(url_uses),
        "external_mentions": len(external),
        "external_unique_urls": len({u for u, _, _ in external}),
        "external_domains": len(by_domain),
        "top20_domains": [[d, v["mentions"]] for d, v in
                          sorted(by_domain.items(), key=lambda kv: -kv[1]["mentions"])[:20]],
        "archive_exact_url_matches": len(exact),
        "archive_host_matches": sorted(d for d in by_domain if d in mal_hosts),
    }
    (OUT / "reddit_pilot_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
