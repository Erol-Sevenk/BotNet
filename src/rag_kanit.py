"""RAG kanıt tabloları: Reddit küme tehdidi + TwiBot-22 küme kartı + (ayrı) değerlendirme tablosu (plan: docs/plans/2026-12-11-rag.md, adım 1-2).

Girdi: veri kökü (`02_Veri`; İŞLENMİŞ/, GRAF_CIKTI/, GRAF_CIKTI_kasim/ altında). Saf DuckDB, CPU. Yalnız okur; yazdığı yer `--out`.

Çıktılar:
1. kume_tehdit_reddit.parquet — kume_karti_reddit'teki kümeler (178; Kasım koşusu, GRAF_CIKTI_kasim).
   cluster_id, n_hesap (graf_skorlari'ndan tam küme boyutu), kara_link (kümenin hesaplarının paylaştığı, MetaMask'la eşleşen tekil link),
   kara_hesap (en az bir kara listeli link paylaşan hesap), kara_hesap_orani = kara_hesap / n_hesap,
   riskli_alan_adlari = JSON dizgisi (VARCHAR): en çok 5 öğe [{"alan_adi", "link", "hesap"}], hesap sayısına göre azalan; yoksa "[]".
   Kara liste = tehdit/metamask_url.parquet (platform 'reddit'; kısa linkler hedef alan adıyla eşleşmiş). Reddit'te dış link (NOT reddit_ici).
2. kume_karti_t22.parquet — TwiBot-22 koordinasyon kümeleri (>= 5 hesap). ETİKETSİZ: etiket, split, bot skoru, ham metin, kullanıcı adı yok.
   cluster_id, n_hesap, n_hesap_ozellikli (içerik özelliği olan üye),
   ic_kenar, yogunluk = ic_kenar / C(n,2): küme içi yönsüz koordinasyon kenarı = çift için co_url ya da es_zamanli ağırlığı >= 2
     (Erol'un koordinasyon grafı; es_zamanli co_url'nin alt kümesi, birleşim = co_url >= 2); es_zamanli_kenar = bunlardan es_zamanli >= 2 olanlar,
   etkilesim_kenar, karsilikli_orani: küme içi yönlü etkileşim çiftleri (mention/retweet/reply/quote, kenar_t22_etkilesim; tip birleştirilir);
     karsilikli_orani = karşı yönü de olan çiftlerin payı (yönsüz koordinasyon grafında karşılıklılık tanımsız; kenar yoksa NULL),
   ort_<c> ve med_<c>: hesap_icerik_ozellik_t22 sütunlarının küme ortalaması / medyanı (saat profili h00..h23 yalnız ort_),
   alan_adi_ilk5 ("alan(hesap)|..." — kümede en çok hesabın paylaştığı 5 alan adı; iç link, kısaltıcı ve retweet hariç),
   kara_link, kara_hesap, kara_hesap_orani (MetaMask platform 'twibot22'; ⚠️ TwiBot'ta sinyal yok, veri sözlüğü §11; kısa linkler açılmadı → alt sınır).
3. kume_degerlendirme_t22.parquet — LLM'e GİTMEZ. cluster_id, n_val_test_etiketli, val_test_bot_orani, n_train_etiketli, train_bot_orani.

Kullanım:
    python src/rag_kanit.py <02_Veri> --out <klasör>
"""
import argparse
import re
import sys
import time
import unicodedata
from pathlib import Path

import duckdb

from twibot_tweets import q

MIN_HESAP = 5
YASAK = re.compile(r"label|split|bot|etiket|zayif|is_bot|text|metin_ham|username|description", re.I)  # kartlarda sütun adı olarak olmaz
YASAK_ISTISNA = {"metin_uzunluk_ort", "ort_metin_uzunluk_ort", "med_metin_uzunluk_ort", "tekil_metin_orani",
                 "ort_tekil_metin_orani", "med_tekil_metin_orani"}  # sayısal içerik özeti: ham metin değil


def bul(root: Path, ad: str) -> Path:
    nfc = lambda s: unicodedata.normalize("NFC", s)
    return next(p for p in root.iterdir() if nfc(p.name) == nfc(ad))


def reddit(con, isl: Path, kasim: Path) -> None:
    pq = lambda p: f"read_parquet({q(p)})"
    con.execute(f"""CREATE TABLE r_kume AS SELECT cluster_id, n_hesap AS n_kart FROM {pq(kasim / 'kume_karti_reddit.parquet')}""")
    con.execute(f"""CREATE TABLE r_uye AS SELECT actor_id, cluster_id FROM {pq(kasim / 'graf_skorlari_reddit.parquet')}
                    WHERE cluster_id IN (SELECT cluster_id FROM r_kume)""")
    con.execute(f"""CREATE TABLE r_kara AS
        SELECT u.cluster_id, l.author_id, l.url_norm, m.domain
        FROM {pq(isl / 'reddit_temiz' / 'url.parquet')} l
        JOIN {pq(isl / 'tehdit' / 'metamask_url.parquet')} m ON m.platform = 'reddit' AND m.url_norm = l.url_norm
        JOIN r_uye u ON u.actor_id = l.author_id
        WHERE NOT l.reddit_ici""")
    con.execute("""CREATE TABLE r_alan AS
        SELECT cluster_id, to_json(list(struct_pack(alan_adi := domain, link := link, hesap := hesap) ORDER BY sira)) AS j FROM (
            SELECT *, row_number() OVER (PARTITION BY cluster_id ORDER BY hesap DESC, link DESC, domain) AS sira FROM (
                SELECT cluster_id, domain, count(DISTINCT url_norm) AS link, count(DISTINCT author_id) AS hesap
                FROM r_kara GROUP BY 1, 2)) WHERE sira <= 5 GROUP BY 1""")
    con.execute("""CREATE TABLE kume_tehdit_reddit AS
        SELECT k.cluster_id, count(DISTINCT u.actor_id)::BIGINT AS n_hesap,
               coalesce(any_value(t.kara_link), 0)::BIGINT AS kara_link, coalesce(any_value(t.kara_hesap), 0)::BIGINT AS kara_hesap,
               coalesce(any_value(t.kara_hesap), 0) / count(DISTINCT u.actor_id)::DOUBLE AS kara_hesap_orani,
               coalesce(any_value(a.j)::VARCHAR, '[]') AS riskli_alan_adlari
        FROM r_kume k JOIN r_uye u USING (cluster_id)
        LEFT JOIN (SELECT cluster_id, count(DISTINCT url_norm) AS kara_link, count(DISTINCT author_id) AS kara_hesap FROM r_kara GROUP BY 1) t USING (cluster_id)
        LEFT JOIN r_alan a USING (cluster_id)
        GROUP BY k.cluster_id ORDER BY k.cluster_id""")


def twibot(con, isl: Path, graf: Path) -> None:
    pq = lambda p: f"read_parquet({q(p)})"
    tw = isl / "twibot22_temiz"
    con.execute(f"""CREATE TABLE t_uye AS SELECT actor_id, cluster_id FROM {pq(graf / 'graf_skorlari_t22.parquet')}
                    WHERE cluster_id IN (SELECT cluster_id FROM {pq(graf / 'graf_skorlari_t22.parquet')}
                                         WHERE cluster_id IS NOT NULL GROUP BY 1 HAVING count(*) >= {MIN_HESAP})""")
    con.execute("CREATE TABLE t_boyut AS SELECT cluster_id, count(*)::BIGINT AS n_hesap FROM t_uye GROUP BY 1")

    # yapı: küme içi koordinasyon kenarı (çift başına bir kez) ve yönlü etkileşim
    con.execute(f"""CREATE TABLE t_cift AS
        SELECT source_id AS a, target_id AS b, bool_or(relation = 'es_zamanli') AS ez
        FROM read_parquet({q(tw / 'edge_turetilmis' / '*' / '*.parquet')}, hive_partitioning = true)
        WHERE weight >= 2 GROUP BY 1, 2""")
    con.execute("""CREATE TABLE t_yapi AS
        SELECT x.cluster_id, count(*)::BIGINT AS ic_kenar, count(*) FILTER (ez)::BIGINT AS es_zamanli_kenar
        FROM t_cift c JOIN t_uye x ON x.actor_id = c.a JOIN t_uye y ON y.actor_id = c.b AND y.cluster_id = x.cluster_id
        GROUP BY 1""")
    con.execute(f"""CREATE TABLE t_etk AS
        WITH d AS (SELECT DISTINCT e.src, e.dst, x.cluster_id FROM {pq(graf / 'kenar_t22_etkilesim.parquet')} e
                   JOIN t_uye x ON x.actor_id = e.src JOIN t_uye y ON y.actor_id = e.dst AND y.cluster_id = x.cluster_id WHERE e.src <> e.dst)
        SELECT cluster_id, count(*)::BIGINT AS etkilesim_kenar,
               count(*) FILTER (EXISTS (SELECT 1 FROM d r WHERE r.src = d.dst AND r.dst = d.src))::DOUBLE / count(*) AS karsilikli_orani
        FROM d GROUP BY 1""")

    # içerik özeti: ort/med (saat profili yalnız ort)
    kol = [r[0] for r in con.execute(f"SELECT column_name FROM (DESCRIBE SELECT * FROM {pq(graf / 'hesap_icerik_ozellik_t22.parquet')}) WHERE column_name <> 'author_id'").fetchall()]
    ifade = ", ".join(f"avg({c}) AS ort_{c}" + ("" if re.fullmatch(r"h\d\d", c) else f", median({c}) AS med_{c}") for c in kol)
    con.execute(f"""CREATE TABLE t_icerik AS
        SELECT x.cluster_id, count(*)::BIGINT AS n_hesap_ozellikli, {ifade}
        FROM t_uye x JOIN {pq(graf / 'hesap_icerik_ozellik_t22.parquet')} f ON f.author_id = x.actor_id GROUP BY 1""")

    # linkler (tek geçiş): kümenin üyelerinin tweet_url satırları
    con.execute(f"""CREATE TABLE t_link AS
        SELECT x.cluster_id, l.author_id::VARCHAR AS author_id, l.url_norm, l.domain, l.retweet, l.kisaltici
        FROM read_parquet({q(tw / 'tweet_url' / '*' / '*.parquet')}) l JOIN t_uye x ON x.actor_id = l.author_id::VARCHAR
        WHERE NOT l.ic_link""")
    con.execute("""CREATE TABLE t_alan AS
        SELECT cluster_id, string_agg(domain || '(' || hesap || ')', '|' ORDER BY hesap DESC, domain) AS alan_adi_ilk5 FROM (
            SELECT *, row_number() OVER (PARTITION BY cluster_id ORDER BY hesap DESC, domain) AS sira FROM (
                SELECT cluster_id, domain, count(DISTINCT author_id) AS hesap FROM t_link
                WHERE NOT retweet AND NOT kisaltici AND domain IS NOT NULL GROUP BY 1, 2)) WHERE sira <= 5 GROUP BY 1""")
    con.execute(f"""CREATE TABLE t_kara AS
        SELECT l.cluster_id, count(DISTINCT l.url_norm)::BIGINT AS kara_link, count(DISTINCT l.author_id)::BIGINT AS kara_hesap
        FROM t_link l JOIN {pq(isl / 'tehdit' / 'metamask_url.parquet')} m ON m.platform = 'twibot22' AND m.url_norm = l.url_norm GROUP BY 1""")

    con.execute("""CREATE TABLE kume_karti_t22 AS
        SELECT b.cluster_id, b.n_hesap, i.n_hesap_ozellikli,
               coalesce(y.ic_kenar, 0) AS ic_kenar, coalesce(y.es_zamanli_kenar, 0) AS es_zamanli_kenar,
               coalesce(y.ic_kenar, 0) / (b.n_hesap * (b.n_hesap - 1) / 2.0) AS yogunluk,
               coalesce(e.etkilesim_kenar, 0) AS etkilesim_kenar, e.karsilikli_orani,
               i.* EXCLUDE (cluster_id, n_hesap_ozellikli), a.alan_adi_ilk5,
               coalesce(k.kara_link, 0) AS kara_link, coalesce(k.kara_hesap, 0) AS kara_hesap,
               coalesce(k.kara_hesap, 0) / b.n_hesap::DOUBLE AS kara_hesap_orani
        FROM t_boyut b LEFT JOIN t_icerik i USING (cluster_id) LEFT JOIN t_yapi y USING (cluster_id) LEFT JOIN t_etk e USING (cluster_id)
        LEFT JOIN t_alan a USING (cluster_id) LEFT JOIN t_kara k USING (cluster_id) ORDER BY b.cluster_id""")

    con.execute(f"""CREATE TABLE kume_degerlendirme_t22 AS
        SELECT b.cluster_id,
               count(*) FILTER (l.split IN ('val', 'test') AND l.label IS NOT NULL)::BIGINT AS n_val_test_etiketli,
               avg((l.label = 'bot')::INT) FILTER (l.split IN ('val', 'test') AND l.label IS NOT NULL) AS val_test_bot_orani,
               count(*) FILTER (l.split = 'train' AND l.label IS NOT NULL)::BIGINT AS n_train_etiketli,
               avg((l.label = 'bot')::INT) FILTER (l.split = 'train' AND l.label IS NOT NULL) AS train_bot_orani
        FROM t_boyut b JOIN t_uye x USING (cluster_id) LEFT JOIN {pq(tw / 'label.parquet')} l ON l.id = x.actor_id
        GROUP BY 1 ORDER BY 1""")


def kontrol(con, graf: Path, kasim: Path) -> None:
    """Öz-kontrol: assert. Kartlarda yasak sütun yok, küme sayıları graf_skorlari ile tutarlı, kara_hesap <= n_hesap."""
    for tablo in ("kume_tehdit_reddit", "kume_karti_t22"):
        kol = [r[0] for r in con.execute(f"SELECT column_name FROM (DESCRIBE {tablo})").fetchall()]
        kotu = [c for c in kol if YASAK.search(c) and c not in YASAK_ISTISNA]
        assert not kotu, f"{tablo}: yasak sütun {kotu}"
    for tablo in ("kume_tehdit_reddit", "kume_karti_t22"):
        assert con.execute(f"SELECT count(*) FROM {tablo} WHERE kara_hesap > n_hesap OR kara_hesap_orani NOT BETWEEN 0 AND 1").fetchone()[0] == 0, tablo
    pq = lambda p: f"read_parquet({q(p)})"
    n_kart = con.execute(f"SELECT count(*) FROM {pq(kasim / 'kume_karti_reddit.parquet')}").fetchone()[0]
    assert con.execute("SELECT count(*) FROM kume_tehdit_reddit").fetchone()[0] == n_kart
    # tam küme boyutu = graf_skorlari sayımı = kart n_hesap
    fark = con.execute(f"""SELECT count(*) FROM kume_tehdit_reddit t JOIN {pq(kasim / 'kume_karti_reddit.parquet')} k USING (cluster_id)
                           WHERE t.n_hesap <> k.n_hesap""").fetchone()[0]
    assert fark == 0, f"{fark} Reddit kümesinde n_hesap kartla uyuşmuyor"
    n_t22 = con.execute(f"""SELECT count(*) FROM (SELECT cluster_id FROM {pq(graf / 'graf_skorlari_t22.parquet')}
                            WHERE cluster_id IS NOT NULL GROUP BY 1 HAVING count(*) >= {MIN_HESAP})""").fetchone()[0]
    for tablo in ("kume_karti_t22", "kume_degerlendirme_t22"):
        assert con.execute(f"SELECT count(*) FROM {tablo}").fetchone()[0] == n_t22, tablo
    assert con.execute("SELECT count(*) FROM kume_karti_t22 WHERE n_hesap < ? OR yogunluk > 1", [MIN_HESAP]).fetchone()[0] == 0
    # kart ve değerlendirme ayrı dosya; kartta değerlendirme sütunu yok
    assert not set(r[0] for r in con.execute("SELECT column_name FROM (DESCRIBE kume_karti_t22)").fetchall()) & {"val_test_bot_orani", "train_bot_orani"}


def uret(veri: Path, out: Path) -> dict:
    t0 = time.time()
    isl, graf, kasim = bul(veri, "İŞLENMİŞ"), bul(veri, "GRAF_CIKTI"), bul(veri, "GRAF_CIKTI_kasim")
    con = duckdb.connect()
    reddit(con, isl, kasim)
    twibot(con, isl, graf)
    kontrol(con, graf, kasim)
    out.mkdir(parents=True, exist_ok=True)
    for t in ("kume_tehdit_reddit", "kume_karti_t22", "kume_degerlendirme_t22"):
        tmp = out / f"{t}.parquet.tmp"
        con.execute(f"COPY {t} TO {q(tmp)} (FORMAT parquet)")
        tmp.replace(out / f"{t}.parquet")
    ozet = {
        "satir": {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("kume_tehdit_reddit", "kume_karti_t22", "kume_degerlendirme_t22")},
        "t22_uygun_ge5_hesap_ge3_val_test": con.execute("SELECT count(*) FROM kume_degerlendirme_t22 WHERE n_val_test_etiketli >= 3").fetchone()[0],
        "reddit_kara_hesapli_kume": con.execute("SELECT count(*) FROM kume_tehdit_reddit WHERE kara_hesap > 0").fetchone()[0],
        "reddit_en_yuksek5": con.execute("""SELECT cluster_id, kara_hesap, n_hesap FROM kume_tehdit_reddit
                                            ORDER BY kara_hesap DESC, kara_hesap_orani DESC LIMIT 5""").fetchall(),
        "rd_k5_1": con.execute("SELECT kara_hesap, n_hesap FROM kume_tehdit_reddit WHERE cluster_id = 'rd_k5_1'").fetchall(),
        "sure_sn": round(time.time() - t0),
    }
    con.close()
    return ozet


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("veri", type=Path, help="02_Veri klasörü")
    ap.add_argument("--out", type=Path, required=True)
    x = ap.parse_args()
    ozet = uret(x.veri, x.out)
    for k, v in ozet.items():
        print(k, v)
    print(f"≥5 hesap ve ≥3 val/test etiketli küme sayısı: {ozet['t22_uygun_ge5_hesap_ge3_val_test']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
