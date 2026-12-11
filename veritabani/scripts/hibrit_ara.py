"""Hibrit arama (RAG'ın getirme katmanı) + küme raporu (yerel LLM, Ollama).

Neden yerel LLM: TwiBot verisi ekip dışına çıkamaz (Erol'un raporundaki gizlilik
kuralı); harici API'ye (Gemini vb.) metin gönderilmez. Ollama bilgisayarda çalışır.

Kullanım:
  py hibrit_ara.py ara "free airdrop claim wallet"            # hibrit arama, tüm kaynaklar
  py hibrit_ara.py ara "airdrop" --kaynak reddit_live --k 10
  py hibrit_ara.py kumeler                                     # kümeleri listele (tam boyut + pilot)
  py hibrit_ara.py kume rd_k5_1                                # küme kanıt paketi (LLM'siz)
  py hibrit_ara.py kume rd_k5_1 --llm                          # + Ollama ile Türkçe rapor
  py hibrit_ara.py kume rd_k5_1 --llm --model qwen2.5:7b
  (Küme kimlikleri her graf koşusunda değişir; güncel kimlikleri "kumeler" ile alın.)

Hibrit arama: anahtar kelime (tsvector/GIN) + anlam (pgvector/HNSW, all-MiniLM-L6-v2)
sonuç listeleri Reciprocal Rank Fusion (RRF, k=60) ile birleştirilir.

Döngüsellik kuralı (Erol, Adım 14): zayıf etiket (is_bot, Reddit) ve etiketler
LLM'e VERİLMEZ; rapor yalnız yapısal metrikler, alan adları ve içerik örneklerinden üretilir.

Taraflılık kuralı (Faruk, 11 Aralık): pilot hesaplar (actors.secim = 'pilot') şüpheli / altın set
ağırlıklı seçildi (90 şüphelinin hepsi pilotta). Bu yüzden kanıt paketinde ESAS olan kümenin
tamamıdır (Erol'un küme kartı + küme özeti: "tam_kume"). Ayrıca kartı olan 178 kümenin her birinden
sabit tohumla 10 rastgele hesap yüklendi (secim = 'kume_rastgele', rastgele_yukle.py); içerik
örnekleri YALNIZ bu hesaplardan gelir ("rastgele_orneklem"). Pilottan hesaplananlar ayrı
"pilot_alt_kumesi" bölümünde, "taraflı" uyarısıyla ve içerik örneği olmadan verilir.
"""
import argparse
import json
import sys
import urllib.request

from pg_ortak import baglan

MODEL_ADI = "sentence-transformers/all-MiniLM-L6-v2"   # vektorle.py ile aynı olmalı
OLLAMA = "http://localhost:11434"
RRF_K = 60
_model = None


def gomme(metin):
    global _model
    if _model is None:
        import torch
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_ADI, device="cuda" if torch.cuda.is_available() else "cpu")
    v = _model.encode([metin[:1000]], normalize_embeddings=True)[0]
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def hibrit_ara(cur, sorgu, k=10, kaynak=None, aday=50, aktorler=None):
    """Anahtar kelime + vektör aramasını RRF ile birleştirir."""
    filtre, p = "", []
    if kaynak:
        filtre += " AND c.dataset_source = %s"; p.append(kaynak)
    if aktorler is not None:
        filtre += " AND c.actor_id = ANY(%s)"; p.append(list(aktorler))

    # Kelimelerden herhangi biri (OR); ts_rank çok kelime eşleşeni üste taşır
    tsq = "replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery"
    cur.execute(f"""
        SELECT c.content_id FROM contents c
        WHERE c.text_search @@ {tsq} {filtre}
        ORDER BY ts_rank(c.text_search, {tsq}) DESC
        LIMIT %s""", [sorgu, *p, sorgu, aday])
    kelime = [r[0] for r in cur.fetchall()]

    # HNSW filtreli aramada az sonuç dönmesin diye aday havuzunu büyüt
    cur.execute("SET hnsw.ef_search = 400")
    try:
        cur.execute("SAVEPOINT s1"); cur.execute("SET hnsw.iterative_scan = relaxed_order")  # pgvector >= 0.8
    except Exception:
        cur.execute("ROLLBACK TO SAVEPOINT s1")
    cur.execute(f"""
        SELECT c.content_id FROM contents c
        WHERE c.embedding IS NOT NULL {filtre}
        ORDER BY c.embedding <=> %s::vector
        LIMIT %s""", [*p, gomme(sorgu), aday])
    anlam = [r[0] for r in cur.fetchall()]

    puan = {}
    for liste in (kelime, anlam):
        for sira, cid in enumerate(liste, 1):
            puan[cid] = puan.get(cid, 0.0) + 1.0 / (RRF_K + sira)
    en_iyi = sorted(puan, key=puan.get, reverse=True)[:k]
    if not en_iyi:
        return []
    cur.execute("""
        SELECT c.content_id, c.actor_id, c.dataset_source, c.created_at, LEFT(c.text_content, 300),
               a.cluster_id, a.pagerank_score
        FROM contents c LEFT JOIN actors a USING (actor_id)
        WHERE c.content_id = ANY(%s)""", (en_iyi,))
    satir = {r[0]: r for r in cur.fetchall()}
    return [dict(zip(["content_id", "actor_id", "kaynak", "tarih", "metin", "kume", "pagerank"], satir[c]),
                 rrf=round(puan[c], 4), kelime_sirasi=(kelime.index(c) + 1 if c in kelime else None),
                 anlam_sirasi=(anlam.index(c) + 1 if c in anlam else None))
            for c in en_iyi if c in satir]


def tablo_var(cur, ad):
    cur.execute("SELECT to_regclass(%s)", (ad,))
    return cur.fetchone()[0] is not None


def kume_kaniti(cur, kume, ornek=8):
    """Bir küme için LLM'e verilecek etiketsiz kanıt paketi.

    tam_kume         : Erol'un graf çıktısı, kümenin TAMAMI (esas alınacak kanıt).
    rastgele_orneklem: kümeden rastgele seçilmiş hesaplar (taraflı değil); içerik örnekleri buradan.
    pilot_alt_kumesi : veritabanındaki pilot hesaplar (şüpheli ağırlıklı, taraflı); içerik örneği yok.
    """
    kanit = {"kume": kume}
    tam = {}
    if tablo_var(cur, "cluster_summaries_reddit"):
        cur.execute("SELECT boyut FROM cluster_summaries_reddit WHERE cluster_id = %s", (kume,))
        r = cur.fetchone()
        if r:
            tam["hesap_sayisi"] = r[0]
    if tablo_var(cur, "cluster_summaries_t22"):   # yalnız boyut; bot etiketleri LLM'e verilmez
        cur.execute("SELECT boyut FROM cluster_summaries_t22 WHERE kume = %s", (kume,))
        r = cur.fetchone()
        if r:
            tam["hesap_sayisi"] = r[0]
    if tablo_var(cur, "cluster_cards_reddit"):
        cur.execute("SELECT * FROM cluster_cards_reddit WHERE cluster_id = %s", (kume,))
        r = cur.fetchone()
        if r:
            tam["kart"] = {d.name: (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v)
                           for d, v in zip(cur.description, r)}
            tam.setdefault("hesap_sayisi", tam["kart"].get("n_hesap"))
    if not tam:
        tam["not"] = "Bu küme için tam küme özeti yok; kümenin gerçek boyutu bilinmiyor."
    kanit["tam_kume"] = tam

    tam_n = tam.get("hesap_sayisi")
    secimli = kolon_var(cur, "actors", "secim")

    # Rastgele örneklem (Faruk, 11 Aralık): kümeden sabit tohumla seçilmiş hesaplar -> taraflı değil.
    if secimli:
        rastgele = alt_kume_ozeti(cur, kume, "a.secim = 'kume_rastgele'", tam_n)
        if rastgele["hesap"]:
            rastgele["NOT"] = ("Kümenin tamamından, pilot dışından, sabit tohumla rastgele seçilmiş hesaplar "
                               "(küme başına 10). Küçük ama taraflı değil; oranlar kabaca kümeyi temsil eder.")
            cur.execute("""SELECT LEFT(c.text_content, 280) FROM contents c JOIN actors a USING (actor_id)
                           WHERE a.cluster_id = %s AND a.secim = 'kume_rastgele'
                             AND NULLIF(TRIM(c.text_content), '') IS NOT NULL
                           ORDER BY md5(c.content_id) LIMIT %s""", (kume, ornek))
            rastgele["icerik_ornekleri"] = [r[0] for r in cur.fetchall()]
            kanit["rastgele_orneklem"] = rastgele

    # Pilot: şüpheli / altın set ağırlıklı seçildi -> taraflı. İçerik örneği VERİLMEZ.
    pilot = alt_kume_ozeti(cur, kume, "a.secim = 'pilot'" if secimli else "TRUE", tam_n)
    pilot["UYARI"] = ("Bu bölüm veritabanındaki pilot hesaplardan hesaplandı. Pilot, şüpheli ve altın set "
                      "hesapları ağırlıklı seçildiği için TARAFLIDIR; buradaki sayıları ve oranları kümenin "
                      "geneline genelleme. Küme hakkındaki hüküm tam_kume'ye dayanmalı.")
    if tam_n and pilot["hesap"] >= tam_n:
        pilot["UYARI"] = "Pilot bu kümenin tamamını kapsıyor; buradaki sayılar kümenin geneli için geçerli."
    if not secimli:   # eski veritabanı: rastgele örneklem yok, içerik örnekleri pilottan (uyarılı)
        cur.execute("""SELECT LEFT(c.text_content, 280) FROM contents c JOIN actors a USING (actor_id)
                       WHERE a.cluster_id = %s ORDER BY md5(c.content_id) LIMIT %s""", (kume, ornek))
        pilot["icerik_ornekleri"] = [r[0] for r in cur.fetchall()]
    kanit["pilot_alt_kumesi"] = pilot
    return kanit


def kolon_var(cur, tablo, kolon):
    cur.execute("""SELECT EXISTS (SELECT 1 FROM information_schema.columns
                                  WHERE table_name = %s AND column_name = %s)""", (tablo, kolon))
    return cur.fetchone()[0]


def alt_kume_ozeti(cur, kume, kosul, tam_n):
    """Kümedeki veritabanı hesaplarının bir alt kümesi (kosul: SQL, 'a' takma adlı actors) için özet."""
    cur.execute(f"""SELECT COUNT(*), AVG(pagerank_score), MAX(pagerank_score)
                    FROM actors a WHERE a.cluster_id = %s AND {kosul}""", (kume,))
    n, pr_ort, pr_max = cur.fetchone()
    o = {"hesap": n, "tam_kume_hesap": tam_n,
         "kapsama_orani": round(n / tam_n, 3) if tam_n else None,
         "pagerank_ort": pr_ort, "pagerank_max": pr_max}
    cur.execute(f"""SELECT COUNT(*), COUNT(*) FILTER (WHERE u.threat_score > 0),
                           COUNT(DISTINCT u.actor_id) FILTER (WHERE u.threat_score > 0), COUNT(DISTINCT u.actor_id)
                    FROM urls u JOIN actors a USING (actor_id) WHERE a.cluster_id = %s AND {kosul}""", (kume,))
    link, kl, ky, la = cur.fetchone()
    o["link"] = {"toplam": link, "link_atan_hesap": la}
    o["metamask_kara_liste"] = {"link": kl, "hesap": ky, "not": "MetaMask eth-phishing-detect; yalnız rapor için"}
    cur.execute(f"""SELECT u.domain, COUNT(*) AS link, COUNT(DISTINCT u.actor_id) AS hesap,
                           COUNT(*) FILTER (WHERE u.threat_score > 0) AS tehdit
                    FROM urls u JOIN actors a USING (actor_id)
                    WHERE a.cluster_id = %s AND {kosul} AND u.domain IS NOT NULL AND u.domain <> ''
                      AND u.domain NOT IN ('reddit.com', 'redd.it', 'i.redd.it', 'v.redd.it', 'twitter.com', 't.co', 'x.com')
                    GROUP BY 1 ORDER BY 3 DESC, 2 DESC LIMIT 10""", (kume,))
    o["alan_adlari"] = [dict(alan_adi=d, link=l, hesap=h, kara_listede_link=t) for d, l, h, t in cur.fetchall()]
    if tablo_var(cur, "domain_components_reddit"):
        cur.execute(f"""SELECT d.bilesen_id, d.bilesen_boyut, COUNT(*) FROM domain_components_reddit d
                        JOIN actors a USING (actor_id) WHERE a.cluster_id = %s AND {kosul}
                        GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 5""", (kume,))
        o["alan_adi_paylasim_bilesenleri"] = [dict(bilesen=b, boyut=s, bu_alt_kumedeki_hesap=c)
                                              for b, s, c in cur.fetchall()]
    return o


ISTEM = """Sen bir sosyal ağ analistisin. Aşağıda bir hesap kümesinin ETİKETSİZ kanıt paketi var
(yapısal graf metrikleri, paylaşılan alan adları, içerik örnekleri). Paketin üç bölümü var:
- tam_kume: kümenin TAMAMI (Erol'un küme kartı). Esas kanıt budur.
- rastgele_orneklem: kümeden rastgele seçilmiş ~10 hesap; küçük ama taraflı değil. İçerik örnekleri buradan.
- pilot_alt_kumesi: şüpheli ağırlıklı seçilmiş TARAFLI hesaplar. Türkçe, kısa bir analist
raporu yaz:
1) Küme ne tür bir topluluk gibi görünüyor (2-3 cümle).
2) Koordineli/şüpheli davranış lehine kanıtlar (madde madde, her biri pakette geçen bir sayıya dayansın).
3) Aleyhine kanıtlar / masum açıklamalar.
4) Sonuç: düşük / orta / yüksek şüphe ve tek cümle gerekçe.
Kurallar: Pakette olmayan bilgi uydurma. Kesin "bot" hükmü verme; bu bir ön değerlendirme.
Küme üyeliği kampanya üyeliği değildir (kümede kampanyaya yanıt veren normal hesaplar da olabilir).
Kanıtın ESASI "tam_kume"dir. "pilot_alt_kumesi"ndeki sayıları kümenin geneline genelleme; kullanırsan
"pilot alt kümesinde" diye belirt. Rastgele örneklem küçüktür (~10 hesap); oranlarını "rastgele örneklemde"
diye belirt ve kesin sonuç gibi sunma.
Yalnız pakette yazan sayıları kullan; kendin yeni oran veya bölme hesaplama.
Merkezilik (PageRank, hub_payi, derece) tek başına koordinasyon kanıtı değildir; "merkezi kontrol" yorumu yapma.
Bir sayının pakette hangi bölümde geçtiğini karıştırma; pakette olmayan bir karşılaştırma ("pilotta da benzer") yazma.
Raporu 4. maddeyle bitir; yarıda kesme.

KANIT PAKETİ:
{paket}
"""


def ollama_modeller():
    with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as r:
        return [m["name"] for m in json.load(r).get("models", [])]


def ollama_rapor(kanit, model=None):
    try:
        mevcut = ollama_modeller()
    except Exception as e:
        return f"[Ollama'ya ulaşılamadı: {e}. Ollama uygulamasını aç ve tekrar dene.]"
    if not mevcut:
        return "[Ollama'da model yok. Örn: ollama pull qwen2.5:7b]"
    if not model:   # metin modeli tercih et (görsel/embedding modelleri değil), büyük olan önce
        metin = [m for m in mevcut if not any(x in m.lower() for x in ("embed", "-vl", "vl:", "vision", "llava"))]
        model = (metin or mevcut)[0]
        for tercih in ("qwen3", "qwen2.5", "llama3", "gemma", "mistral"):
            aday = [m for m in metin if m.lower().startswith(tercih)]
            if aday:
                model = sorted(aday, key=lambda m: ("14b" in m, "8b" in m or "7b" in m), reverse=True)[0]
                break
    govde = json.dumps({"model": model, "stream": False,
                        "options": {"temperature": 0.2, "repeat_penalty": 1.2, "num_predict": 1400, "num_ctx": 8192},
                        "prompt": ISTEM.format(paket=json.dumps(kanit, ensure_ascii=False, indent=1, default=str))}).encode()
    istek = urllib.request.Request(f"{OLLAMA}/api/generate", data=govde, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=600) as r:
        return f"(model: {model} | yüklü modeller: {', '.join(mevcut)})\n" + json.load(r)["response"]


def main():
    ap = argparse.ArgumentParser()
    alt = ap.add_subparsers(dest="komut", required=True)
    a = alt.add_parser("ara"); a.add_argument("sorgu"); a.add_argument("--k", type=int, default=10)
    a.add_argument("--kaynak")
    b = alt.add_parser("kume"); b.add_argument("kume_id"); b.add_argument("--llm", action="store_true")
    b.add_argument("--model")
    alt.add_parser("kumeler")
    arg = ap.parse_args()

    conn = baglan(); cur = conn.cursor()
    if arg.komut == "ara":
        for i, s in enumerate(hibrit_ara(cur, arg.sorgu, arg.k, arg.kaynak), 1):
            print(f"{i:2}. [{s['kaynak']}] rrf={s['rrf']} kelime#{s['kelime_sirasi']} anlam#{s['anlam_sirasi']} "
                  f"küme={s['kume']} | {s['metin'][:160].replace(chr(10), ' ')}")
    elif arg.komut == "kumeler":
        tam = ("LEFT JOIN cluster_summaries_reddit s ON s.cluster_id = p.kume"
               if tablo_var(cur, "cluster_summaries_reddit") else "LEFT JOIN (SELECT NULL::text AS cluster_id, NULL::int AS boyut) s ON FALSE")
        kart = ("LEFT JOIN cluster_cards_reddit k ON k.cluster_id = p.kume"
                if tablo_var(cur, "cluster_cards_reddit") else "LEFT JOIN (SELECT NULL::text AS cluster_id) k ON FALSE")
        rs = "a.secim = 'kume_rastgele'" if kolon_var(cur, "actors", "secim") else "FALSE"
        cur.execute(f"""WITH p AS (SELECT a.cluster_id AS kume, a.dataset_source AS kaynak,
                                          COUNT(DISTINCT a.actor_id) FILTER (WHERE NOT ({rs})) AS pilot,
                                          COUNT(DISTINCT a.actor_id) FILTER (WHERE {rs}) AS rastgele,
                                          COUNT(c.content_id) AS icerik
                                   FROM actors a LEFT JOIN contents c USING (actor_id)
                                   WHERE a.cluster_id IS NOT NULL GROUP BY 1, 2)
                       SELECT p.kume, p.kaynak, s.boyut, p.pilot, p.rastgele, p.icerik, (k.cluster_id IS NOT NULL)
                       FROM p {tam} {kart}
                       ORDER BY s.boyut DESC NULLS LAST, p.pilot DESC LIMIT 40""")
        print("küme | kaynak | tam küme hesap | pilot hesap | rastgele hesap | DB içerik | kart var")
        for r in cur.fetchall():
            print(" | ".join(map(str, r)))
    else:
        kanit = kume_kaniti(cur, arg.kume_id)
        print(json.dumps(kanit, ensure_ascii=False, indent=1, default=str))
        if arg.llm:
            print("\n=== LLM RAPORU ===\n" + ollama_rapor(kanit, arg.model))
    cur.close(); conn.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
