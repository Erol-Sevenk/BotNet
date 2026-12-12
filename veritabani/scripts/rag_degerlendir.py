"""RAG 7. adım, TwiBot kısmı: LLM seviyesi ile val/test bot oranı arasında Spearman + bootstrap GA.

Kıyaslar: LLM'siz metin tekrarı (1 - ort_tekil_metin_orani), train etiket oranı (etiket yayılımı tavanı), rastgele.
Kullanım: python rag_degerlendir.py [rag_dizini]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEVIYE = {"düşük": 0, "orta": 1, "yüksek": 2}


def spearman(x, y):
    return float(np.corrcoef(pd.Series(x).rank(), pd.Series(y).rank())[0, 1])


def bootstrap_ga(x, y, n=2000, tohum=20261211):
    rng = np.random.default_rng(tohum)
    x, y = np.asarray(x), np.asarray(y)
    ornek = [spearman(x[i], y[i]) for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return np.nanpercentile(ornek, [2.5, 97.5])


def tablo(rag):
    r = pd.read_parquet(rag / "kume_rapor.parquet")
    r = r[(r.kaynak == "t22") & (r.dogrulama == "gecti")][["kume", "seviye"]]
    k = pd.read_parquet(rag / "kume_karti_t22.parquet", columns=["cluster_id", "n_hesap", "ort_tekil_metin_orani"])
    d = pd.read_parquet(rag / "kume_degerlendirme_t22.parquet")
    t = r.merge(k, left_on="kume", right_on="cluster_id").merge(d, on="cluster_id")
    t = t[(t.n_hesap >= 5) & (t.n_val_test_etiketli >= 3)].copy()
    t["llm"] = t.seviye.map(SEVIYE)
    assert t.llm.notna().all(), "bilinmeyen seviye"
    t["metin_tekrari"] = 1 - t.ort_tekil_metin_orani
    t["rastgele"] = np.random.default_rng(20261211).random(len(t))
    return t


def main():
    rag = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data/processed/rag"
    t = tablo(rag)
    print(f"küme: {len(t)}  seviye: {t.seviye.value_counts().to_dict()}")
    print("seviye başına val/test bot oranı (medyan, ort):")
    print(t.groupby("seviye").val_test_bot_orani.agg(["count", "median", "mean"]).round(3).to_string())
    for ad in ["llm", "metin_tekrari", "train_bot_orani", "rastgele"]:
        s = t[[ad, "val_test_bot_orani"]].dropna()
        lo, hi = bootstrap_ga(s[ad], s.val_test_bot_orani)
        print(f"{ad:16s} n={len(s):3d}  rho={spearman(s[ad], s.val_test_bot_orani):+.3f}  GA95=[{lo:+.3f}, {hi:+.3f}]")


if __name__ == "__main__":
    main()
