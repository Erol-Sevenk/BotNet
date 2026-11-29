"""Altın seti (Faruk, kılavuz 0.4) PostgreSQL'e altin_set tablosu olarak yükler.

Etiket kaynağı: Claude + Gemini + GLM çoğunluk oyu ("LLM konsensüsü"); Faruk 30 deneme
kartını insan referansı olarak etiketledi. Etiket "gerçek" değil, "LLM + insan konsensüsü"
olarak raporlanmalı (Faruk'un notu).
Belirsiz kartlar (Faruk): K097, K109, K231, K285 -> belirsiz = TRUE; değerlendirmede ayrı
raporlanmalı ya da dışarıda bırakılmalı. karar_yok ve çoğunluksuz kartlar da işaretlenir.
Ağırlık: katman büyüklüğü / seçilen kart; oranlar bu ağırlıkla hesaplanmalı.

Eski altin_kartlar tablosu silinmez, altin_kartlar_eski adıyla saklanır.
Kullanım:  py altin_yukle.py
"""
import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

BELIRSIZ = {"K097", "K109", "K231", "K285"}
SUPHELI = {"koordineli": True, "dolandirici": True, "normal": False, "otomatik_zararsiz": False}

e = pd.read_parquet("altin_set/etiket.parquet")
m = pd.read_parquet("altin_set/eslesme.parquet")[["kart_no", "deneme"]]
df = e.merge(m, on="kart_no", how="left")
for c in ["guven_claude", "guven_gemini", "guven_glm"]:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
df["supheli"] = df["son_etiket"].map(SUPHELI)            # karar_yok -> NULL
neden = []
for _, r in df.iterrows():
    n = []
    if r.kart_no in BELIRSIZ: n.append("faruk_belirsiz")
    if r.son_etiket == "karar_yok": n.append("karar_yok")
    if not r.cogunluk: n.append("cogunluksuz")
    if all(r[c] == 1 for c in ["guven_claude", "guven_gemini", "guven_glm"]): n.append("tum_guven_1")
    neden.append(",".join(n) or None)
df["belirsiz_neden"] = neden
df["belirsiz"] = df["kart_no"].isin(BELIRSIZ) | (df["son_etiket"] == "karar_yok") | (df["cogunluk"] == "")
df["etiket_kaynagi"] = "LLM konsensüsü (claude+gemini+glm, kılavuz " + df["kilavuz_surumu"] + ")"
df = df.rename(columns={"author_id": "actor_id"})

kol = ["kart_no", "actor_id", "katman", "alt_katman", "agirlik", "deneme", "son_etiket", "supheli", "oy",
       "cogunluk", "etiket_claude", "guven_claude", "etiket_gemini", "guven_gemini", "etiket_glm", "guven_glm",
       "belirsiz", "belirsiz_neden", "etiket_kaynagi", "kilavuz_surumu"]

conn = baglan()
cur = conn.cursor()
cur.execute("SELECT to_regclass('altin_kartlar'), to_regclass('altin_kartlar_eski')")
eski, yedek = cur.fetchone()
if eski and not yedek:
    cur.execute("ALTER TABLE altin_kartlar RENAME TO altin_kartlar_eski")
    print("Eski altin_kartlar -> altin_kartlar_eski olarak saklandı")
cur.execute("DROP TABLE IF EXISTS altin_set")
cur.execute("""CREATE TABLE altin_set (
    kart_no VARCHAR(10) PRIMARY KEY, actor_id TEXT, katman VARCHAR(5), alt_katman VARCHAR(20),
    agirlik DOUBLE PRECISION, deneme BOOLEAN, son_etiket VARCHAR(20), supheli BOOLEAN, oy INT,
    cogunluk VARCHAR(20), etiket_claude VARCHAR(20), guven_claude INT, etiket_gemini VARCHAR(20),
    guven_gemini INT, etiket_glm VARCHAR(20), guven_glm INT, belirsiz BOOLEAN, belirsiz_neden TEXT,
    etiket_kaynagi TEXT, kilavuz_surumu VARCHAR(10))""")
execute_values(cur, f"INSERT INTO altin_set ({', '.join(kol)}) VALUES %s", satirlar(df[kol]))
cur.execute("CREATE INDEX IF NOT EXISTS idx_altin_actor ON altin_set(actor_id)")
conn.commit()

cur.execute("SELECT son_etiket, COUNT(*) FROM altin_set GROUP BY 1 ORDER BY 2 DESC")
print("son_etiket dağılımı:", dict(cur.fetchall()))
cur.execute("SELECT katman, COUNT(*), COUNT(*) FILTER (WHERE supheli) FROM altin_set GROUP BY 1 ORDER BY 1")
print("katman | kart | şüpheli:", cur.fetchall())
cur.execute("SELECT kart_no, son_etiket, belirsiz_neden FROM altin_set WHERE belirsiz ORDER BY 1")
print("belirsiz kartlar:", cur.fetchall())
cur.execute("""SELECT COUNT(*), COUNT(a.actor_id) FROM altin_set g LEFT JOIN actors a USING (actor_id)""")
print("altın set hesabı | PostgreSQL actors'ta bulunan:", cur.fetchone())
cur.execute("""SELECT
     COUNT(*) FILTER (WHERE a.is_bot AND g.supheli),
     COUNT(*) FILTER (WHERE a.is_bot AND g.supheli = FALSE),
     COUNT(*) FILTER (WHERE a.is_bot IS NULL AND g.supheli),
     COUNT(*) FILTER (WHERE a.is_bot IS NULL AND g.supheli = FALSE)
   FROM altin_set g JOIN actors a USING (actor_id) WHERE NOT g.belirsiz""")
print("DB'deki altın hesaplar (belirsiz hariç) — zayıf şüpheli&altın şüpheli | zayıf şüpheli&altın normal | "
      "zayıf boş&altın şüpheli | zayıf boş&altın normal:", cur.fetchone())
cur.close()
conn.close()
print("[OK] altin_set yüklendi. Not: etiketler 'LLM + insan konsensüsü'; oranlar agirlik ile hesaplanmalı.")
