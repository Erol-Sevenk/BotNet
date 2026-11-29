"""Erol'un TwiBot-22 ek dosyalarını (pilot hesaplara süzülmüş) PostgreSQL'e yükler.

- t22_bot_skoru.parquet      -> actors.bot_score (model bot olasılığı; performans iddiası DEĞİL)
- t22_icerik_ozellik.parquet -> actor_features_t22 tablosu (hesap düzeyi tweet/URL özetleri)
- t22_etkilesim.parquet      -> interactions (mention/retweet/reply/quote kenarları)
Kullanım:  py ek_yukle.py   (t22_yukle.py'den SONRA)
"""
import os

import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

K = "t22_pilot_v2"
conn = baglan()
cur = conn.cursor()


def kimlik_sutunu(df):
    return next(c for c in ["actor_id", "author_id", "id", "user_id"] if c in df.columns)


# 1) Bot skoru
yol = os.path.join(K, "t22_bot_skoru.parquet")
if os.path.exists(yol):
    df = pd.read_parquet(yol)
    k = kimlik_sutunu(df)
    skor = next((c for c in df.columns if "olasilik" in c or "skor" in c or "score" in c), None)
    cur.execute("ALTER TABLE actors ADD COLUMN IF NOT EXISTS bot_score DOUBLE PRECISION")
    cur.execute("CREATE TEMP TABLE tmp_skor (actor_id TEXT, skor DOUBLE PRECISION)")
    execute_values(cur, "INSERT INTO tmp_skor VALUES %s", satirlar(df[[k, skor]].astype({k: str})))
    cur.execute("""UPDATE actors a SET bot_score = t.skor FROM tmp_skor t
                   WHERE a.actor_id = t.actor_id AND a.dataset_source = 'twibot22'""")
    print(f"[bot_score] {cur.rowcount} hesap güncellendi (sütun: {skor})")

# 2) İçerik özellikleri
yol = os.path.join(K, "t22_icerik_ozellik.parquet")
if os.path.exists(yol):
    df = pd.read_parquet(yol)
    tip = lambda t: ("BOOLEAN" if pd.api.types.is_bool_dtype(t) else "BIGINT" if pd.api.types.is_integer_dtype(t)
                     else "DOUBLE PRECISION" if pd.api.types.is_float_dtype(t) else "TEXT")
    cur.execute("DROP TABLE IF EXISTS actor_features_t22")
    cur.execute("CREATE TABLE actor_features_t22 (" + ", ".join(f'"{c}" {tip(t)}' for c, t in df.dtypes.items()) + ")")
    execute_values(cur, "INSERT INTO actor_features_t22 (" + ", ".join(f'"{c}"' for c in df.columns) + ") VALUES %s",
                   satirlar(df))
    print(f"[actor_features_t22] {len(df):,} satır, {len(df.columns)} sütun")

# 3) Etkileşim kenarları
yol = os.path.join(K, "t22_etkilesim.parquet")
if os.path.exists(yol):
    df = pd.read_parquet(yol)
    s, d = ("src", "dst") if "src" in df.columns else ("source_id", "target_id")
    t = next(c for c in ["tip", "relation", "type"] if c in df.columns)
    w = "n" if "n" in df.columns else None
    tipler = sorted(df[t].astype(str).unique())
    cur.execute("DELETE FROM interactions WHERE dataset_source = 'twibot22' AND interaction_type = ANY(%s)", (tipler,))
    print(f"Eski twibot22 etkileşim kenarı silindi: {cur.rowcount}")
    out = pd.DataFrame({"source_actor_id": df[s].astype(str), "target_actor_id": df[d].astype(str),
                        "interaction_type": df[t].astype(str), "weight": df[w] if w else 1,
                        "platform": "X", "dataset_source": "twibot22"})
    execute_values(cur, """INSERT INTO interactions (source_actor_id, target_actor_id, interaction_type,
                           weight, platform, dataset_source) VALUES %s""", satirlar(out))
    print(f"[interactions] {len(out):,} kenar eklendi; tipler: {tipler}")

conn.commit()
cur.execute("""SELECT COUNT(*), COUNT(bot_score), ROUND(AVG(bot_score)::numeric, 3)
               FROM actors WHERE dataset_source = 'twibot22'""")
print("twibot22 hesap | bot_score dolu | ort. skor:", cur.fetchone())
cur.close()
conn.close()
print("[OK] Ek dosyalar yüklendi.")
