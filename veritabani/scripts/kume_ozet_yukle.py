"""Erol'un küme özet / küme kartı dosyalarını PostgreSQL'e tablo olarak yükler.

Düzeltme: küme kimliği pandas index'inde saklıydı, eski sürüm onu atıyordu
(reset_index). NaN'lar NULL olarak yazılır.
Kullanım:  py kume_ozet_yukle.py
"""
import os

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

DOSYALAR = {
    "cluster_summaries_reddit": "kume_ozet_reddit.parquet",
    "cluster_summaries_t22": "supheli_kumeler_t22.parquet",
    "cluster_cards_reddit": "kume_karti_reddit.parquet",          # Erol'un yeni dosyası
    "domain_components_reddit": "alan_adi_bilesen_reddit.parquet",  # Erol'un yeni dosyası
}


def sql_tip(t):
    if pd.api.types.is_bool_dtype(t):
        return "BOOLEAN"
    if pd.api.types.is_integer_dtype(t):
        return "BIGINT"
    if pd.api.types.is_float_dtype(t):
        return "DOUBLE PRECISION"
    if pd.api.types.is_datetime64_any_dtype(t):
        return "TIMESTAMPTZ"
    return "TEXT"


conn = baglan()
cur = conn.cursor()
for tablo, dosya in DOSYALAR.items():
    if not os.path.exists(dosya):
        print(f"[{tablo}] {dosya} yok, atlandı (Drive/GRAF_CIKTI'dan indir)")
        continue
    df = pd.read_parquet(dosya)
    if df.index.name is not None or not isinstance(df.index, pd.RangeIndex):
        df = df.reset_index()
    # Liste/dizi sütunları metne çevir
    for c in df.columns:
        if df[c].dtype == object and df[c].map(lambda v: isinstance(v, (list, tuple)) or hasattr(v, "tolist")).any():
            df[c] = df[c].map(lambda v: None if v is None else ", ".join(map(str, list(v))))
    kolonlar = ", ".join(f'"{c}" {sql_tip(t)}' for c, t in df.dtypes.items())
    cur.execute(f"DROP TABLE IF EXISTS {tablo}")
    cur.execute(f"CREATE TABLE {tablo} ({kolonlar})")
    ad = ", ".join(f'"{c}"' for c in df.columns)
    execute_values(cur, f"INSERT INTO {tablo} ({ad}) VALUES %s", satirlar(df))
    conn.commit()
    print(f"[{tablo}] {len(df):,} satır | sütunlar: {list(df.columns)}")

cur.close()
conn.close()
