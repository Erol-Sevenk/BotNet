"""Panelin veritabanı katmanı: bağlantı, önbellekli salt-okuma sorguları, ortak filtreler.

Bağlantı bilgisi koda yazılmaz. Sırasıyla şuradan okunur:
  1) Ortam değişkenleri: POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
     (Docker / Kubernetes bu yolu kullanır)
  2) .streamlit/secrets.toml içindeki [postgres] bölümü (yerel geliştirme)
"""
from __future__ import annotations

import os
from decimal import Decimal

import pandas as pd
import psycopg2
import streamlit as st

KAYNAKLAR = {"Hepsi": None, "Reddit": "reddit_live", "TwiBot-22": "twibot22"}


def _ayarlar():
    if os.getenv("POSTGRES_PASSWORD"):
        return {
            "host": os.getenv("POSTGRES_HOST", "localhost"),
            "port": int(os.getenv("POSTGRES_PORT", "5432")),
            "dbname": os.getenv("POSTGRES_DB", "botnet_db"),
            "user": os.getenv("POSTGRES_USER", "admin"),
            "password": os.getenv("POSTGRES_PASSWORD"),
        }
    try:
        return dict(st.secrets["postgres"])
    except (FileNotFoundError, KeyError):
        st.error("Veritabanı ayarı bulunamadı. POSTGRES_* ortam değişkenlerini ya da "
                 ".streamlit/secrets.toml dosyasını ayarla (secrets.toml.example'a bak).")
        st.stop()


@st.cache_resource
def _baglanti():
    conn = psycopg2.connect(**_ayarlar(), connect_timeout=5)
    conn.set_session(readonly=True, autocommit=True)  # panel hiçbir şeyi değiştiremez
    return conn


@st.cache_data(ttl=300, show_spinner=False)
def sorgu(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Salt-okuma sorgusu; sonuç 5 dk önbellekte. Bağlantı koptuysa bir kez yeniden dener."""
    for deneme in range(2):
        conn = _baglanti()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                kolonlar = [d[0] for d in cur.description]
                df = pd.DataFrame(cur.fetchall(), columns=kolonlar)
                for c in df.columns:  # NUMERIC (SUM, ROUND) -> float; plotly Decimal'i sayı saymaz
                    if df[c].dtype == object and df[c].map(lambda v: isinstance(v, Decimal)).any():
                        df[c] = pd.to_numeric(df[c], errors="coerce")
                return df
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            _baglanti.clear()
            if deneme == 1:
                raise
    return pd.DataFrame()


def tablo_var(ad: str) -> bool:
    return bool(sorgu("SELECT to_regclass(%s) IS NOT NULL AS var", (ad,)).iloc[0, 0])


def kaynak_filtresi() -> str | None:
    """Kenar çubuğunda veri kaynağı seçimi; tüm sayfalarda ortak (session_state ile)."""
    secim = st.sidebar.radio("Veri kaynağı", list(KAYNAKLAR), key="kaynak")
    return KAYNAKLAR[secim]


def kaynak_kosulu(kaynak: str | None, kolon: str = "dataset_source") -> tuple[str, tuple]:
    """SQL WHERE parçası + parametreler. kaynak None ise filtre yok."""
    if kaynak is None:
        return "TRUE", ()
    return f"{kolon} = %s", (kaynak,)


def kisalt(metin, n: int = 160) -> str:
    if metin is None:
        return ""
    metin = " ".join(str(metin).split())
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def anlatim(metin: str) -> None:
    """Sayfanın başında açılır 'Bu sayfa ne gösteriyor?' kutusu (sunum / anlatım notu)."""
    with st.expander(":material/info: Bu sayfa ne gösteriyor? (anlatım notu)"):
        st.markdown(metin)
