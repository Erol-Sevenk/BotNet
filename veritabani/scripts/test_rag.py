"""rag.py testleri: ağsız, veritabanısız. Çalıştır: py -m pytest veritabani/scripts/test_rag.py -q"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rag

PAKET = {
    "surum": 2, "kume": "rd_k5_1", "kaynak": "reddit",
    "tam_kume": {"hesap_sayisi": 356,
                 "kart": {"n_hesap": 356, "link_atan_hesap_orani": 0.135, "alan_adi_ilk5": ["a.xyz", "b.io"]},
                 "tehdit": {"kara_link": 12, "kara_hesap": 48, "kara_hesap_orani": 0.135}},
    "hazir_oranlar": {"kara_hesap_orani_yuzde": 13.5, "pilot_kapsama_yuzde": 15.2},
    "kanit_pasajlari": [{"content_id": "c_1", "metin": "free airdrop 2026 claim"}],
    "notlar": [],
}
IYI = {"topluluk": "Airdrop paylaşan, 356 hesaplık bir küme.",
       "lehine": [{"iddia": "Hesapların %13,5'i link atıyor.", "kaynak": "tam_kume.kart.link_atan_hesap_orani"},
                  {"iddia": "Kara listede 12 link var.", "kaynak": "tam_kume.tehdit.kara_link"}],
       "aleyhine": [{"iddia": "Örnek metin sıradan.", "kaynak": "c_1"}],
       "seviye": "orta", "gerekce": "Kara listeye giden 48 hesap var ama merkezilik kanıt değil."}


def cikti(**d):
    c = copy.deepcopy(IYI); c.update(d)
    return json.dumps(c, ensure_ascii=False)


def test_dogru_cikti_gecer():
    assert rag.dogrula(PAKET, cikti()) == []


def test_yuzde_ve_ondalik_biçimleri():
    for yazim in ("%13,5", "13.5%", "0,135", "yüzde 14", "13,5"):
        c = cikti(gerekce=f"Oran {yazim} civarında.")
        assert rag.dogrula(PAKET, c) == [], yazim


def test_uydurma_sayi_yakalanir():
    h = rag.dogrula(PAKET, cikti(gerekce="Kümede 777 hesap kara listede."))
    assert any("777" in x for x in h)


def test_kucuk_tam_sayi_ve_yil_serbest():
    assert rag.dogrula(PAKET, cikti(topluluk="3 ana tema, 2026 kampanyası.")) == []


def test_gecersiz_kaynak_yakalanir():
    c = json.loads(cikti()); c["lehine"][0]["kaynak"] = "tam_kume.kart.yok_boyle_alan"
    c["aleyhine"][0]["kaynak"] = "c_999"
    h = rag.dogrula(PAKET, json.dumps(c))
    assert len(h) == 2 and all("kaynak" in x for x in h)


def test_sema_hatalari():
    assert rag.dogrula(PAKET, "bu json değil")
    assert any("seviye" in x for x in rag.dogrula(PAKET, cikti(seviye="kritik")))
    assert any("lehine" in x for x in rag.dogrula(PAKET, cikti(lehine=[{"iddia": "x"}])))
    assert rag.dogrula(PAKET, "```json\n" + cikti() + "\n```") == []   # kod çiti toleransı


def test_yasak_alan():
    assert rag.yasak_alan_kontrol(PAKET) == []
    kirli = copy.deepcopy(PAKET)
    kirli["tam_kume"]["kart"]["is_bot"] = 1
    kirli["tam_kume"]["tehdit"]["s_url_tekrar"] = 0.3
    kirli["kanit_pasajlari"][0]["label"] = "bot"
    yollar = rag.yasak_alan_kontrol(kirli)
    assert len(yollar) == 3
    for ad in ("bot_skoru_t22_v2", "bot_olasilik_model", "supheli_orani", "split", "skor"):
        assert rag.yasak_alan_kontrol({"a": {ad: 1}}), ad


def test_yeniden_sorma_akisi():
    cagrilar = []

    def sahte(metin):
        cagrilar.append(metin)
        return (cikti(gerekce="777 hesap") if len(cagrilar) == 1 else cikti()), {"girdi_token": 1}

    r = rag.uret(PAKET, sahte)
    assert r["dogrulama"] == "gecti" and r["deneme"] == 2 and len(cagrilar) == 2
    assert "777" in cagrilar[1] and "DOĞRULAMA HATALARI" in cagrilar[1]


def test_iki_kez_hatali_basarisiz_ve_onbellek(tmp_path):
    n = []

    def kotu(metin):
        n.append(1)
        return cikti(gerekce="777 hesap")

    log = tmp_path / "k.jsonl"
    r = rag.uret(PAKET, kotu, str(tmp_path / "on"), str(log))
    assert r["dogrulama"] == "basarisiz" and len(n) == 2
    rag.uret(PAKET, kotu, str(tmp_path / "on"), str(log))
    assert len(n) == 2   # ikinci koşu tamamen önbellekten
    assert len(log.read_text().splitlines()) == 2


def test_ilk_denemede_gecer():
    r = rag.uret(PAKET, lambda m: cikti())
    assert r["dogrulama"] == "gecti" and r["deneme"] == 1


def test_parquet_yok_not_duser(tmp_path):
    p = rag.paket(None, "t1", "t22", str(tmp_path))
    assert p["tam_kume"] == {} and p["kanit_pasajlari"] == [] and any("bulunamadı" in n for n in p["notlar"])
    assert rag.yasak_alan_kontrol(p) == []
