"""MetaMask eth-phishing-detect kara/beyaz liste: ortak yükleme ve alan adı eşleştirme (Reddit, MetaMask tehdit planı)."""
import hashlib
import json
from pathlib import Path

METAMASK_COMMIT = "6284ea803e34b7f0b56aeac11fdf1d41a5165567"  # 2026-12-03; önceki 86642e9 (Aralık başı yenilemesi)
METAMASK_SHA256 = "be6e6744363efaeccedcc84725e10f1a2442bb624a037ea6f1f40afcb1fd7caa"
METAMASK_URL = f"https://raw.githubusercontent.com/MetaMask/eth-phishing-detect/{METAMASK_COMMIT}/src/config.json"


def yukle(con, path: Path) -> dict:
    """config.json'ı okur, SHA-256 kontrol eder; mm_black(dom), mm_white(dom) tablolarını oluşturur."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != METAMASK_SHA256:
        raise SystemExit(f"MetaMask config.json SHA-256 farklı ({digest[:12]}…); beklenen commit {METAMASK_COMMIT[:7]}")
    cfg = json.loads(raw)
    con.execute("CREATE TABLE mm_black AS SELECT DISTINCT lower(unnest(?::VARCHAR[])) AS dom", [cfg["blacklist"]])
    con.execute("CREATE TABLE mm_white AS SELECT DISTINCT lower(unnest(?::VARCHAR[])) AS dom", [cfg["whitelist"]])
    return {"commit": METAMASK_COMMIT, "sha256": digest, "kara_liste": len(cfg["blacklist"]),
            "beyaz_liste": len(cfg["whitelist"])}


def zararli_alan_adlari(con, kaynak_sql: str, hedef: str = "zararli_dom") -> None:
    """kaynak_sql: `d` döndüren SELECT. <hedef>(d, eslesen): d ya da üst alan adı (en az iki etiket) kara listede
    VE hiçbiri beyaz listede değil; eslesen = kara listede eşleşen en uzun girdi."""
    con.execute(f"""CREATE TABLE {hedef} AS
        WITH kaynak AS (SELECT DISTINCT d FROM ({kaynak_sql})),
        ld AS (
            -- alan adı ve üst alan adları: a.b.c.com → a.b.c.com, b.c.com, c.com
            SELECT DISTINCT d, unnest([array_to_string(list_slice(p, i, len(p)), '.') FOR i IN range(1, len(p))]) AS ust
            FROM (SELECT DISTINCT d, string_split(d, '.') AS p FROM kaynak WHERE d LIKE '%.%'))
        SELECT d, arg_max(ust, len(ust)) AS eslesen FROM ld
        WHERE ust IN (SELECT dom FROM mm_black)
          AND d NOT IN (SELECT d FROM ld WHERE ust IN (SELECT dom FROM mm_white))
        GROUP BY d""")
