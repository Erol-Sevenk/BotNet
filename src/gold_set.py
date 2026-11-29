"""Reddit altın seti: örneklem, kartlar, uyum, son etiket (plan: docs/plans/2026-11-19-altin-set-defteri.md).

Bölüm A  orneklem  ~300 hesap (Y: skor ≥ 2, site ailesi başına ≤ 20 · S: skor 1, sinyal başına 35 · R: rastgele 100),
                   5 örnek kart, 30 deneme kartı; kartlar tek HTML (internetsiz, linkler tıklanamaz, ek maskeleme).
                   eslesme.parquet (kart → author_id, katman, ağırlık) EKRANA BASILMAZ; uzlaşma bitene kadar açılmaz.
Bölüm B  uyum      iki etiketçi → Cohen's kappa (5 sınıf, ikili), karışıklık, anlaşmazlıklar (yalnız kart_no).
         coklu     çok etiketçi (LLM'ler; plan 2026-11-29) → oylar, çoğunluk (yarıdan fazla oy), Fleiss ve çift kappa.
Bölüm C  son       çoğunluk + uzlaşma (çoğunluksuz kartlar) → etiket.parquet + ağırlıklı precision / prevalans.

Kullanım (yerel deneme; Colab'da notebooks/12_altin_set.ipynb fonksiyonları doğrudan çağırır):
    python src/gold_set.py orneklem <İŞLENMİŞ> --metamask <config.json> --veri <eşleme klasörü> --kart <kart klasörü>
    python src/gold_set.py kartlar <İŞLENMİŞ> --metamask <config.json> --veri <eşleme klasörü> --kart <kart klasörü> --neden "…"
    python src/gold_set.py paketler <İŞLENMİŞ> --metamask <config.json> --veri <eşleme klasörü> --out <paket klasörü>
    python src/gold_set.py uyum <etiketci1.csv> <etiketci2.csv> [--deneme <kart_listesi.json>]
    python src/gold_set.py coklu claude=<csv> gemini=<csv> glm=<csv> qwen=<csv> --out <klasör>
    python src/gold_set.py son <eslesme.parquet> <llm_ana_oylar.csv> <uzlasma.csv> <zayif_etiket.parquet> --out <klasör>
"""
import argparse
import hashlib
import html
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd

import reddit_weak_labels as wl
from twibot_tweets import q

TOHUM = "altin-set-2026-11-19"
AILE_SINIRI = 20
SINYAL_BASINA = 35
RASTGELE = 100
DENEME = {"Y": 6, "S": 16, "R": 8}
MAX_ICERIK, MAX_GONDERI, MAX_LINK, MAX_BAGLAM = 50, 10, 30, 3
METIN_MAX, BAGLAM_METIN_MAX = 1500, 600
KOPYA_KARAKTER = wl.KOPYA_KARAKTER
LINK_YAZAR = (2, 100)  # bağlamdaki ortak link: Co-URL aday kuralı (§7.6)
ETIKETLER = ["dolandirici", "koordineli", "otomatik_zararsiz", "normal", "karar_yok"]
SUPHELI = {"dolandirici", "koordineli"}
GUVEN = ["1", "2", "3"]
SINYAL_AD = {"s_zararli_link": "link", "s_genc_hizli": "genc", "s_kopya_metin": "kopya", "s_koordinasyon": "koord"}
GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    """pyarrow'suz ortamda da çalışsın diye DuckDB ile; önce .tmp, sonra ad değişir."""
    tmp = path.with_name(path.name + ".tmp")
    con = duckdb.connect()
    con.register("df", df)
    con.execute(f"COPY df TO {q(tmp)} (FORMAT parquet)")
    con.close()
    tmp.replace(path)


def read_parquet(path: Path) -> pd.DataFrame:
    return duckdb.sql(f"SELECT * FROM read_parquet({q(path)})").df()


def anahtar(author_id: str, tuz: str = "") -> str:
    """Motordan bağımsız, tekrarlanabilir rastgele sıra."""
    return hashlib.md5(f"{TOHUM}|{tuz}|{author_id}".encode()).hexdigest()


# ── maskeleme ───────────────────────────────────────────────────────────────────────────────────────────────
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
MESAJ = re.compile(r"(?i)\b(t\.me|telegram\.me|telegram\.dog|wa\.me|api\.whatsapp\.com|chat\.whatsapp\.com)/[^\s)\]>\"']+")
PARAMETRE = re.compile(r"((?:https?://|www\.)[^\s?#)\]>\"']+)[?#][^\s)\]>\"']*")
KULLANICI = re.compile(r"(?<![\w@/.])@[A-Za-z0-9_]{2,}")
# Reddit adı: profil subreddit'i r/u_ad (kaynakta maskelenmiyor) ve kaynakta kaçmış u/ad
REDDIT_AD = re.compile(r"(?i)(?<![A-Za-z0-9_])(r/u_|/?u/)[A-Za-z0-9_-]{3,20}")
TELEFON = re.compile(r"(?<![\w.,/=_-])\+?\d[\d\s().-]{8,}\d(?![\w.,])")  # URL yolundaki kimlikler hariç
TARIH = re.compile(r"\d{4}-\d{2}-\d{2}")
ONDALIK = re.compile(r"^\d+\.\d+$")
KIMLIK = re.compile(r"\br_[0-9a-f]{10}\b")


def mask(text: str | None, say: Counter) -> str:
    if not text:
        return ""

    def sub(rx, repl, name, s):
        def f(m):
            r = repl(m) if callable(repl) else repl
            if r != m.group(0):
                say[name] += 1
            return r
        return rx.sub(f, s)

    def msg(m):
        host = m.group(1).lower()
        return f"{host}/[{'telegram' if 't' == host[0] else 'whatsapp'}]"

    def tel(m):
        s, digits = m.group(0), re.sub(r"\D", "", m.group(0))
        if not 10 <= len(digits) <= 15 or TARIH.search(s) or ONDALIK.match(s):  # tablo satırı, kripto tutarı
            return s
        return "[telefon]"

    s = sub(EPOSTA, "[eposta]", "eposta", text)
    s = sub(MESAJ, msg, "mesajlasma", s)
    s = sub(PARAMETRE, lambda m: m.group(1), "parametre", s)
    s = sub(KULLANICI, "[kullanici]", "kullanici", s)
    s = sub(REDDIT_AD, lambda m: m.group(1) + "[kullanici]", "kullanici_reddit", s)
    s = sub(TELEFON, tel, "telefon", s)
    return s


def kisalt(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n].rstrip() + " …"


# ── Bölüm A: örneklem ──────────────────────────────────────────────────────────────────────────────────────
def connect(root: Path, metamask: Path):
    """Zayıf etiket betiğinin tablolarını kurar (link, zararli_dom, author/post/comment/url görünümleri)."""
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    wl.load(con, root, metamask, None, {})
    wl.signals(con, {})
    con.execute(f"CREATE TABLE zayif AS SELECT * FROM read_parquet({q(root / 'reddit_temiz' / 'zayif_etiket.parquet')})")
    # aile: kara listedeki alan adının kayıt etiketi (switcher.finance, switcher.fi → switcher)
    con.execute("""CREATE TABLE aile AS SELECT DISTINCT author_id, regexp_extract(d, '([a-z0-9-]+)\\.[a-z0-9-]+$', 1) AS aile
                   FROM link WHERE d IN (SELECT d FROM zararli_dom)""")
    return con


def capped(ids: list, aileler: dict, n: int | None, sinir: int) -> tuple[list, list]:
    """Sırayla seç; bir hesabın ailelerinden biri sınırı doldurduysa atla. Dönüş: (seçilen, sınır yüzünden atlanan)."""
    say, secilen, atlanan = Counter(), [], []
    for a in ids:
        if n is not None and len(secilen) >= n:
            break
        fams = aileler.get(a, set())
        if any(say[f] >= sinir for f in fams):
            atlanan.append(a)
            continue
        secilen.append(a)
        say.update(fams)
    return secilen, atlanan


def sample(con) -> tuple[pd.DataFrame, list, dict]:
    z = con.execute("SELECT author_id, skor, icerik, bot_adi, " + ", ".join(SINYAL_AD) + " FROM zayif").df()
    aileler = {}
    for a, f in con.execute("SELECT author_id, aile FROM aile").fetchall():
        aileler.setdefault(a, set()).add(f)
    sirala = lambda ids, tuz: sorted(ids, key=lambda a: anahtar(a, tuz))
    rows, info = [], {}

    y_pool = sirala(z.loc[z.skor >= 2, "author_id"], "Y")
    y, y_skip = capped(y_pool, aileler, None, AILE_SINIRI)
    info["Y"] = {"havuz": len(y_pool), "secilen": len(y), "aile_siniri_disi": len(y_skip)}
    rows += [(a, "Y", "skor2", len(y_pool) / len(y)) for a in y]

    info["S"] = {}
    for s, ad in SINYAL_AD.items():
        pool = sirala(z.loc[(z.skor == 1) & z[s], "author_id"], "S" + ad)
        sec, _ = capped(pool, aileler, SINYAL_BASINA, AILE_SINIRI) if ad == "link" else (pool[:SINYAL_BASINA], [])
        info["S"][ad] = {"havuz": len(pool), "secilen": len(sec)}
        rows += [(a, "S", ad, len(pool) / len(sec)) for a in sec]

    r_pool = sirala(z.loc[(z.icerik >= 5) & (z.skor == 0) & ~z.bot_adi, "author_id"], "R")
    rows += [(a, "R", "rastgele", len(r_pool) / RASTGELE) for a in r_pool[:RASTGELE]]
    info["R"] = {"havuz": len(r_pool), "secilen": min(RASTGELE, len(r_pool))}

    df = pd.DataFrame(rows, columns=["author_id", "katman", "alt_katman", "agirlik"])
    df = df.sort_values("author_id", key=lambda c: c.map(lambda a: anahtar(a, "kart"))).reset_index(drop=True)
    df["kart_no"] = [f"K{i:03d}" for i in range(1, len(df) + 1)]  # kart sırası karışık: katman sızmaz
    df["deneme"] = False
    for kat, n in DENEME.items():
        sub = df[df.katman == kat]
        if kat == "S":  # alt katmanlara eşit
            per = n // len(SINYAL_AD)
            idx = [i for ad in SINYAL_AD.values()
                   for i in sorted(sub.index[sub.alt_katman == ad], key=lambda i: anahtar(df.author_id[i], "deneme"))[:per]]
        else:
            idx = sorted(sub.index, key=lambda i: anahtar(df.author_id[i], "deneme"))[:n]
        df.loc[idx, "deneme"] = True

    # örnek kartlar: örneklem dışından, birlikte konuşmak için (etiketlenmez)
    chosen = set(df.author_id)
    def first(mask, tuz):
        ids = [a for a in sirala(z.loc[mask, "author_id"], tuz) if a not in chosen]
        return ids[0] if ids else None
    ornek = [first(z.author_id.isin(y_skip), "o1") or first((z.skor == 1) & z.s_zararli_link, "o1"),
             first((z.skor == 1) & z.s_genc_hizli, "o2"), first((z.skor == 1) & z.s_koordinasyon, "o3"),
             first(z.bot_adi & (z.icerik >= 5), "o4"), first((z.icerik >= 5) & (z.skor == 0) & ~z.bot_adi, "o5")]
    ornek = [a for a in ornek if a]
    info["toplam"] = len(df)
    info["deneme"] = int(df.deneme.sum())
    info["ornek"] = len(ornek)
    return df, ornek, info


# ── Bölüm A: kart verisi ───────────────────────────────────────────────────────────────────────────────────
def card_data(con, ids: list) -> dict:
    con.execute("CREATE OR REPLACE TEMP TABLE secilen AS SELECT unnest(?::VARCHAR[]) AS author_id", [ids])
    con.execute("""CREATE OR REPLACE TEMP TABLE tum_oge AS
        SELECT id, author_id, created_at, subreddit, 'gonderi' AS tur, title AS baslik,
               CASE WHEN metin_durumu = 'dolu' THEN selftext END AS metin, metin_durumu AS durum,
               CASE WHEN metin_durumu = 'bos' THEN url END AS gonderi_linki
        FROM post WHERE author_id IS NOT NULL
        UNION ALL
        SELECT id, author_id, created_at, subreddit, 'yorum', NULL, CASE WHEN metin_durumu = 'dolu' THEN body END,
               metin_durumu, NULL
        FROM comment WHERE author_id IS NOT NULL""")
    oge = con.execute("SELECT * FROM tum_oge WHERE author_id IN (SELECT author_id FROM secilen) ORDER BY created_at, id").df()
    ozet = {r[0]: r[1:] for r in con.execute(
        "SELECT author_id, gonderi, yorum FROM author WHERE author_id IN (SELECT author_id FROM secilen)").fetchall()}
    saat = con.execute("""SELECT author_id, isodow(created_at) - 1, hour(created_at), count(*) FROM tum_oge
                          WHERE author_id IN (SELECT author_id FROM secilen) GROUP BY ALL""").fetchall()
    linkler = con.execute(f"""
        SELECT author_id, regexp_replace(n, '[?#].*$', '') AS link, count(*) AS kez FROM link
        WHERE author_id IN (SELECT author_id FROM secilen) GROUP BY 1, 2 ORDER BY 1, 3 DESC, 2""").fetchall()
    yanit = dict(((a, k), n) for a, k, n in con.execute("""
        SELECT source_id, 'verdigi', count(DISTINCT target_id) FROM kenar WHERE relation = 'yanit'
            AND source_id IN (SELECT author_id FROM secilen) GROUP BY 1
        UNION ALL
        SELECT target_id, 'alan', count(DISTINCT source_id) FROM kenar WHERE relation = 'yanit'
            AND target_id IN (SELECT author_id FROM secilen) GROUP BY 1""").fetchall())

    # bağlam: aynı normalize metin (≥ 80 karakter) veya aynı link (2–100 hesap) paylaşan diğer hesapların öğeleri
    con.execute(f"""CREATE OR REPLACE TEMP TABLE norm AS
        SELECT id, author_id, created_at, trim(regexp_replace(lower(concat_ws(' ', baslik, metin)), '[^a-z0-9]+', ' ', 'g')) AS m
        FROM tum_oge WHERE metin IS NOT NULL OR tur = 'gonderi'""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE ortak_link AS
        SELECT n FROM link WHERE n <> d GROUP BY 1
        HAVING count(DISTINCT author_id) BETWEEN {LINK_YAZAR[0]} AND {LINK_YAZAR[1]}""")
    # kendi_ilk: kart hesabının aynı metni / linki ilk paylaştığı an (kartta "bu hesaptan önce / sonra")
    baglam_rows = con.execute(f"""
        WITH metin_es AS (
            SELECT s.author_id AS kart, o.author_id AS diger, o.id, 'aynı metin' AS neden, 0 AS oncelik,
                   min(s.created_at) AS kendi_ilk
            FROM norm s JOIN norm o ON o.m = s.m AND o.author_id <> s.author_id
            WHERE s.author_id IN (SELECT author_id FROM secilen) AND length(s.m) >= {KOPYA_KARAKTER}
            GROUP BY 1, 2, 3, 4, 5),
        link_oge AS (
            SELECT u.kaynak_id, u.author_id, coalesce(k.hedef_url_norm, u.url_norm) AS n
            FROM url u LEFT JOIN kisaltici k USING (url_norm) WHERE NOT u.reddit_ici AND u.author_id IS NOT NULL),
        kendi_link AS (
            SELECT l.author_id, l.n, min(t.created_at) AS kendi_ilk
            FROM link_oge l JOIN tum_oge t ON t.id = l.kaynak_id
            WHERE l.author_id IN (SELECT author_id FROM secilen) GROUP BY 1, 2),
        link_es AS (
            SELECT DISTINCT s.author_id, o.author_id, o.kaynak_id, 'aynı link: ' || regexp_replace(s.n, '[?#].*$', ''), 1,
                   s.kendi_ilk
            FROM kendi_link s
            JOIN ortak_link USING (n) JOIN link_oge o ON o.n = s.n AND o.author_id <> s.author_id)
        SELECT x.kart, x.diger, x.neden, x.oncelik, x.kendi_ilk, t.id, t.created_at, t.subreddit, t.baslik, t.metin, t.durum
        FROM (SELECT * FROM metin_es UNION ALL SELECT * FROM link_es) x JOIN tum_oge t ON t.id = x.id""").df()

    cards = {a: {"oge": [], "saat": [[0] * 24 for _ in range(7)], "linkler": [], "baglam": []} for a in ids}
    for a, g in oge.groupby("author_id"):
        posts, comments = g[g.tur == "gonderi"], g[g.tur == "yorum"]
        def spread(df, n):
            if len(df) <= n:
                return df
            return df.iloc[sorted({round(i * (len(df) - 1) / (n - 1)) for i in range(n)})]
        posts = spread(posts, MAX_GONDERI)
        comments = spread(comments, MAX_ICERIK - len(posts))
        c = cards[a]
        c["oge"] = pd.concat([posts, comments]).sort_values(["created_at", "id"]).to_dict("records")
        c["oge_toplam"] = len(g)
        c["subreddit"] = g.subreddit.value_counts().to_dict()
        c["ilk"], c["son"] = g.created_at.min(), g.created_at.max()
        c["etkin_gun"] = g.created_at.dt.date.nunique()
    for a, dow, hr, n in saat:
        cards[a]["saat"][dow][hr] = n
    for a, link, kez in linkler:
        if len(cards[a]["linkler"]) < MAX_LINK:
            cards[a]["linkler"].append((link, kez))
    for a, c in cards.items():
        c["gonderi"], c["yorum"] = ozet.get(a, (0, 0))
        c["yanit_verdigi"], c["yanit_alan"] = yanit.get((a, "verdigi"), 0), yanit.get((a, "alan"), 0)
        b = baglam_rows[baglam_rows.kart == a]
        if len(b):
            # bağ kırıcılar: aynı diğer hesabın birden çok öğesi / aynı saniyedeki öğeler → sonuç satır sırasına bağlı kalmasın
            b = b.assign(_k=b.diger.map(lambda d: anahtar(d, a))).sort_values(["oncelik", "_k", "created_at", "id", "neden"])
            b = b.drop_duplicates("diger").head(MAX_BAGLAM)
            c["baglam"] = b.to_dict("records")
    return cards


# ── Bölüm A: HTML ──────────────────────────────────────────────────────────────────────────────────────────
CSS = """
:root{--bg:#fbfaf7;--fg:#1d1c1a;--mut:#6b6a65;--line:#e2e0d8;--card:#fff;--acc:#2a62b8;--rm:#9a5b13}
@media (prefers-color-scheme:dark){:root{--bg:#18181a;--fg:#e8e6e1;--mut:#a09e98;--line:#34343a;--card:#212125;--acc:#7ea8ec;--rm:#e0a050}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;z-index:1}
header b{font-size:18px;margin-right:auto} button,select{font:inherit;padding:4px 10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg);cursor:pointer}
main{max-width:860px;margin:0 auto;padding:16px} section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:0 0 14px}
h2{font-size:15px;margin:0 0 8px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em} .kart{display:none} .kart.aktif{display:block}
.oz{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px 16px} .oz div span{display:block;color:var(--mut);font-size:12px}
.oge{border-top:1px solid var(--line);padding:8px 0} .oge:first-of-type{border-top:0} .meta{color:var(--mut);font-size:12px} .rm{color:var(--rm);font-style:italic}
.metin{white-space:pre-wrap;overflow-wrap:anywhere} .baslik{font-weight:600} .link{font-family:ui-monospace,Consolas,monospace;font-size:13px;overflow-wrap:anywhere}
table.saat{border-collapse:collapse;font-size:11px} table.saat td{width:18px;height:16px;text-align:center;border:1px solid var(--line)} table.saat th{font-weight:400;color:var(--mut);padding:0 4px}
.not{color:var(--mut);font-size:13px}
"""
JS = """
const k=[...document.querySelectorAll('.kart')],s=document.getElementById('sec');let i=0;
k.forEach((x,j)=>{const o=document.createElement('option');o.value=j;o.textContent=x.dataset.no;s.appendChild(o)});
function g(j){if(j<0||j>=k.length)return;k[i].classList.remove('aktif');i=j;k[i].classList.add('aktif');s.value=i;
document.getElementById('sira').textContent=(i+1)+' / '+k.length;window.scrollTo(0,0);try{localStorage.setItem(document.title,i)}catch(e){}}
s.onchange=()=>g(+s.value);document.getElementById('geri').onclick=()=>g(i-1);document.getElementById('ileri').onclick=()=>g(i+1);
document.addEventListener('keydown',e=>{if(e.target.tagName==='SELECT')return;if(e.key==='ArrowRight')g(i+1);if(e.key==='ArrowLeft')g(i-1)});
let b=0;try{b=+(localStorage.getItem(document.title)||0)}catch(e){}k[0].classList.add('aktif');g(Math.min(b,k.length-1));
"""


def tarih(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d %H:%M")


def val(o: dict, k: str):
    """pandas kayıtlarında boş değer NaN / None / NaT gelir → None."""
    x = o.get(k)
    return None if x is None or (not isinstance(x, str) and pd.isna(x)) else x


def oge_html(o: dict, say: Counter, max_len: int, onek: str = "") -> str:
    e = html.escape
    baslik, metin, link = val(o, "baslik"), val(o, "metin"), val(o, "gonderi_linki")
    tur = "gönderi" if baslik is not None else "yorum"
    parts = [f'<div class="meta">{onek}{tarih(o["created_at"])} UTC · r/{e(o["subreddit"])} · {tur}</div>']
    if baslik:
        parts.append(f'<div class="baslik">{e(kisalt(mask(baslik, say), 300))}</div>')
    if metin:
        parts.append(f'<div class="metin">{e(kisalt(mask(metin, say), max_len))}</div>')
    elif val(o, "durum") in ("kaldirildi", "silindi"):
        parts.append(f'<div class="rm">[{"kaldırıldı" if o["durum"] == "kaldirildi" else "silindi"}]</div>')
    if link:
        parts.append(f'<div class="link">→ {e(mask(link, say))}</div>')
    return '<div class="oge">' + "".join(parts) + "</div>"


def sira(b: dict) -> str:
    """Bağlam öğesi kart hesabının aynı metni / linki ilk paylaşımına göre ne zaman (kopyalayan kim?)."""
    o, k = pd.Timestamp(b["created_at"]), pd.Timestamp(b["kendi_ilk"])
    return "bu hesaptan önce" if o < k else "bu hesaptan sonra" if o > k else "bu hesapla aynı anda"


def card_html(no: str, c: dict, say: Counter) -> str:
    e = html.escape
    subs = ", ".join(f"r/{e(k)} ({v})" for k, v in c.get("subreddit", {}).items())
    ozet = [("Gönderi", c["gonderi"]), ("Yorum", c["yorum"]), ("İlk görülme", tarih(c["ilk"])[:10] if "ilk" in c else "—"),
            ("Son görülme", tarih(c["son"])[:10] if "son" in c else "—"), ("Etkin gün", c.get("etkin_gun", 0)),
            ("Yanıt verdiği hesap", c["yanit_verdigi"]), ("Ona yanıt veren hesap", c["yanit_alan"])]
    out = [f'<div class="kart" data-no="{no}"><section><h2>Kart {no} · Özet</h2><div class="oz">'
           + "".join(f"<div><span>{k}</span>{e(str(v))}</div>" for k, v in ozet)
           + f'</div><p class="not">Subreddit: {subs or "—"}</p></section>']
    mx = max(max(r) for r in c["saat"]) or 1
    rows = "".join(f"<tr><th>{GUNLER[d]}</th>" + "".join(
        f'<td style="background:rgba(42,98,184,{v / mx:.2f})" title="{v}">{v or ""}</td>' for v in c["saat"][d]) + "</tr>"
                   for d in range(7))
    out.append('<section><h2>Saat × gün (UTC)</h2><div style="overflow-x:auto"><table class="saat"><tr><th></th>'
               + "".join(f"<th>{h}</th>" for h in range(24)) + f"</tr>{rows}</table></div></section>")
    n_oge = c.get("oge_toplam", 0)
    out.append(f'<section><h2>İçerik ({len(c["oge"])} / {n_oge}, eskiden yeniye)</h2>'
               + ("".join(oge_html(o, say, METIN_MAX) for o in c["oge"]) or '<p class="not">İçerik yok.</p>') + "</section>")
    out.append('<section><h2>Dış linkler (tıklanamaz; kısa linkler hedefiyle)</h2>'
               + ("".join(f'<div class="link">{e(mask(l, say))}{f" ×{k}" if k > 1 else ""}</div>' for l, k in c["linkler"])
                  or '<p class="not">Dış link yok.</p>') + "</section>")
    bag = ""
    for harf, b in zip("ABC", c["baglam"]):
        bag += oge_html(b, say, BAGLAM_METIN_MAX, f"<b>Hesap {harf}</b> · <b>{sira(b)}</b> · {e(mask(b['neden'], say))} · ")
    out.append('<section><h2>Bağlam: aynı metni / linki paylaşan diğer hesaplar (en çok 3 örnek)</h2>'
               + (bag or '<p class="not">Yok.</p>') + "</section></div>")
    return "".join(out)


def render(baslik: str, kartlar: list[tuple[str, dict]], say: Counter) -> str:
    body = "".join(card_html(no, c, say) for no, c in kartlar)
    doc = (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<meta name="referrer" content="no-referrer"><title>{html.escape(baslik)}</title><style>{CSS}</style></head><body>'
           f'<header><b>{html.escape(baslik)}</b><button id="geri">←</button><select id="sec"></select>'
           f'<button id="ileri">→</button><span id="sira" class="not"></span></header><main>{body}</main><script>{JS}</script></body></html>')
    if KIMLIK.search(doc):
        raise SystemExit("kart HTML'inde takma kimlik (r_…) kaldı — yazılmadı")
    return doc


ESLESME_SUTUN = ["kart_no", "author_id", "katman", "alt_katman", "agirlik", "deneme"]


def write_cards(con, df: pd.DataFrame, ornek: list, kart: Path) -> dict:
    """Üç kart dosyası; ana kartların maskeleme ve içerik sayıları döner."""
    cards = card_data(con, list(df.author_id) + ornek)
    say = Counter()
    by_no = [(r.kart_no, cards[r.author_id]) for r in df.sort_values("kart_no").itertuples()]
    deneme = [(r.kart_no, cards[r.author_id]) for r in df[df.deneme].sort_values("kart_no").itertuples()]
    ornek_k = [(f"Ö{i}", cards[a]) for i, a in enumerate(ornek, 1)]
    ornek_say = Counter()
    kart.mkdir(parents=True, exist_ok=True)
    (kart / "kartlar.html").write_text(render("Altın set — kartlar", by_no, say), encoding="utf-8")
    (kart / "deneme_kartlar.html").write_text(render("Altın set — deneme turu", deneme, Counter()), encoding="utf-8")
    (kart / "ornek_kartlar.html").write_text(render("Altın set — örnek kartlar", ornek_k, ornek_say), encoding="utf-8")
    bos = sum(1 for _, c in by_no if all(val(o, "metin") is None for o in c["oge"]))
    return {"maskeleme_ana_kartlar": dict(say), "maskeleme_ornek_kartlar": dict(ornek_say),
            "metinsiz_kart": bos, "baglamli_kart": sum(1 for _, c in by_no if c["baglam"])}


def orneklem(root: Path, metamask: Path, veri: Path, kart: Path) -> dict:
    if (veri / "eslesme.parquet").exists():
        raise SystemExit(f"{veri / 'eslesme.parquet'} zaten var: örneklem bir kez çekilir (yeniden çekmek için önce sil)")
    con = connect(root, metamask)
    df, ornek, info = sample(con)
    veri.mkdir(parents=True, exist_ok=True)
    kartlar_info = write_cards(con, df, ornek, kart)
    liste = {"ana": sorted(df.kart_no), "deneme": sorted(df.kart_no[df.deneme])}
    (veri / "kart_listesi.json").write_text(json.dumps(liste, ensure_ascii=False), encoding="utf-8")
    write_parquet(df[ESLESME_SUTUN], veri / "eslesme.parquet")
    info.update({"tohum": TOHUM, "aile_siniri": AILE_SINIRI, **kartlar_info})
    (veri / "kontrol.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


def yeniden_cek(root: Path, metamask: Path, eslesme: Path):
    """Örneklemi aynı tohumla yeniden çeker; var olan eşlemeyle bire bir aynı olmalı (eşleme ekrana basılmaz)."""
    if not eslesme.exists():
        raise SystemExit(f"{eslesme} yok: önce orneklem")
    con = connect(root, metamask)
    df, ornek, _ = sample(con)
    eski = read_parquet(eslesme)[ESLESME_SUTUN].sort_values("kart_no").reset_index(drop=True)
    yeni = df[ESLESME_SUTUN].sort_values("kart_no").reset_index(drop=True)
    ayni = (len(eski) == len(yeni)
            and all((eski[c].astype(str) == yeni[c].astype(str)).all() for c in ESLESME_SUTUN if c != "agirlik")
            and ((eski.agirlik - yeni.agirlik).abs() < 1e-9).all())
    if not ayni:
        raise SystemExit("yeniden çekilen örneklem eşlemeyle aynı değil — çıktı yazılmadı")
    return con, df, ornek


def kartlari_yenile(root: Path, metamask: Path, eslesme: Path, kontrol: Path, kart: Path, neden: str) -> dict:
    """Kartları yeniden üretir (maske düzeltmesi vb.); kart numaraları ve kayıt sayfaları değişmez."""
    con, df, ornek = yeniden_cek(root, metamask, eslesme)
    info = {"tarih": pd.Timestamp.now("UTC").strftime("%Y-%m-%d"), "neden": neden, **write_cards(con, df, ornek, kart)}
    k = json.loads(kontrol.read_text(encoding="utf-8")) if kontrol.exists() else {}
    k.setdefault("kartlar_yeniden", []).append(info)
    kontrol.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


# ── LLM etiketçi: düz metin paketler ve cevaplar (plan: docs/plans/2026-11-20-llm-etiketci.md) ─────────────
PAKET_BOYUTU = 25


def oge_text(o: dict, say: Counter, max_len: int, onek: str = "") -> str:
    baslik, metin, link = val(o, "baslik"), val(o, "metin"), val(o, "gonderi_linki")
    tur = "gönderi" if baslik is not None else "yorum"
    out = [f"- [{onek}{tarih(o['created_at'])} UTC · r/{o['subreddit']} · {tur}]"]
    if baslik:
        out.append(f"  Başlık: {kisalt(mask(baslik, say), 300)}")
    if metin:
        out.append("  " + kisalt(mask(metin, say), max_len).replace("\n", "\n  "))
    elif val(o, "durum") in ("kaldirildi", "silindi"):
        out.append(f"  [{'kaldırıldı' if o['durum'] == 'kaldirildi' else 'silindi'}]")
    if link:
        out.append(f"  → {mask(link, say)}")
    return "\n".join(out)


def card_text(no: str, c: dict, say: Counter) -> str:
    """HTML kartla aynı içerik, düz metin (LLM etiketçi için)."""
    subs = ", ".join(f"r/{k} ({v})" for k, v in c.get("subreddit", {}).items()) or "—"
    out = [f"===== KART {no} =====",
           f"Özet: gönderi {c['gonderi']} · yorum {c['yorum']} · ilk görülme {tarih(c['ilk'])[:10] if 'ilk' in c else '—'}"
           f" · son görülme {tarih(c['son'])[:10] if 'son' in c else '—'} · etkin gün {c.get('etkin_gun', 0)}"
           f" · yanıt verdiği hesap {c['yanit_verdigi']} · ona yanıt veren hesap {c['yanit_alan']}",
           f"Subreddit: {subs}",
           "Saat × gün (UTC; saat(paylaşım sayısı), yalnız dolu saatler):"]
    for d in range(7):
        dolu = " ".join(f"{h:02d}({v})" for h, v in enumerate(c["saat"][d]) if v)
        out.append(f"  {GUNLER[d]}: {dolu or '—'}")
    out.append(f"İçerik ({len(c['oge'])} / {c.get('oge_toplam', 0)}, eskiden yeniye):")
    out += [oge_text(o, say, METIN_MAX) for o in c["oge"]] or ["  İçerik yok."]
    out.append("Dış linkler (kısa linkler hedefiyle):")
    out += [f"  {mask(l, say)}{f' ×{k}' if k > 1 else ''}" for l, k in c["linkler"]] or ["  Dış link yok."]
    out.append("Bağlam: aynı metni / linki paylaşan diğer hesaplar (en çok 3 örnek):")
    out += [oge_text(b, say, BAGLAM_METIN_MAX, f"Hesap {h} · {sira(b)} · {mask(b['neden'], say)} · ")
            for h, b in zip("ABC", c["baglam"])] or ["  Yok."]
    out.append(f"===== KART {no} SONU =====")
    return "\n".join(out)


def kilavuz_metni(path: Path) -> str:
    """Kılavuz; repo içi linkler düz metne (LLM paketinde proje belgelerine yol vermesin)."""
    s = re.sub(r"(\*\*Sürüm [^*]+\*\*) · Plan:[^\n]*", r"\1", path.read_text(encoding="utf-8"))
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)


def paketler(root: Path, metamask: Path, eslesme: Path, prompt: Path, kilavuz: Path, out: Path) -> dict:
    """deneme.txt (deneme kartları) + ana_01.txt … (PAKET_BOYUTU'luk); her paket kendi başına: prompt + kılavuz + kartlar."""
    con, df, _ = yeniden_cek(root, metamask, eslesme)
    cards = card_data(con, list(df.author_id))
    by_no = dict(zip(df.kart_no, df.author_id))
    ana = sorted(df.kart_no)
    gruplar = [("deneme", sorted(df.kart_no[df.deneme]))] + [
        (f"ana_{i // PAKET_BOYUTU + 1:02d}", ana[i:i + PAKET_BOYUTU]) for i in range(0, len(ana), PAKET_BOYUTU)]
    p, k = prompt.read_text(encoding="utf-8"), kilavuz_metni(kilavuz)
    out.mkdir(parents=True, exist_ok=True)
    say, info = Counter(), {}
    for ad, nolar in gruplar:
        govde = "\n\n".join(card_text(no, cards[by_no[no]], say) for no in nolar)
        doc = (p.replace("{KART_SAYISI}", str(len(nolar))).replace("{KART_LISTESI}", ", ".join(nolar))
               + "\n\n# KILAVUZ\n\n" + k + f"\n\n# KARTLAR ({len(nolar)} kart)\n\n" + govde + "\n")
        if KIMLIK.search(doc):
            raise SystemExit(f"{ad}: takma kimlik (r_…) kaldı — yazılmadı")
        (out / f"{ad}.txt").write_text(doc, encoding="utf-8")
        info[ad] = {"kart": len(nolar), "karakter": len(doc)}
    return {"paket": info, "maskeleme": dict(say)}


def llm_oku(dosyalar: list[Path], beklenen: list[str]) -> tuple[pd.DataFrame, dict]:
    """LLM cevapları (CSV; ``` çitleri ve boş satırlar atlanır) → kart_no, etiket, guven, not + denetim."""
    import csv
    import io
    rows = []
    for f in dosyalar:
        satir = [l for l in f.read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.strip().startswith("```")]
        for r in csv.DictReader(io.StringIO("\n".join(satir))):
            fazla = r.pop(None, None)  # tırnaksız virgüllü not: fazla alanlar son sütun olan nota ait
            if fazla:
                r["not"] = ",".join([r.get("not") or "", *fazla])
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            rows.append({"kart_no": r.get("kart_no", "").upper(), "etiket": r.get("etiket", "").lower(),
                         "guven": r.get("guven", ""), "not": r.get("not", ""), "dosya": f.name})
    df = pd.DataFrame(rows, columns=["kart_no", "etiket", "guven", "not", "dosya"])
    sorun = {"eksik": sorted(set(beklenen) - set(df.kart_no)), "fazla": sorted(set(df.kart_no) - set(beklenen)),
             "tekrar": sorted(df.kart_no[df.kart_no.duplicated()].unique()),
             "gecersiz_etiket": sorted(df.kart_no[~df.etiket.isin(ETIKETLER)]),
             "gecersiz_guven": sorted(df.kart_no[~df.guven.isin(GUVEN)])}
    df = df[df.kart_no.isin(beklenen)].drop_duplicates("kart_no").sort_values("kart_no").reset_index(drop=True)
    return df, sorun


# ── Bölüm B: uyum ──────────────────────────────────────────────────────────────────────────────────────────
def kappa(a: list, b: list) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=str.strip).copy()
    df["kart_no"] = df["kart_no"].astype(str).str.strip()
    df["etiket"] = df["etiket"].fillna("").astype(str).str.strip().str.lower()
    df["guven"] = df["guven"].fillna("").astype(str).str.strip()
    return df


def uyum(s1: pd.DataFrame, s2: pd.DataFrame, kartlar: list | None = None) -> dict:
    s1, s2 = clean(s1), clean(s2)
    if kartlar is not None:
        s1, s2 = s1[s1.kart_no.isin(kartlar)], s2[s2.kart_no.isin(kartlar)]
    m = s1.merge(s2, on="kart_no", suffixes=("_1", "_2"))
    gecersiz = {f"etiketci_{i}": sorted(m.kart_no[~m[f"etiket_{i}"].isin(ETIKETLER) & (m[f"etiket_{i}"] != "")]) for i in (1, 2)}
    eksik = {f"etiketci_{i}": int((m[f"etiket_{i}"] == "").sum()) for i in (1, 2)}
    t = m[m.etiket_1.isin(ETIKETLER) & m.etiket_2.isin(ETIKETLER)]
    ikili = lambda s: s.map(lambda x: "supheli" if x in SUPHELI else "degil")
    t2 = t[(t.etiket_1 != "karar_yok") & (t.etiket_2 != "karar_yok")]
    return {
        "kart": len(m), "iki_etiketli": len(t), "eksik": eksik, "gecersiz_etiket": gecersiz,
        "kappa_5_sinif": round(kappa(list(t.etiket_1), list(t.etiket_2)), 3),
        "kappa_ikili": round(kappa(list(ikili(t2.etiket_1)), list(ikili(t2.etiket_2))), 3),
        "ikili_kart": len(t2), "uyum_orani": round(float((t.etiket_1 == t.etiket_2).mean()), 3) if len(t) else None,
        "karisiklik": {a: {b: int(((t.etiket_1 == a) & (t.etiket_2 == b)).sum()) for b in ETIKETLER} for a in ETIKETLER},
        "dagilim": {f"etiketci_{i}": dict(Counter(t[f"etiket_{i}"])) for i in (1, 2)},
        "anlasmazlik": sorted(t.kart_no[t.etiket_1 != t.etiket_2]),
    }


def fleiss(satirlar: list[list[str]]) -> float:
    """Fleiss kappa; her satır bir kartın etiketleri (hepsinde aynı sayıda etiketçi)."""
    if not satirlar:
        return float("nan")
    n, N = len(satirlar[0]), len(satirlar)
    sayim = [Counter(s) for s in satirlar]
    pbar = sum((sum(v * v for v in c.values()) - n) / (n * (n - 1)) for c in sayim) / N
    pj = Counter()
    for c in sayim:
        pj.update(c)
    pe = sum((v / (N * n)) ** 2 for v in pj.values())
    return float("nan") if pe == 1 else (pbar - pe) / (1 - pe)


def coklu(cevaplar: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Çok etiketçi (model adı → llm_oku tablosu): oylar + çoğunluk (yarıdan fazla oy) + Fleiss / çift kappa."""
    ad = list(cevaplar)
    o = None
    for m in ad:
        t = clean(cevaplar[m])[["kart_no", "etiket", "guven", "not"]].rename(
            columns={"etiket": f"etiket_{m}", "guven": f"guven_{m}", "not": f"not_{m}"})
        o = t if o is None else o.merge(t, on="kart_no", how="outer")
    o = o.sort_values("kart_no").reset_index(drop=True)
    et = o[[f"etiket_{m}" for m in ad]].fillna("")
    sayim = et.apply(lambda r: Counter(r).most_common(1)[0], axis=1)
    o["oy"] = [c for _, c in sayim]
    o["cogunluk"] = [e if c > len(ad) / 2 and e in ETIKETLER else "" for e, c in sayim]
    tam = et[et.isin(ETIKETLER).all(axis=1)].values.tolist()
    ikili_s = [["supheli" if e in SUPHELI else "degil" for e in s] for s in tam if "karar_yok" not in s]
    cift = {f"{a}_{b}": {k: v for k, v in uyum(cevaplar[a], cevaplar[b]).items() if k in ("kappa_ikili", "kappa_5_sinif", "uyum_orani")}
            for i, a in enumerate(ad) for b in ad[i + 1:]}
    return o, {
        "model": ad, "kart": len(o), "tam_etiketli": len(tam),
        "fleiss_5_sinif": round(fleiss(tam), 3), "fleiss_ikili": round(fleiss(ikili_s), 3), "ikili_kart": len(ikili_s),
        "cift": cift, "dagilim": {m: dict(Counter(et[f"etiket_{m}"])) for m in ad},
        "oy_dagilimi": dict(Counter(o.oy.astype(str))), "cogunluk_dagilimi": dict(Counter(o.cogunluk[o.cogunluk != ""])),
        "cogunluksuz": sorted(o.kart_no[o.cogunluk == ""]),
    }


# ── Bölüm C: son etiket ────────────────────────────────────────────────────────────────────────────────────
def wilson(k: float, n: float, z: float = 1.96) -> list:
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def son(eslesme: pd.DataFrame, oylar: pd.DataFrame, uzlasma: pd.DataFrame, zayif: pd.DataFrame,
        kilavuz: str) -> tuple[pd.DataFrame, dict]:
    """oylar: coklu() tablosu; son etiket = çoğunluk, yoksa uzlaşma sayfasındaki son_etiket."""
    oylar = oylar.fillna("").astype({"oy": int})
    n_model = sum(c.startswith("etiket_") for c in oylar.columns)
    m = eslesme.merge(oylar, on="kart_no")
    uz = uzlasma.rename(columns=str.strip).reindex(columns=["kart_no", "son_etiket"]).fillna("").astype(str)
    m = m.merge(uz, on="kart_no", how="left")
    m["son_etiket"] = m.cogunluk.where(m.cogunluk != "", m.son_etiket.fillna("")).str.strip()
    eksik = sorted(m.kart_no[~m.son_etiket.isin(ETIKETLER)])
    if eksik:
        raise SystemExit(f"{len(eksik)} kartta son etiket yok veya geçersiz (uzlaşma sayfasını tamamla): {eksik[:20]}")
    m["kilavuz_surumu"] = kilavuz
    m = m.merge(zayif[["author_id", *SINYAL_AD, "skor", "supheli"]], on="author_id", how="left")

    d = m[m.son_etiket != "karar_yok"].assign(y=lambda x: x.son_etiket.isin(SUPHELI))
    def prec(mask):
        g = d[mask]
        w = g.agirlik.sum()
        return {"kart": len(g), "precision_agirlikli": round(float((g.agirlik * g.y).sum() / w), 3) if w else None,
                "precision_ham": round(float(g.y.mean()), 3) if len(g) else None, "aralik_ham": wilson(g.y.sum(), len(g))}
    sonuc = {"kart": len(m), "karar_yok": int((m.son_etiket == "karar_yok").sum()),
             "dagilim": dict(Counter(m.son_etiket)),
             "precision": {**{ad: prec(d[s]) for s, ad in SINYAL_AD.items()}, "supheli_kurali": prec(d.supheli)},
             "tam_uyum": {"kart": int((m.oy == n_model).sum()),
                          "supheli_kurali": prec(d.supheli & (d.oy == n_model))},  # bütün modellerin aynı etiketi verdiği kartlar
             "iyimserlik_notu": "kartta bağlam (aynı metin / link paylaşan hesaplar) gösterildi → kopya ve koord precision'ı iyimser olabilir"}
    r = d[d.katman == "R"]
    sonuc["rastgele"] = {"kart": len(r), "supheli": int(r.y.sum()), "prevalans": round(float(r.y.mean()), 3) if len(r) else None,
                         "aralik": wilson(r.y.sum(), len(r)), "kacirilan_not": "R'deki şüpheliler skoru 0 olan hesaplar: sinyallerin kaçırdıkları"}
    cols = ["kart_no", "author_id", *[c for c in oylar.columns if c.startswith(("etiket_", "guven_"))], "oy", "cogunluk",
            "son_etiket", "katman", "alt_katman", "agirlik", "kilavuz_surumu"]
    return m[cols], sonuc


# ── CLI ────────────────────────────────────────────────────────────────────────────────────────────────────
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="komut", required=True)
    a = sp.add_parser("orneklem")
    a.add_argument("islenmis", type=Path)
    a.add_argument("--metamask", type=Path, required=True)
    a.add_argument("--veri", type=Path, required=True)
    a.add_argument("--kart", type=Path, required=True)
    k = sp.add_parser("kartlar")
    k.add_argument("islenmis", type=Path)
    k.add_argument("--metamask", type=Path, required=True)
    k.add_argument("--veri", type=Path, required=True, help="eslesme.parquet ve kontrol.json klasörü")
    k.add_argument("--kart", type=Path, required=True)
    k.add_argument("--neden", required=True)
    pk = sp.add_parser("paketler", help="LLM etiketçi için düz metin paketler")
    pk.add_argument("islenmis", type=Path)
    pk.add_argument("--metamask", type=Path, required=True)
    pk.add_argument("--veri", type=Path, required=True, help="eslesme.parquet klasörü")
    pk.add_argument("--out", type=Path, required=True)
    pk.add_argument("--prompt", type=Path, default=Path(__file__).resolve().parents[1] / "docs" / "llm-etiketci-prompt.md")
    pk.add_argument("--kilavuz", type=Path, default=Path(__file__).resolve().parents[1] / "docs" / "etiketleme-kilavuzu.md")
    b = sp.add_parser("uyum")
    b.add_argument("s1", type=Path)
    b.add_argument("s2", type=Path)
    b.add_argument("--deneme", type=Path, help="kart_listesi.json: yalnız deneme kartları")
    ck = sp.add_parser("coklu", help="çok etiketçi: oylar + Fleiss kappa")
    ck.add_argument("cevap", nargs="+", help="model=llm_<model>_ana.csv")
    ck.add_argument("--out", type=Path, required=True)
    c = sp.add_parser("son")
    for n in ("eslesme", "oylar", "uzlasma", "zayif"):
        c.add_argument(n, type=Path)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--kilavuz", default="0.2")
    x = ap.parse_args()

    if x.komut == "orneklem":
        info = orneklem(x.islenmis, x.metamask, x.veri, x.kart)
        print(json.dumps(info, ensure_ascii=False, indent=1))
    elif x.komut == "kartlar":
        info = kartlari_yenile(x.islenmis, x.metamask, x.veri / "eslesme.parquet", x.veri / "kontrol.json", x.kart, x.neden)
        print(json.dumps(info, ensure_ascii=False, indent=1))
    elif x.komut == "paketler":
        info = paketler(x.islenmis, x.metamask, x.veri / "eslesme.parquet", x.prompt, x.kilavuz, x.out)
        print(json.dumps(info, ensure_ascii=False, indent=1))
    elif x.komut == "uyum":
        kartlar = json.loads(x.deneme.read_text(encoding="utf-8"))["deneme"] if x.deneme else None
        print(json.dumps(uyum(pd.read_csv(x.s1, dtype=str), pd.read_csv(x.s2, dtype=str), kartlar), ensure_ascii=False, indent=1))
    elif x.komut == "coklu":
        o, info = coklu({k: pd.read_csv(v, dtype=str) for k, v in (a.split("=", 1) for a in x.cevap)})
        x.out.mkdir(parents=True, exist_ok=True)
        o.to_csv(x.out / "llm_ana_oylar.csv", index=False)
        print(json.dumps(info, ensure_ascii=False, indent=1))
    else:
        df, sonuc = son(read_parquet(x.eslesme), pd.read_csv(x.oylar, dtype=str), pd.read_csv(x.uzlasma, dtype=str),
                        read_parquet(x.zayif), x.kilavuz)
        x.out.mkdir(parents=True, exist_ok=True)
        write_parquet(df, x.out / "etiket.parquet")
        (x.out / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(sonuc, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
