"""Botnet tespit paneli — giriş noktası.

Çalıştırma:  streamlit run app.py
Sayfalar sayfalar/ klasöründe; her sayfa yalnız okuma yapar (db.py salt-okuma bağlantısı).
İsteğe bağlı parola: PANEL_SIFRE ortam değişkeni (ya da secrets.toml'da panel_sifre) ayarlıysa
panel açılmadan önce sorulur. İnternete açılan kurulumda MUTLAKA ayarla (TwiBot-22 verisi ekip dışına çıkmamalı).
"""
import hmac
import os

import streamlit as st

st.set_page_config(page_title="Botnet Paneli", page_icon=":material/hub:", layout="wide")


def _sifre():
    s = os.getenv("PANEL_SIFRE")
    if s:
        return s
    try:
        return st.secrets.get("panel_sifre")
    except FileNotFoundError:
        return None


def giris_kontrolu():
    beklenen = _sifre()
    if not beklenen or st.session_state.get("giris_ok"):
        return
    st.title("Botnet Paneli")
    girilen = st.text_input("Parola", type="password")
    if girilen:
        if hmac.compare_digest(girilen.encode(), str(beklenen).encode()):
            st.session_state["giris_ok"] = True
            st.rerun()
        st.error("Parola yanlış.")
    st.stop()


giris_kontrolu()

sayfalar = st.navigation({
    "Özet": [
        st.Page("sayfalar/rehber.py", title="Panel rehberi", icon=":material/menu_book:", default=True),
        st.Page("sayfalar/genel_bakis.py", title="Genel bakış", icon=":material/dashboard:"),
    ],
    "İnceleme": [
        st.Page("sayfalar/kume_gezgini.py", title="Küme gezgini", icon=":material/bubble_chart:"),
        st.Page("sayfalar/hesap_detayi.py", title="Hesap detayı", icon=":material/person_search:"),
        st.Page("sayfalar/ag_grafigi.py", title="Ağ grafiği", icon=":material/hub:"),
        st.Page("sayfalar/tehdit.py", title="Tehdit / kara liste", icon=":material/gpp_bad:"),
    ],
    "Değerlendirme": [
        st.Page("sayfalar/altin_uyari.py", title="Altın set ve erken uyarı", icon=":material/verified:"),
        st.Page("sayfalar/llm_rapor.py", title="LLM ön değerlendirmesi", icon=":material/psychology:"),
    ],
})

st.sidebar.caption("Sosyal Ağ Madenciliği / Botnet Projesi · veriler salt-okuma")
sayfalar.run()
