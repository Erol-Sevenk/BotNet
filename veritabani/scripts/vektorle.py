"""contents.embedding boş olan içerikleri all-MiniLM-L6-v2 (384 boyut) ile vektörler.

Kullanım:  py scripts/vektorle.py   (CUDA varsa GPU kullanır)
"""
from psycopg2.extras import execute_values
from sentence_transformers import SentenceTransformer
import torch

from pg_ortak import baglan

BATCH_SIZE = 500
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Model yükleniyor ({MODEL_NAME}) | Cihaz: {device}")
    model = SentenceTransformer(MODEL_NAME, device=device)

    conn = baglan()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM contents WHERE embedding IS NULL;")
    kalan = cur.fetchone()[0]
    print(f"Vektörlenecek toplam kayıt: {kalan:,}")

    islenen = 0
    while True:
        cur.execute(
            "SELECT content_id, text_content FROM contents WHERE embedding IS NULL LIMIT %s;",
            (BATCH_SIZE,)
        )
        rows = cur.fetchall()
        if not rows:
            break

        ids = [r[0] for r in rows]
        texts = [r[1][:1000] for r in rows]

        embeddings = model.encode(texts, batch_size=64, show_progress_bar=False, normalize_embeddings=True)
        payload = [
            (cid, "[" + ",".join(f"{x:.6f}" for x in emb) + "]")
            for cid, emb in zip(ids, embeddings)
        ]

        execute_values(
            cur,
            """
            UPDATE contents AS c
            SET embedding = v.emb::vector
            FROM (VALUES %s) AS v(id, emb)
            WHERE c.content_id = v.id;
            """,
            payload,
            page_size=BATCH_SIZE
        )
        conn.commit()
        islenen += len(rows)
        print(f"İlerleme: {islenen:,} / {kalan:,}", end="\r")

    print(f"\n[OK] Tüm {islenen:,} kayıt başarıyla vektörlendi!")
    cur.close()
    conn.close()

if __name__ == "__main__":
    main()