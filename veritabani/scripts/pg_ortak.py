"""Ortak yardımcılar: PostgreSQL bağlantısı ve NaN-güvenli değer dönüştürme.

Neden: pandas'ta df.where(pd.notnull(df), None) sayı sütunlarında NaN'ı NaN
olarak bırakıyor; psycopg2 da bunu PostgreSQL'e 'NaN' (sayı) diye yazıyor,
NULL değil. COUNT() NaN'ı dolu sayar, AVG() NaN döner. Bu modül her değeri
tek tek temizler: NaN/NaT/None -> None, NumPy tipleri -> Python tipleri.
"""
import math
import os

import numpy as np
import pandas as pd
import psycopg2


def _env_oku():
    """Repo kökündeki .env dosyasını (varsa) ortam değişkenlerine yükler."""
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
    if os.path.exists(yol):
        for satir in open(yol, encoding="utf-8"):
            satir = satir.strip()
            if satir and not satir.startswith("#") and "=" in satir:
                k, v = satir.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_env_oku()
DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "botnet_db"),
    "user": os.getenv("POSTGRES_USER", "admin"),
    "password": os.getenv("POSTGRES_PASSWORD"),   # .env dosyasından; koda yazılmaz
}


def baglan():
    return psycopg2.connect(**DB_CONFIG)


def temizle(v):
    """Tek bir hücreyi PostgreSQL'e uygun Python değerine çevirir."""
    if v is None:
        return None
    if isinstance(v, (list, tuple, np.ndarray, dict)):
        return v  # dizi/JSON sütunları olduğu gibi
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, str):
        return v.replace("\x00", "")
    return v


def satirlar(df):
    """DataFrame -> temizlenmiş tuple listesi."""
    return [tuple(temizle(v) for v in row) for row in df.itertuples(index=False, name=None)]


def pg_sutunlari(cur, tablo):
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = %s ORDER BY ordinal_position", (tablo,))
    return [r[0] for r in cur.fetchall()]
