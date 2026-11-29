"""Reddit pilotunu (DuckDB'den dışa aktarılan pg_pilot/*.parquet) PostgreSQL'e ilk kez yükler.

Tabloları boşaltıp actors, contents, urls ve interactions'ı yeniden doldurur.
Altın set artık burada değil, altin_yukle.py ile (Faruk'un konsensüs dosyasından) yüklenir.
Kullanım:  py scripts/yukle.py
"""
import pandas as pd
from psycopg2.extras import execute_values

from pg_ortak import baglan, satirlar

TABLOLAR = {
    "actors": ["actor_id", "platform", "dataset_source", "username", "created_at",
               "followers_count", "following_count", "post_count", "is_bot", "label_type"],
    "contents": ["content_id", "actor_id", "platform", "dataset_source",
                 "content_type", "text_content", "created_at", "engagement_score"],
    "urls": ["content_id", "actor_id", "platform", "dataset_source",
             "url", "url_norm", "domain", "is_shortener", "created_at"],
    "interactions": ["source_actor_id", "target_actor_id", "target_url",
                     "interaction_type", "weight", "platform", "dataset_source"],
}


def main():
    conn = baglan()
    cur = conn.cursor()
    cur.execute("TRUNCATE TABLE interactions, urls, contents, actors RESTART IDENTITY CASCADE")
    for tablo, sutunlar in TABLOLAR.items():
        df = pd.read_parquet(f"pg_pilot/{tablo}.parquet")[sutunlar]
        execute_values(cur, f"INSERT INTO {tablo} ({', '.join(sutunlar)}) VALUES %s", satirlar(df), page_size=2000)
        print(f"[OK] {tablo}: {len(df):,} satır")
    conn.commit()
    cur.close()
    conn.close()
    print("Reddit pilotu yüklendi. Sıradaki: py scripts/db_duzelt.py ve py scripts/skor_guncelle.py")


if __name__ == "__main__":
    main()
