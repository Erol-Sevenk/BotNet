"""Duman testi: her sayfa gerçek şemalı bir veritabanında hatasız açılıyor mu?

CI'da boş (yalnız init.sql) bir PostgreSQL'e karşı, yerelde dolu veritabanına karşı çalışır.
Bağlantı POSTGRES_* ortam değişkenlerinden okunur.
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PANEL = Path(__file__).resolve().parents[1]
SAYFALAR = sorted(p.name for p in (PANEL / "sayfalar").glob("*.py"))


@pytest.mark.parametrize("sayfa", SAYFALAR)
@pytest.mark.parametrize("kaynak", ["Hepsi", "Reddit", "TwiBot-22"])
def test_sayfa_hatasiz_acilir(sayfa, kaynak):
    at = AppTest.from_file(str(PANEL / "app.py"), default_timeout=60)
    at.session_state["kaynak"] = kaynak
    at.run()
    at.switch_page(f"sayfalar/{sayfa}")
    at.run()
    assert not at.exception, f"{sayfa} ({kaynak}): {at.exception}"


def test_baglanti_salt_okuma():
    import db  # noqa: F401  (sys.path: conftest)
    import psycopg2
    conn = psycopg2.connect(**db._ayarlar())
    conn.set_session(readonly=True, autocommit=True)
    with conn.cursor() as cur, pytest.raises(psycopg2.errors.ReadOnlySqlTransaction):
        cur.execute("CREATE TABLE panel_yazma_denemesi (x int)")
