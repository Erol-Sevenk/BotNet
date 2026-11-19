"""Cresci-2017 Parquet → temiz katman (plan: docs/plans/2026-11-19-cresci-temizlik.md).

Amaç: TwiBot-22'de eğitilen modeli Cresci'de yeniden eğitmeden test edebilmek (karar 10).
Girdi : <İŞLENMİŞ>/cresci17/ (dokunulmaz) + <İŞLENMİŞ>/twibot22_temiz, twibot20_temiz (yalnız user.parquet id'leri)
Çıktı : <çıktı>/cresci17_temiz/
          user.parquet           TwiBot temizlik kuralları (metin kırpma, '' / 'None' / 'null' → NULL,
                                 2006 öncesi created_at → NULL + tarih_gecersiz); crawled_at ve updated YOK
          user_features.parquet  TwiBot'taki 11 özellik, aynı formül (twibot_clean.features)
          label.parquet          id, label, grup, test_set_1, test_set_2, twibot22_ortak, twibot20_ortak, dis_test
          kontrol.json           temizlik sayıları, ortak özellik kümesi (ana / kısayol riskli, grup başına doluluk),
                                 dış test sayıları, kısayol tablosu (derinlik 3 karar ağacı)
        Tweet, kenar ve CrowdFlower tabloları kopyalanmaz (dış test yalnız profil özellikleriyle; gerekirse cresci17/).
Önce <çıktı>.tmp'ye yazar, bitince adını değiştirir; hedef varsa atlar. Ekrana yalnız sayılar basılır.

Kullanım: python src/cresci_clean.py <İŞLENMİŞ klasörü> [<çıktı klasörü>]   (çıktı varsayılanı: İŞLENMİŞ)
"""
import json
import shutil
import sys
from pathlib import Path

import duckdb

from twibot_clean import features, one, q, users

SKIP = ("crawled_at", "updated")  # etiketi tek başına veriyor (EDA §4); temiz katmana girmez
GENUINE = "genuine_accounts"
GROUPS = [GENUINE, "social_spambots_1", "social_spambots_2", "social_spambots_3", "traditional_spambots_1",
          "traditional_spambots_2", "traditional_spambots_3", "traditional_spambots_4", "fake_followers"]
# özellik → dayandığı user.parquet sütunları (doluluk kaynak sütunda ölçülür: varsayilan_resim gibi
# coalesce'li özellikler boş kaynakta sessizce 'false' olur)
ANA = {
    "followers_count": ["followers_count"], "following_count": ["following_count"],
    "tweet_count": ["tweet_count"], "listed_count": ["listed_count"],
    "takipci_takip_orani": ["followers_count", "following_count"], "takip_siniri": ["following_count"],
    "varsayilan_resim": ["profile_image_url"], "kullanici_adi_uzunluk": ["username"],
    "kullanici_adi_rakam_orani": ["username"], "ad_uzunluk": ["name"],
}
RISKLI = {  # grubun toplandığı dönemi ya da toplama biçimini taşıyor (EDA §1, §2) → sonuçları ayrı raporlanır
    "hesap_yasi_gun": ["created_at"], "acilis_yili": ["created_at"],
    "aciklama_var": ["description"], "konum_var": ["location"], "link_var": ["url"],
}
MIN_DOLULUK = 90.0  # ana listedeki özelliğin her grupta kaynak sütun doluluğu (%)


def overlap_labels(con, src: Path, root: Path, out: Path, report: dict) -> None:
    for ds in ("twibot22", "twibot20"):
        p = root / f"{ds}_temiz" / "user.parquet"
        if not p.is_file():
            raise SystemExit(f"{p} yok: ortak hesaplar çıkarılamaz")
        con.execute(f"CREATE OR REPLACE TEMP VIEW {ds}_id AS SELECT id FROM read_parquet({q(p)})")
    con.execute(f"""COPY (
        SELECT l.*, t22.id IS NOT NULL AS twibot22_ortak, t20.id IS NOT NULL AS twibot20_ortak,
               t22.id IS NULL AND t20.id IS NULL AS dis_test
        FROM read_parquet({q(src / 'label.parquet')}) l
        LEFT JOIN twibot22_id t22 USING (id) LEFT JOIN twibot20_id t20 USING (id)
    ) TO {q(out / 'label.parquet')} (FORMAT parquet)""")
    lab = f"read_parquet({q(out / 'label.parquet')})"
    n, o22, o20, both, test = con.execute(f"""SELECT count(*), count(*) FILTER (twibot22_ortak),
        count(*) FILTER (twibot20_ortak), count(*) FILTER (twibot22_ortak AND twibot20_ortak),
        count(*) FILTER (dis_test) FROM {lab}""").fetchall()[0]
    per_group = con.execute(f"""SELECT grup, count(*), count(*) FILTER (NOT dis_test) FROM {lab}
                                GROUP BY 1 ORDER BY list_position({GROUPS}, grup)""").fetchall()
    report["dis_test"] = {"hesap": n, "twibot22_ortak": o22, "twibot20_ortak": o20, "ikisinde_de": both,
                          "cikarilan": n - test, "dis_test": test,
                          "grup": {g: {"hesap": a, "cikarilan": b} for g, a, b in per_group}}
    print(f"label.parquet: {n:,} hesap · TwiBot-22 ortak {o22} · TwiBot-20 ortak {o20} · ikisinde de {both} · "
          f"çıkarılan {n - test} · dış test {test:,}", flush=True)


def feature_sets(con, out: Path, report: dict) -> tuple[list, list]:
    cols = sorted({c for s in (ANA, RISKLI) for cs in s.values() for c in cs})
    have = {d[0] for d in con.execute(f"SELECT * FROM read_parquet({q(out / 'user.parquet')}) LIMIT 0").description}
    # tamamen boş olduğu için temizlikte atılan sütun: doluluk 0
    sel = ", ".join(f'round(100 * count(u."{c}") / count(*), 1)::DOUBLE' if c in have else "0::DOUBLE" for c in cols)
    rows = con.execute(f"""SELECT l.grup, {sel} FROM read_parquet({q(out / 'user.parquet')}) u
                           JOIN read_parquet({q(out / 'label.parquet')}) l USING (id) GROUP BY 1""").fetchall()
    fill = {r[0]: dict(zip(cols, r[1:])) for r in rows}
    ana, dusen = [], {}
    for f, src_cols in ANA.items():
        low = {g: fill[g][c] for g in GROUPS for c in src_cols if fill[g][c] < MIN_DOLULUK}
        if low:
            dusen[f] = low
        else:
            ana.append(f)
    riskli = list(RISKLI) + list(dusen)
    report["ozellik_kumesi"] = {
        "ana": ana, "kisayol_riskli": riskli, "ana_listeden_dusen": dusen, "min_doluluk_yuzde": MIN_DOLULUK,
        "kaynak_sutun": {**ANA, **RISKLI},
        "doluluk_yuzde": {g: fill[g] for g in GROUPS},
        "not": "favourites_count TwiBot-22'de yok → TwiBot'ta eğitilen model kullanamaz; yalnız Cresci içi literatür "
               "karşılaştırmasında ile/olmadan iki sürüm (sözlük §8.5)",
    }
    print(f"ortak özellik: ana {len(ana)} {ana} · kısayol riskli {riskli} · düşen {list(dusen)}", flush=True)
    return ana, riskli


def shortcut_table(con, out: Path, ana: list, riskli: list, report: dict) -> None:
    """Derinlik 3 karar ağacı, 5 katlı tabakalı ÇD, dengeli doğruluk (EDA §4 ile aynı ayar)."""
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.tree import DecisionTreeClassifier

    raw = [f for f in ana + riskli if f in ("followers_count", "following_count", "tweet_count", "listed_count")]
    feat = [f for f in ana + riskli if f not in raw]
    df = con.execute(f"""SELECT l.grup, l.label, {', '.join(f'u.{c}' for c in raw)}, {', '.join(f'f.{c}' for c in feat)}
                         FROM read_parquet({q(out / 'label.parquet')}) l
                         JOIN read_parquet({q(out / 'user.parquet')}) u USING (id)
                         JOIN read_parquet({q(out / 'user_features.parquet')}) f USING (id)
                         WHERE l.dis_test""").df()
    sets = {"ana": ana, "ana_ve_riskli": ana + riskli}
    cv = StratifiedKFold(5, shuffle=True, random_state=0)
    table = {}
    for task, bots in {"tum_botlar": GROUPS[1:], **{g: [g] for g in GROUPS[1:]}}.items():
        d = df[df.grup.isin([GENUINE, *bots])]
        y = (d.label == "bot").astype(int)
        table[task] = {}
        for name, cs in sets.items():
            tree = DecisionTreeClassifier(max_depth=3, class_weight="balanced", random_state=0)
            s = cross_val_score(tree, d[cs].astype(float).fillna(-1), y, cv=cv, scoring="balanced_accuracy")
            table[task][name] = round(float(s.mean()), 3)
    report["kisayol_derinlik3_dengeli"] = {"kume": "dis_test hesapları", **table}
    print("kısayol (derinlik 3, dengeli doğruluk; ana / ana+riskli):", flush=True)
    for task, r in table.items():
        print(f"   {task}: {r['ana']:.3f} / {r['ana_ve_riskli']:.3f}", flush=True)


def clean(root: Path, out: Path) -> None:
    src = root / "cresci17"
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    report = {"kaynak": "cresci17", "alinmayan_sutunlar": list(SKIP)}
    users(con, src, tmp, report, skip=SKIP)
    features(con, tmp, report)
    report["ozellik"].pop("takip_4900_5100_histogram", None)  # 14 bin hesapta anlamsız; band TwiBot'tan
    overlap_labels(con, src, root, tmp, report)
    ana, riskli = feature_sets(con, tmp, report)
    shortcut_table(con, tmp, ana, riskli, report)
    con.close()
    (tmp / "kontrol.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.rename(out)
    print("Bitti →", out, flush=True)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) == 3 else root) / "cresci17_temiz"
    if not (root / "cresci17" / "user.parquet").is_file():
        print(f"{root / 'cresci17'} yok")
        return 1
    if out.exists():
        print(f"{out} zaten var, atlandı (yeniden yazmak için önce sil)")
        return 0
    clean(root, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
