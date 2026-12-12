"""Faruk'un RAG küme raporlarını (rag/kume_rapor.parquet, 12 Aralık) kume_rapor tablosuna yükler.

448 rapor: Reddit 178 (kartı olan tüm kümeler), TwiBot-22 270 (>= 3 val/test etiketli koordinasyon kümesi).
Her rapor: seviye (düşük / orta / yüksek), doğrulama sonucu, rapor JSON'u (topluluk, lehine, aleyhine,
gerekçe) ve modele giden kanıt paketi. Seviye bir LLM ÖN DEĞERLENDİRMESİDİR, bot hükmü değil;
modele özellik olarak verilmez (Faruk, veri sözlüğü §12).
Tekrar çalıştırmak güvenlidir: tablo boşaltılıp dosyadan yeniden yazılır.
Kullanım:  py rapor_yukle.py
"""
import json

import pandas as pd
from psycopg2.extras import Json, execute_values

from pg_ortak import baglan

DOSYA = "rag/kume_rapor.parquet"
KAYNAK = {"reddit": "reddit_live", "t22": "twibot22"}

d = pd.read_parquet(DOSYA)
assert d.kume.is_unique, "kume tekrar ediyor"
assert set(d.kaynak) <= set(KAYNAK), f"bilinmeyen kaynak: {set(d.kaynak) - set(KAYNAK)}"
print(f"{DOSYA}: {len(d)} rapor | " + ", ".join(f"{k}={n}" for k, n in d.kaynak.value_counts().items()))

conn = baglan()
cur = conn.cursor()
cur.execute("""
    CREATE TABLE IF NOT EXISTS kume_rapor (
        kume           TEXT PRIMARY KEY,
        kaynak         VARCHAR(10) NOT NULL,      -- reddit | t22 (Faruk'un dosyasındaki ad)
        dataset_source VARCHAR(30) NOT NULL,      -- reddit_live | twibot22 (actors ile birleştirmek için)
        seviye         VARCHAR(10) NOT NULL,      -- düşük | orta | yüksek (LLM ön değerlendirmesi)
        dogrulama      VARCHAR(20),               -- gecti | basarisiz | hata
        deneme         INT,
        hatalar        JSONB,
        rapor          JSONB NOT NULL,            -- topluluk, lehine[{iddia, kaynak}], aleyhine[...], seviye, gerekce
        paket          JSONB,                     -- modele giden kanıt paketi
        model          TEXT,
        yuklenme       TIMESTAMPTZ DEFAULT now()
    )""")
cur.execute("CREATE INDEX IF NOT EXISTS idx_kume_rapor_seviye ON kume_rapor (dataset_source, seviye)")
cur.execute("TRUNCATE kume_rapor")


def js(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None
    return Json(json.loads(x) if isinstance(x, str) else x)


satir = [(r.kume, r.kaynak, KAYNAK[r.kaynak], r.seviye, r.dogrulama, int(r.deneme), js(r.hatalar),
          js(r.rapor), js(r.paket), r.model) for r in d.itertuples()]
execute_values(cur, """INSERT INTO kume_rapor (kume, kaynak, dataset_source, seviye, dogrulama, deneme, hatalar,
                       rapor, paket, model) VALUES %s""", satir, page_size=200)
conn.commit()

cur.execute("""SELECT dataset_source, seviye, COUNT(*) FROM kume_rapor GROUP BY 1, 2
               ORDER BY 1, CASE seviye WHEN 'yüksek' THEN 0 WHEN 'orta' THEN 1 ELSE 2 END""")
print("kaynak | seviye | küme")
for r in cur.fetchall():
    print(" | ".join(map(str, r)))
cur.execute("""SELECT COUNT(*), COUNT(*) FILTER (WHERE a.n IS NOT NULL) FROM kume_rapor k
               LEFT JOIN (SELECT cluster_id, COUNT(*) n FROM actors GROUP BY 1) a ON a.cluster_id = k.kume""")
toplam, dbde = cur.fetchone()
print(f"Raporlu küme: {toplam} | veritabanında hesabı olan: {dbde}")
cur.execute("SELECT COUNT(*) FROM kume_rapor WHERE dogrulama <> 'gecti'")
print("Doğrulamadan geçmeyen:", cur.fetchone()[0])
cur.close()
conn.close()
print("[OK] RAG küme raporları yüklendi.")
