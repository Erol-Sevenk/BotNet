"""RAG tam koşu (plan 2026-12-11-rag, adım 6): Reddit 178 kartlı küme + TwiBot ≥3 val/test etiketli küme.

Kullanım (veritabani/scripts içinden):  python rag_kosu.py [--rag-dizin ../../data/processed/rag] [--sinir N]
Çıktı: <rag-dizin>/kume_rapor.parquet. Yanıtlar önbellekte (<rag-dizin>/onbellek) → yarıda kalırsa yeniden çalıştır,
biten kümeler için çağrı yapılmaz. Etiketler yalnız küme SEÇİMİNDE (etiketli hesap sayısı) kullanılır, pakete girmez.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rag  # noqa: E402  (CUDA_VISIBLE_DEVICES'i rag ayarlar)


def kumeler(rag_dizin):
    import pyarrow.parquet as pq
    reddit = [r["cluster_id"] for r in pq.read_table(os.path.join(rag_dizin, "kume_tehdit_reddit.parquet"),
                                                     columns=["cluster_id"]).to_pylist()]
    d = pq.read_table(os.path.join(rag_dizin, "kume_degerlendirme_t22.parquet"),
                      columns=["cluster_id", "n_val_test_etiketli"]).to_pylist()
    t22 = [r["cluster_id"] for r in d if (r["n_val_test_etiketli"] or 0) >= 3]
    return [(k, "reddit") for k in sorted(reddit)] + [(k, "t22") for k in sorted(t22)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rag-dizin", default=os.path.join("..", "..", "data", "processed", "rag"))
    ap.add_argument("--sinir", type=int, help="yalnız ilk N küme (deneme)")
    ap.add_argument("--kaynak", choices=["reddit", "t22"], help="yalnız bu kaynak; diğerinin mevcut satırları korunur")
    a = ap.parse_args()
    import pyarrow as pa
    import pyarrow.parquet as pq
    from pg_ortak import baglan

    liste = [x for x in kumeler(a.rag_dizin) if a.kaynak in (None, x[1])][: a.sinir]
    print(f"{len(liste)} küme (reddit {sum(k == 'reddit' for _, k in liste)}, t22 {sum(k == 't22' for _, k in liste)})", flush=True)
    cur = baglan().cursor()
    satirlar, t0 = [], time.time()
    for i, (kume, kaynak) in enumerate(liste, 1):
        try:
            p = rag.paket(cur if kaynak == "reddit" else None, kume, kaynak, rag_dizin=a.rag_dizin)
            s = rag.uret(p, rag.vertex_istemci, onbellek_dizin=os.path.join(a.rag_dizin, "onbellek"),
                         kullanim_log=os.path.join(a.rag_dizin, "kullanim.jsonl"))
            r = s.get("rapor") or {}
            satirlar.append({"kume": kume, "kaynak": kaynak, "seviye": r.get("seviye"), "dogrulama": s["dogrulama"],
                             "deneme": s["deneme"], "hatalar": json.dumps(s["hatalar"], ensure_ascii=False),
                             "rapor": json.dumps(r, ensure_ascii=False), "paket": json.dumps(p, ensure_ascii=False, default=str),
                             "model": rag.VERTEX_MODEL})
        except Exception as e:   # tek küme hatası koşuyu durdurmasın; kayda geçsin
            satirlar.append({"kume": kume, "kaynak": kaynak, "seviye": None, "dogrulama": "hata", "deneme": 0,
                             "hatalar": json.dumps([repr(e)], ensure_ascii=False), "rapor": None, "paket": None,
                             "model": rag.VERTEX_MODEL})
        if i % 10 == 0 or i == len(liste):
            print(f"{i}/{len(liste)} {time.time() - t0:.0f} sn | son: {kume} {satirlar[-1]['dogrulama']}", flush=True)
    yol = os.path.join(a.rag_dizin, "kume_rapor.parquet")
    if a.kaynak and os.path.exists(yol):   # diğer kaynağın satırlarını koru
        satirlar = [r for r in pq.read_table(yol).to_pylist() if r["kaynak"] != a.kaynak] + satirlar
    pq.write_table(pa.Table.from_pylist(satirlar), yol + ".tmp")
    os.replace(yol + ".tmp", yol)
    from collections import Counter
    print("doğrulama:", dict(Counter(s["dogrulama"] for s in satirlar)))
    print("seviye:", dict(Counter((s["kaynak"], s["seviye"]) for s in satirlar)))
    print("yazıldı:", yol)


if __name__ == "__main__":
    main()
