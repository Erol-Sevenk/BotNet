"""data/raw altındaki dosyalar için MANIFEST.csv üretir veya doğrular.

Kullanım:
    python src/manifest.py update   # yeni/değişen dosyaları ekle
    python src/manifest.py verify   # yerel dosyaları manifest ile karşılaştır
"""
import csv
import hashlib
import sys
from datetime import date
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
MANIFEST = RAW / "MANIFEST.csv"
FIELDS = ["path", "bytes", "sha256", "source", "downloaded"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_files():
    for p in sorted(RAW.rglob("*")):
        if p.is_file() and p.name not in {"MANIFEST.csv", ".gitkeep"}:
            yield p.relative_to(RAW).as_posix(), p


def load() -> dict:
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(newline="", encoding="utf-8") as f:
        return {row["path"]: row for row in csv.DictReader(f)}


def update():
    rows = load()
    for rel, p in raw_files():
        size = p.stat().st_size
        old = rows.get(rel)
        if old and int(old["bytes"]) == size:
            continue
        rows[rel] = {
            "path": rel,
            "bytes": size,
            "sha256": sha256(p),
            "source": old["source"] if old else "",
            "downloaded": date.today().isoformat(),
        }
        print(f"+ {rel}")
    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))


def verify() -> int:
    rows = load()
    local = dict(raw_files())
    bad = 0
    for rel, row in rows.items():
        p = local.get(rel)
        if p is None:
            print(f"EKSIK   {rel}")
            bad += 1
        elif sha256(p) != row["sha256"]:
            print(f"FARKLI  {rel}")
            bad += 1
    for rel in local.keys() - rows.keys():
        print(f"KAYITSIZ {rel}")
    print("OK" if not bad else f"{bad} sorun")
    return 1 if bad else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "update":
        update()
    elif cmd == "verify":
        sys.exit(verify())
    else:
        print(__doc__)
        sys.exit(2)
