"""RAG küme raporu: kanıt paketi v2, istem, doğrulayıcı, üretim akışı (LLM enjekte edilir).

Kullanım (LLM'siz):
  py rag.py paket rd_k5_1 [--kaynak reddit|t22] [--rag-dizin data/processed/rag]
  py rag.py dogrula paket.json cikti.json

Mevcut altyapı yeniden kullanılır: hibrit_ara.hibrit_ara / kume_kaniti / tablo_var / kolon_var, pg_ortak.baglan.
Kurallar: etiket/zayıf etiket alanları pakete girmez (yasak_alan_kontrol); sayıları kod hesaplar (hazir_oranlar);
TwiBot'ta metin pasajı YOK; sorgu gömmesi CPU'da (GPU kullanılmaz).
"""
import os

os.environ["CUDA_VISIBLE_DEVICES"] = ""   # GPU kapalı: hibrit_ara.gomme torch.cuda.is_available() -> False -> CPU

import argparse
import hashlib
import json
import math
import re
import sys
import time

PASAJ_MAX = 10
METIN_MAX = 280
SEVIYELER = ("düşük", "orta", "yüksek")
YASAK_TOKEN = {"supheli", "skor", "skoru", "label", "split", "etiket", "etiketli", "olasilik"}
YASAK_ANAHTAR = {"is_bot", "bot_skoru", "bot_olasilik_model"}


# ---------------------------------------------------------------- paket

def _temiz(v):
    """NaN/numpy/dizi -> JSON dostu Python değeri."""
    if hasattr(v, "tolist"):
        v = v.tolist()
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, (list, tuple)):
        return [_temiz(x) for x in v]
    if isinstance(v, dict):
        return {k: _temiz(x) for k, x in v.items()}
    return v


def _yuvarla(v):
    """Ondalıkları 4 anlamlı basamağa indirir (0.7492542423547144 -> 0.7493): token ve rapor okunurluğu."""
    if isinstance(v, float) and not math.isnan(v):
        return float(f"{v:.4g}")
    if isinstance(v, list):
        return [_yuvarla(x) for x in v]
    if isinstance(v, dict):
        return {k: _yuvarla(x) for k, x in v.items()}
    return v


def parquet_satir(dizin, dosya, kume_id):
    """(satir_dict | None, not | None). Dosya/okuyucu yoksa bölüm atlanır, not döner."""
    yol = os.path.join(dizin, dosya)
    if not os.path.exists(yol):
        return None, f"{dosya} bulunamadı ({dizin}); bu bölüm pakette yok."
    try:
        import pandas as pd
        df = pd.read_parquet(yol)
    except Exception as e:
        return None, f"{dosya} okunamadı ({type(e).__name__}); bu bölüm pakette yok."
    s = df[df["cluster_id"].astype(str) == str(kume_id)]
    if s.empty:
        return None, f"{dosya} içinde {kume_id} yok."
    return {k: _temiz(v) for k, v in s.iloc[0].to_dict().items()}, None


def yasak_alan_kontrol(paket):
    """Pakette (iç içe, anahtar adlarında) yasak etiket alanı yollarının listesi; boş = temiz."""
    bulunan = []

    def gez(x, yol):
        if isinstance(x, dict):
            for k, v in x.items():
                a = str(k).lower()
                if a in YASAK_ANAHTAR or a.startswith("s_") or YASAK_TOKEN & set(a.split("_")):
                    bulunan.append(f"{yol}.{k}" if yol else str(k))
                gez(v, f"{yol}.{k}" if yol else str(k))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                gez(v, f"{yol}.{i}")
    gez(paket, "")
    return bulunan


def _liste(v):
    """alan_adi_ilk5 gibi alanlar: liste, JSON metni ya da virgüllü metin olabilir."""
    if v is None:
        return []
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            v = [x for x in re.split(r"[,;|]", v.strip("{}[]")) if x.strip()]
    if not isinstance(v, list):
        v = [v]
    out = []
    for x in v:
        if isinstance(x, dict):   # {"alan_adi": ..., "link": ...} biçimi
            x = next((y for y in x.values() if isinstance(y, str)), None)
        if x:
            out.append(str(x).strip().strip("'\""))
    return out


def _yuzde(a, b):
    return round(100 * a / b, 1) if a is not None and b else None


def _oranlar(tam, kume, rastgele, pilot_n):
    kart, tehdit = tam.get("kart") or {}, tam.get("tehdit") or {}
    n = tam.get("hesap_sayisi") or kart.get("n_hesap") or tehdit.get("n_hesap")
    o = {   # ad uzun ama açık: "kara_hesap_orani" modelce "hesap kara listede" diye okunuyordu (deneme 2026-12-11)
        "kara_listeli_alan_adina_link_paylasan_hesap_yuzde": _yuzde(tehdit.get("kara_hesap") if tehdit else kart.get("kara_hesap"), n),
        "pilot_kapsama_yuzde": _yuzde(pilot_n, n),
    }
    if isinstance(kart.get("link_atan_hesap_orani"), (int, float)):
        o["link_atan_hesap_orani_yuzde"] = round(100 * kart["link_atan_hesap_orani"], 1)
    if rastgele:   # küçük (~10 hesap) ama taraflı olmayan örneklem
        o["rastgele_orneklem_link_atan_yuzde"] = _yuzde(rastgele.get("link", {}).get("link_atan_hesap"), rastgele.get("hesap"))
    return {k: v for k, v in o.items() if v is not None}


KUME_TANIMI = {
    "reddit": ("Küme, Reddit YANIT grafında (kim kime yanıt verdi) iki seviyeli Leiden ile bulundu. Küme = bir "
               "konuşma mahallesi; üyelik kampanya üyeliği değildir (kampanyaya yanıt veren normal hesaplar da kümede olur). "
               "Yanıt grafında merkezilik şüphe göstergesi değildir."),
    "t22": ("Küme, TwiBot-22'nin KOORDİNASYON grafında bulundu: iki hesap arasında kenar = en az 2 ortak link "
            "paylaşımı (co_url ağırlık >= 2; es_zamanli bunun alt kümesi, ilk paylaşımlar <= 776 sn arayla). Yani kümedeki "
            "hesaplar zaten tekrarlı ortak link paylaşımıyla birbirine bağlı; es_zamanli_kenar = 0 koordinasyon yok demek değildir. "
            "Kenar sayısı ic_kenar, yoğunluk = ic_kenar / olası çift sayısı."),
}
ALAN_ACIKLAMA = {
    "kara_hesap": "MetaMask oltalama kara listesindeki bir alan adına en az bir link paylaşmış hesap sayısı (hesabın kendisi listede değildir).",
    "kara_link": "Kümenin paylaştığı, MetaMask kara listesiyle eşleşen TEKİL link (URL) sayısı.",
    "kara_hesap_orani": "kara_hesap / n_hesap (0-1).",
    "kara_listeli_alan_adina_link_paylasan_hesap_yuzde": "kara_hesap / n_hesap, yüzde.",
    "riskli_alan_adlari": "Kara listeli alan adları; hesap = o alan adına link paylaşan hesap sayısı.",
    "tek_icerik_orani": "Veri döneminde yalnız 1 içeriği olan hesapların payı (Reddit'te olağan; kiyas_medyan ile karşılaştır).",
    "baskin_subreddit_payi": "Kümenin içeriklerinin en çok geçtiği subreddit'teki payı (yüksek olması topluluk yapısıdır, şüphe değildir).",
    "link_atan_hesap_orani": "Dış link paylaşmış hesapların payı.",
    "ozgu_alan_adi_ilk5": "Bu kümeye özgü (en çok 3 kümede görülen) alan adları; parantezde paylaşan hesap sayısı.",
    "cekirdek_orani": "Kümeye özgü alan adı paylaşan hesapların payı.",
    "rastgele_orneklem_link_atan_yuzde": "Kümeden rastgele seçilen ~10 hesapta link atanların yüzdesi (küçük örneklem).",
    "pilot_kapsama_yuzde": "Panel pilotunun bu kümeden kapsadığı hesap yüzdesi (pilot taraflı seçildi; yalnız kapsam bilgisi).",
}
_KIYAS = {}


def _pakette_anahtar(d, ad):
    if isinstance(d, dict):
        return ad in d or any(_pakette_anahtar(v, ad) for v in d.values())
    if isinstance(d, list):
        return any(_pakette_anahtar(v, ad) for v in d)
    return False


def _medyanlar(satirlar, atla=()):
    import statistics
    out = {}
    for k in (satirlar[0] if satirlar else {}):
        if k in atla or re.fullmatch(r"(ort|med)_h\d\d", k):
            continue
        v = [x for x in (s.get(k) for s in satirlar) if isinstance(x, (int, float)) and not isinstance(x, bool)
             and not (isinstance(x, float) and math.isnan(x))]
        if v:
            out[k] = round(float(statistics.median(v)), 4)
    return out


def _kiyas_medyan(cur, kaynak, rag_dizin, tam):
    """Tüm kartlı kümelerin medyanı (Reddit 178, TwiBot 759): modelin 'bu oran yüksek mi' diyebilmesi için.
    Yalnız bu paketin kartında/tehdidinde bulunan sayısal alanlar döner."""
    if kaynak not in _KIYAS:
        import pyarrow.parquet as pq
        atla = ("cluster_id", "dataset_source")
        if kaynak == "t22":
            kart = pq.read_table(os.path.join(rag_dizin, "kume_karti_t22.parquet")).to_pylist()
            _KIYAS[kaynak] = {"kart": _medyanlar(kart, atla)}
        else:
            cur.execute("SELECT * FROM cluster_cards_reddit")
            ad = [d.name for d in cur.description]
            kart = [{a: (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v)
                     for a, v in zip(ad, r)} for r in cur.fetchall()]
            tehdit = pq.read_table(os.path.join(rag_dizin, "kume_tehdit_reddit.parquet")).to_pylist()
            _KIYAS[kaynak] = {"kart": _medyanlar(kart, atla), "tehdit": _medyanlar(tehdit, atla)}
    tum = _KIYAS[kaynak]
    return {b: {k: v for k, v in tum.get(b, {}).items() if k in (tam.get(b) or {})} for b in ("kart", "tehdit") if b in tum}


def paket(cur, kume_id, kaynak="reddit", rag_dizin=None, pasaj_sayisi=PASAJ_MAX):
    """Kanıt paketi v2. reddit: DB (cur) + tehdit parquet; t22: yalnız kume_karti_t22 parquet (cur kullanılmaz, pasaj yok)."""
    rag_dizin = rag_dizin or os.path.join("data", "processed", "rag")
    notlar = []
    p = {"surum": 2, "kume": kume_id, "kaynak": kaynak, "tam_kume": {}, "hazir_oranlar": {}, "notlar": notlar}
    rastgele, pilot_n = None, None

    if kaynak == "t22":
        kart, n = parquet_satir(rag_dizin, "kume_karti_t22.parquet", kume_id)
        if kart:
            p["tam_kume"] = {"hesap_sayisi": kart.get("n_hesap"), "kart": kart}
        else:
            notlar.append(n)
        notlar.append("TwiBot: metin pasajı yok (tweet metni ekip dışına çıkamaz); kanıt yalnız toplu sayılar ve alan adları.")
        p["kanit_pasajlari"] = []
    else:
        from hibrit_ara import kume_kaniti
        kanit = kume_kaniti(cur, kume_id)
        p["tam_kume"] = kanit["tam_kume"]
        rastgele = kanit.get("rastgele_orneklem")
        pilot_n = (kanit.get("pilot_alt_kumesi") or {}).get("hesap")
        tehdit, n = parquet_satir(rag_dizin, "kume_tehdit_reddit.parquet", kume_id)
        if tehdit:
            p["tam_kume"]["tehdit"] = tehdit
        else:
            notlar.append(n)
        p["kanit_pasajlari"] = _pasajlar(cur, kume_id, p["tam_kume"], pasaj_sayisi, notlar)

    # sızıntı emniyeti: kart/tehdit/özet içinde etiket sütunu geldiyse at (hata vermek yerine kaydet)
    for bolum in ("kart", "tehdit"):
        d = p["tam_kume"].get(bolum)
        if isinstance(d, dict):
            at = [k for k in d if yasak_alan_kontrol({k: 0})]
            for k in at:
                del d[k]
            if at:
                notlar.append(f"{bolum}: yasak sütunlar paketten çıkarıldı: {', '.join(at)}")
    p["tam_kume"] = _yuvarla(p["tam_kume"])
    p["hazir_oranlar"] = _oranlar(p["tam_kume"], kume_id, rastgele, pilot_n)
    p["kume_tanimi"] = KUME_TANIMI[kaynak]
    p["alan_aciklamalari"] = {k: v for k, v in ALAN_ACIKLAMA.items() if _pakette_anahtar(p, k)}
    try:
        p["kiyas_medyan"] = _kiyas_medyan(cur, kaynak, rag_dizin, p["tam_kume"])
    except Exception as e:   # kıyas yoksa paket yine kullanılabilir; not düş
        notlar.append(f"Kıyas medyanı hesaplanamadı: {e}")
    kalan = yasak_alan_kontrol(p)
    if kalan:
        raise ValueError(f"Pakette yasak alan: {kalan}")
    return p


def _pasajlar(cur, kume_id, tam, k, notlar):
    from hibrit_ara import hibrit_ara, kolon_var
    kart = tam.get("kart") or {}
    alanlar = _liste(kart.get("ozgu_alan_adi_ilk5")) + _liste(kart.get("alan_adi_ilk5"))
    sorgu = " ".join(dict.fromkeys(alanlar))   # tekrarsız, sıra korunur
    if not sorgu:
        notlar.append("Kartta alan adı yok; pasaj sorgusu kurulamadı.")
        return []
    if not kolon_var(cur, "actors", "secim"):
        notlar.append("actors.secim yok; pasaj yok (yalnız rastgele örneklem hesaplarından alınır).")
        return []
    cur.execute("SELECT actor_id FROM actors WHERE cluster_id = %s AND secim = 'kume_rastgele'", (kume_id,))
    aktorler = [r[0] for r in cur.fetchall()]
    if not aktorler:
        notlar.append("Kümede kume_rastgele hesap yok; pasaj yok.")
        return []
    return [{"content_id": s["content_id"], "metin": (s["metin"] or "")[:METIN_MAX]}
            for s in hibrit_ara(cur, sorgu, k=k, aktorler=aktorler)]


# ---------------------------------------------------------------- istem

TALIMAT = """Sen bir sosyal ağ analistisin. Aşağıda bir hesap kümesinin ETİKETSİZ kanıt paketi (JSON) var.
Bölümler: kume_tanimi (kümenin hangi grafta, neye göre kurulduğu — önce bunu oku), tam_kume (kümenin TAMAMI;
esas kanıt), hazir_oranlar (kodla hesaplanmış oranlar), kiyas_medyan (aynı alanların TÜM kümelerdeki medyanı),
alan_aciklamalari (alanların anlamı), kanit_pasajlari (kümenin rastgele seçilmiş hesaplarından içerik örnekleri;
TwiBot'ta yok), notlar.
Bir oranı şüphe kanıtı saymadan önce kiyas_medyan ile karşılaştır: medyana yakın değer olağandır, lehine kanıt değildir.
Alanları alan_aciklamalari'ndaki anlamıyla kullan.
Görev: Türkçe, kısa bir analist değerlendirmesi üret. ÇIKTI YALNIZ şu JSON olsun (başka metin, markdown yok):
{"topluluk": "kümenin ne tür bir topluluk gibi göründüğü, 2-3 cümle",
 "lehine": [{"iddia": "koordineli/şüpheli davranış lehine kanıt", "kaynak": "..."}],
 "aleyhine": [{"iddia": "aleyhine kanıt veya masum açıklama", "kaynak": "..."}],
 "seviye": "düşük|orta|yüksek",
 "gerekce": "tek cümle gerekçe"}
"kaynak": iddianın dayandığı pasajın content_id'si ya da paketteki alan yolu (ör. "tam_kume.kart.link_atan_hesap_orani",
"hazir_oranlar.kara_hesap_orani_yuzde"). Pakette çözülmeyen kaynak geçersizdir.
Kurallar: Pakette olmayan bilgi uydurma. Yalnız pakette yazan sayıları kullan; kendin oran/bölme hesaplama,
"hazir_oranlar"ı kullan. Kesin "bot" hükmü verme; bu bir ön değerlendirmedir. Küme üyeliği kampanya üyeliği
değildir (kampanyaya yanıt veren normal hesaplar da olabilir). Merkezilik (PageRank, derece) tek başına koordinasyon
kanıtı değildir; "merkezi kontrol" yorumu yapma. Pilot hesaplar şüpheli ağırlıklı seçildiği için TARAFLIDIR:
pilot_kapsama_yuzde yalnız kapsamı gösterir, pilot sayılarını kümeye genelleme. Rastgele örneklem küçüktür
(~10 hesap); kesin sonuç gibi sunma. Bölümleri karıştırma; pakette olmayan karşılaştırma yazma.

KANIT PAKETİ:
"""


# v2.2 (hakem incelemesi 2026-12-11): yalnız Reddit. TwiBot istemi değişmez (v2.1 raporları ve önbelleği geçerli kalır).
# Kümeyi kuran yanıt grafından türeyen alanlar + Reddit'te olağan tek_icerik_orani: lehine kaynak olamaz.
LEHINE_YASAK = {"reddit": {"ic_kenar", "ort_derece", "yogunluk", "karsilikli_orani", "kumelenme", "ic_kenar_orani",
                           "hub_payi", "tek_icerik_orani"}}
KARA_TAVAN_YUZDE = 10   # kara listeli alan adına link paylaşan hesap payı bunun altındaysa seviye en fazla 'orta'
REDDIT_KURAL = f"""
Reddit'e özel ek kurallar (doğrulayıcı ilk üçünü denetler):
- Şu alanlar "lehine" kaynağı OLAMAZ, çünkü kümeyi kuran yanıt grafının ürünüdür ya da Reddit'te olağandır:
  {", ".join(sorted(LEHINE_YASAK["reddit"]))}. Bunları yalnız "topluluk" betimlemesinde ya da "aleyhine" kullanabilirsin.
- hazir_oranlar.kara_listeli_alan_adina_link_paylasan_hesap_yuzde {KARA_TAVAN_YUZDE}'un altındaysa seviye en fazla "orta".
- "kaynak" tam olarak bir content_id ya da bir YAPRAK alanın yolu olmalı (bölüm adı değil; boşluksuz).
- "yüksek" için en az iki bağımsız sinyal gerekir (ör. çok sayıda kara listeli hesap VE pasajlarda birebir kopya metin).
- Payda küçükse (link_sayisi < 20 ya da kara_hesap < 10) oranı güçlü kanıt sayma; bunu belirt.
- Niyet atfetme ("karma kasma", "filtre aşma", "sahte", "yapay etkileşim" yazma); gözlemi yaz (ör. "3 pasajda birebir aynı metin").
  Kısa/tek kelimelik yorumlar tek başına şüphe kanıtı değildir.
"""


def istem(p):
    ek = REDDIT_KURAL if p.get("kaynak") == "reddit" else ""
    return TALIMAT.replace("\nKANIT PAKETİ:\n", ek + "\nKANIT PAKETİ:\n") + json.dumps(p, ensure_ascii=False, indent=1, default=str)


# ---------------------------------------------------------------- doğrulama

_SAYI = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")


def _sayilar(metin):
    """Metindeki sayıların (değer, ondalık_basamak, yuzde_mi, tam_sayi_mi) adayları; belirsiz yazımlar birden çok aday."""
    for m in _SAYI.finditer(metin):
        s = m.group()
        yuzde = metin[m.end():m.end() + 1] == "%" or metin[max(0, m.start() - 1):m.start()] == "%"
        adaylar = []
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):          # 1.234 / 1,234 -> binlik ayracı da olabilir
            adaylar.append((float(re.sub(r"[.,]", "", s)), 0))
        if re.fullmatch(r"\d+([.,]\d+)?", s):
            d = s.replace(",", ".")
            adaylar.append((float(d), len(d.split(".")[1]) if "." in d else 0))
        if adaylar:
            yield s, adaylar, yuzde


def _paket_sayilari(p):
    bulunan = set()

    def gez(x):
        if isinstance(x, bool) or x is None:
            return
        if isinstance(x, (int, float)):
            if not (isinstance(x, float) and math.isnan(x)):
                bulunan.add(float(x))
        elif isinstance(x, str):
            for _, ad, _ in _sayilar(x):
                bulunan.update(v for v, _ in ad)
        elif isinstance(x, dict):
            for k, v in x.items():
                gez(k); gez(v)
        elif isinstance(x, list):
            for v in x:
                gez(v)
    gez(p)
    return bulunan


def _sayi_var(v, d, yuzde, pakette):
    tol = 0.5 * 10 ** -d + 1e-9   # yazılan basamak kadar yuvarlama toleransı
    for q in pakette:
        for a in (q, q * 100, q / 100):   # 0,135 ≈ %13,5 ≈ 13.5
            if abs(v - a) <= tol:
                return True
    return False


_YOK = object()


def _kaynak_deger(p, kaynak):
    """content_id ise pasaj metni, noktalı yolsa paketteki değer; çözülmezse _YOK."""
    for s in p.get("kanit_pasajlari", []):
        if s.get("content_id") == kaynak:
            return s.get("metin", "")
    x = p
    for parca in kaynak.split("."):
        if isinstance(x, dict) and parca in x:
            x = x[parca]
        elif isinstance(x, list) and parca.isdigit() and int(parca) < len(x):
            x = x[int(parca)]
        else:
            return _YOK
    return x


def _kaynak_var(p, kaynak):
    return _kaynak_deger(p, kaynak) is not _YOK


def dogrula(p, cikti_json):
    """Hata listesi (boş = geçti). Denetimler:
    1) JSON şeması: topluluk/gerekce str, seviye ∈ düşük|orta|yüksek, lehine/aleyhine = [{iddia, kaynak}] (str, boş değil).
    2) Her kaynak: kanit_pasajlari'ndaki content_id VEYA noktalı paket yolu (ör. tam_kume.kart.n_hesap) çözülmeli.
    3) iddia/topluluk/gerekce'deki her sayı pakette olmalı. Eşleşme: sayı, yazıldığı basamak kadar yuvarlama
       toleransıyla (0,5*10^-basamak) paketteki bir değere v, 100v ya da v/100'e eşitse geçer
       (0,135 ≈ %13,5 ≈ 13.5; ondalık virgül ve nokta; 1.234 binlik ayraç da sayılır). Serbest geçenler:
       0-10 arası ondalıksız tam sayılar ("3 hesap", "1)" gibi sıra/sözcük sayıları) ve 1990-2100 arası
       4 haneli yıllar. Harf/alt çizgi yanındaki rakamlar (rd_k5_1, content_id) sayı sayılmaz.
    """
    if isinstance(cikti_json, str):
        s = re.sub(r"^\s*```(?:json)?|```\s*$", "", cikti_json.strip(), flags=re.M).strip()
        try:
            c = json.loads(s)
        except ValueError as e:
            return [f"JSON ayrıştırılamadı: {e}"]
    else:
        c = cikti_json
    if not isinstance(c, dict):
        return ["Çıktı bir JSON nesnesi değil."]
    hata = []
    reddit_v22 = p.get("kaynak") == "reddit"
    fazla = set(c) -{"topluluk", "lehine", "aleyhine", "seviye", "gerekce"}
    if fazla:
        hata.append(f"Beklenmeyen alanlar: {sorted(fazla)}")
    metinler = []
    for a in ("topluluk", "gerekce"):
        if not isinstance(c.get(a), str) or not c[a].strip():
            hata.append(f"'{a}' boş olmayan metin olmalı.")
        else:
            metinler.append((a, c[a]))
    if c.get("seviye") not in SEVIYELER:
        hata.append(f"'seviye' {SEVIYELER} değerlerinden biri olmalı: {c.get('seviye')!r}")
    for a in ("lehine", "aleyhine"):
        if not isinstance(c.get(a), list):
            hata.append(f"'{a}' liste olmalı.")
            continue
        for i, m in enumerate(c[a]):
            if not (isinstance(m, dict) and set(m) == {"iddia", "kaynak"}
                    and all(isinstance(m[k], str) and m[k].strip() for k in m)):
                hata.append(f"{a}[{i}] {{'iddia': str, 'kaynak': str}} olmalı.")
                continue
            metinler.append((f"{a}[{i}]", m["iddia"]))
            k = m["kaynak"].strip()
            if not _kaynak_var(p, k):
                hata.append(f"{a}[{i}] kaynak pakette yok: {m['kaynak']!r}")
            elif reddit_v22 and (k != m["kaynak"] or isinstance(_kaynak_deger(p, k), (dict, list))):
                hata.append(f"{a}[{i}] kaynak boşluksuz bir content_id ya da yaprak alan yolu olmalı: {m['kaynak']!r}")
            elif a == "lehine" and k.rsplit(".", 1)[-1] in LEHINE_YASAK.get(p.get("kaynak"), ()):
                hata.append(f"lehine[{i}] kaynağı {k!r} lehine kanıt olamaz (yanıt grafının ürünü ya da olağan alan).")
    kara = (p.get("hazir_oranlar") or {}).get("kara_listeli_alan_adina_link_paylasan_hesap_yuzde")
    if reddit_v22 and c.get("seviye") == "yüksek" and isinstance(kara, (int, float)) and kara < KARA_TAVAN_YUZDE:
        hata.append(f"Kara listeli alan adına link paylaşan hesap payı %{kara} < %{KARA_TAVAN_YUZDE}: seviye en fazla 'orta'.")
    pakette = _paket_sayilari(p)
    for yer, t in metinler:
        for s, adaylar, yuzde in _sayilar(t):
            if any(_sayi_var(v, d, yuzde, pakette) for v, d in adaylar):
                continue
            if all(d == 0 and 0 <= v <= 10 and not yuzde for v, d in adaylar):
                continue
            if all(d == 0 and 1990 <= v <= 2100 for v, d in adaylar):
                continue
            hata.append(f"{yer}: '{s}' sayısı pakette yok.")
    return hata


# ---------------------------------------------------------------- üretim

VERTEX_URL = ("https://aiplatform.googleapis.com/v1/projects/gen-lang-client-0931051363"
              "/locations/global/endpoints/openapi/chat/completions")
VERTEX_MODEL = "google/gemini-4-argon"
_belirtec = {"deger": None, "zaman": 0.0}


def _vertex_belirteci():
    """gcloud ADC erişim belirteci; ~1 saat geçerli, 50 dk'da bir yenilenir (desen: Doğal Dil İşleme src/tvacc/llm.py)."""
    import shutil
    import subprocess
    if _belirtec["deger"] is None or time.time() - _belirtec["zaman"] > 3000:
        gcloud = shutil.which("gcloud") or os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "Google", "Cloud SDK", "google-cloud-sdk", "bin", "gcloud.cmd")
        cikti = subprocess.run([gcloud, "auth", "application-default", "print-access-token"],
                               capture_output=True, text=True, check=True).stdout
        _belirtec.update(deger=cikti.strip().splitlines()[-1], zaman=time.time())
    return _belirtec["deger"]


def vertex_istemci(istem_metni, model=VERTEX_MODEL, max_tokens=8192, zaman_asimi=300):
    """Vertex AI (OpenAI uyumlu uç nokta, global, gcloud ADC). Döner: (metin, kullanim).
    Gövde UTF-8 bayt olarak gönderilir (Git Bash curl'ü Türkçe gövdeyle 503 alıyordu). Plan 4. adım; kota ≤ 1000 çağrı."""
    import urllib.request
    govde = json.dumps({"model": model, "max_tokens": max_tokens, "temperature": 0.2,
                        "messages": [{"role": "user", "content": istem_metni}]}, ensure_ascii=False).encode("utf-8")
    istek = urllib.request.Request(VERTEX_URL, data=govde, headers={
        "Authorization": f"Bearer {_vertex_belirteci()}", "Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as r:
        o = json.load(r)
    u = o.get("usage") or {}
    return o["choices"][0]["message"]["content"], {
        "model": o.get("model", model), "girdi_token": u.get("prompt_tokens"), "cikti_token": u.get("completion_tokens"),
        "toplam_token": u.get("total_tokens")}


def _onbellekli(llm_cagir, metin, onbellek_dizin, kullanim_log):
    h = hashlib.sha256(metin.encode("utf-8")).hexdigest()
    yol = os.path.join(onbellek_dizin, h + ".json") if onbellek_dizin else None
    if yol and os.path.exists(yol):
        return json.load(open(yol, encoding="utf-8"))["yanit"]
    r = llm_cagir(metin)
    yanit, kullanim = r if isinstance(r, tuple) else (r, None)
    if yol:
        os.makedirs(onbellek_dizin, exist_ok=True)
        json.dump({"yanit": yanit, "kullanim": kullanim}, open(yol, "w", encoding="utf-8"), ensure_ascii=False)
    if kullanim_log:   # her gerçek çağrı bir JSONL satırı (önbellek isabeti kaydedilmez)
        with open(kullanim_log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": time.time(), "istem_hash": h, "kullanim": kullanim}, ensure_ascii=False) + "\n")
    return yanit


def uret(p, llm_cagir, onbellek_dizin=None, kullanim_log=None):
    """üret -> doğrula -> hata varsa hata listesiyle BİR kez yeniden sor -> hâlâ hatalıysa dogrulama='basarisiz'.
    llm_cagir(istem_metni) -> yanıt metni ya da (metin, kullanim_dict). Dönen: {rapor, dogrulama, hatalar, deneme}."""
    if yasak_alan_kontrol(p):
        raise ValueError(f"Pakette yasak alan: {yasak_alan_kontrol(p)}")
    ilk = istem(p)
    yanit = _onbellekli(llm_cagir, ilk, onbellek_dizin, kullanim_log)
    hata = dogrula(p, yanit)
    if not hata:
        return {"rapor": _json(yanit), "dogrulama": "gecti", "hatalar": [], "deneme": 1}
    yeniden = (ilk + "\n\nÖNCEKİ YANITIN:\n" + str(yanit) + "\n\nDOĞRULAMA HATALARI:\n- " + "\n- ".join(hata)
               + "\nBu hataları düzelterek aynı JSON biçiminde yeniden yanıtla.")
    yanit2 = _onbellekli(llm_cagir, yeniden, onbellek_dizin, kullanim_log)
    hata2 = dogrula(p, yanit2)
    return {"rapor": _json(yanit2), "dogrulama": "gecti" if not hata2 else "basarisiz",
            "hatalar": hata2, "deneme": 2, "ilk_hatalar": hata}


def _json(yanit):
    try:
        return json.loads(re.sub(r"^\s*```(?:json)?|```\s*$", "", yanit.strip(), flags=re.M)) if isinstance(yanit, str) else yanit
    except ValueError:
        return None


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser()
    alt = ap.add_subparsers(dest="komut", required=True)
    a = alt.add_parser("paket"); a.add_argument("kume_id")
    a.add_argument("--kaynak", choices=["reddit", "t22"], default="reddit")
    a.add_argument("--rag-dizin", default=None)
    b = alt.add_parser("dogrula"); b.add_argument("paket_json"); b.add_argument("cikti_json")
    arg = ap.parse_args()
    if arg.komut == "paket":
        conn = cur = None
        if arg.kaynak == "reddit":
            from pg_ortak import baglan
            conn = baglan(); cur = conn.cursor()
        try:
            print(json.dumps(paket(cur, arg.kume_id, arg.kaynak, arg.rag_dizin), ensure_ascii=False, indent=1, default=str))
        finally:
            if conn:
                cur.close(); conn.close()
    else:
        p = json.load(open(arg.paket_json, encoding="utf-8"))
        hata = dogrula(p, open(arg.cikti_json, encoding="utf-8").read())
        print("GEÇTİ" if not hata else "\n".join(hata))
        sys.exit(1 if hata else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
