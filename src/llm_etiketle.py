"""Altın set LLM paketlerini Claude / Gemini / GLM / Qwen / DeepSeek'e verir, CSV cevapları kaydeder (plan: docs/plans/2026-11-29-llm-dort-etiketci.md).

Modelin önünde yalnız paket, araç yok: Claude `claude -p` (proje dışı boş geçici klasör, global ayar / CLAUDE.md / hook yok);
GLM ve Qwen Alibaba Model Studio, DeepSeek kendi API'si (OpenAI uyumlu; paket tek mesaj; anahtarlar ortamda ya da .env'de);
Gemini doğrudan Gemini API'si (gemini-4-argon; GEMINI_API_KEY ortamda ya da .env'de; kişisel hesapla CLI artık çalışmıyor).
Cevap paketteki kart listesine karşı denetlenir (gold_set.llm_oku); sorunluysa bir kez yeni oturumla yeniden sorulur.
Var olan cevap atlanır. Gemini'nin 2026-11-20 denemesi Antigravity'de elle yapıldı (cevap/gemini_antigravity/).

Kullanım (yerelde; claude kurulu):
    python src/llm_etiketle.py <llm klasörü> --model claude glm qwen --paket deneme
    python src/llm_etiketle.py <llm klasörü> --model glm --paket ana      # ana_01 … ana_12
Modeller ayrı süreçlerde paralel çalıştırılabilir (her biri kendi cevap/<model>/ klasörüne yazar); --paralel N aynı modelin N paketini birlikte gönderir.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import gold_set as g
from collect_feeds import env  # proje .env okuyucusu

MODELLER = {
    "claude": ("claude", "claude-opus-5-5"),
    "glm": ("modelstudio", "glm-5.3"),
    "qwen": ("modelstudio", "qwen3.8-max-0902"),  # sabit sürüm (takma ad qwen3.8-max değişebilir)
    "gemini": ("gemini", "gemini-4-argon"),  # Antigravity'deki "Argon 4" ile aynı model
    "deepseek": ("deepseek", "deepseek-v4-pro"),
}
# Alibaba Model Studio (uluslararası, OpenAI uyumlu; QWEN_API_KEY): araç tanımı yok, paket tek kullanıcı mesajı.
# Önce OpenCode (-f eki kesiyordu), sonra Fireworks (hesap askıya alındı) denendi (plan, 2026-11-29).
# OpenAI uyumlu sağlayıcılar: (adres, .env anahtar adı)
OPENAI_UYUMLU = {"modelstudio": ("https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions", "QWEN_API_KEY"),
                 "deepseek": ("https://api.deepseek.com/chat/completions", "DEEP_SEEK_API_KEY")}
MAX_TOKENS = 65536  # düşünme + 25–30 satır CSV (GLM denemede 32768 yetmedi: 29–33 bin düşünme)
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
SURE = 1800  # sn, çağrı başına
BOSTA = 180  # sn: akışta bu kadar veri gelmezse bağlantı asılı sayılır (GLM akışsız istekte 30 dk asılı kaldı)
KAYIT_KILIDI = threading.Lock()


def kart_listesi(paket: str) -> list[str]:
    m = re.search(r"Bu paketteki kartlar \((\d+)\): ([^\n]+?)\. Çıktıda", paket)
    nolar = [s.strip() for s in m.group(2).split(",")]
    assert len(nolar) == int(m.group(1)), "paketteki kart sayısı listeyle uyuşmuyor"
    return nolar


def csv_cikar(metin: str) -> str:
    """Son ``` bloğu (varsa), yoksa metnin tamamı."""
    bloklar = re.findall(r"```[a-zA-Z]*\n(.*?)```", metin, flags=re.S)
    return (bloklar[-1] if bloklar else metin).strip() + "\n"


def post(url: str, headers: dict, govde: dict) -> dict:
    istek = urllib.request.Request(url, method="POST", headers={**headers, "Content-Type": "application/json"},
                                   data=json.dumps(govde).encode("utf-8"))
    try:
        with urllib.request.urlopen(istek, timeout=SURE) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(str(e))


def akis(url: str, headers: dict, govde: dict) -> tuple[str, str | None, dict | None, str | None]:
    """OpenAI uyumlu akışlı (SSE) istek: bağlantı canlı kalır, BOSTA sn sessizlik = hata. Düşünme metni atılır.
    Döner: (cevap metni, finish_reason, usage, model)."""
    istek = urllib.request.Request(url, method="POST", headers={**headers, "Content-Type": "application/json"},
                                   data=json.dumps({**govde, "stream": True, "stream_options": {"include_usage": True}}).encode("utf-8"))
    metin, bitis, usage, model, t0 = [], None, None, None, time.time()
    try:
        with urllib.request.urlopen(istek, timeout=BOSTA) as r:  # timeout her okuma için: sessizlik sınırı
            for satir in r:
                if time.time() - t0 > SURE:
                    raise RuntimeError(f"{SURE} sn'de bitmedi")
                satir = satir.decode("utf-8").strip()
                if not satir.startswith("data:") or satir == "data: [DONE]":
                    continue
                o = json.loads(satir[5:])
                usage, model = o.get("usage") or usage, o.get("model") or model
                for c in o.get("choices") or []:
                    metin.append((c.get("delta") or {}).get("content") or "")
                    bitis = c.get("finish_reason") or bitis
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise RuntimeError(f"bağlantı: {e}")
    return "".join(metin), bitis, usage, model


def sor(model: str, paket_yolu: Path) -> tuple[str, dict]:
    arac, ad = MODELLER[model]
    paket = paket_yolu.read_text(encoding="utf-8")
    if arac == "gemini":
        anahtar = os.environ.get("GEMINI_API_KEY") or env("GEMINI_API_KEY")
        if not (ad and anahtar):
            sys.exit("GEMINI_API_KEY gerekli (ortam ya da .env)")
        o = post(GEMINI_URL.format(ad), {"x-goog-api-key": anahtar},
                 {"contents": [{"role": "user", "parts": [{"text": paket}]}],
                  "generationConfig": {"maxOutputTokens": MAX_TOKENS}})
        c = (o.get("candidates") or [{}])[0]
        if c.get("finishReason") != "STOP":
            raise RuntimeError(f"cevap yarım / engellendi: {c.get('finishReason')} {o.get('promptFeedback', '')}")
        metin = "".join(p.get("text", "") for p in c.get("content", {}).get("parts", []) if not p.get("thought"))
        return metin, {"usage": o.get("usageMetadata"), "model": o.get("modelVersion", ad)}
    if arac in OPENAI_UYUMLU:
        url, ad_env = OPENAI_UYUMLU[arac]
        anahtar = os.environ.get(ad_env) or env(ad_env) or sys.exit(f"{ad_env} gerekli (ortam ya da .env)")
        metin, bitis, usage, m = akis(url, {"Authorization": f"Bearer {anahtar}"},
                                      {"model": ad, "max_tokens": MAX_TOKENS, "messages": [{"role": "user", "content": paket}]})
        if bitis != "stop":
            raise RuntimeError(f"cevap yarım: finish_reason={bitis}")
        return metin, {"usage": usage, "model": m or ad}
    exe = shutil.which(arac) or sys.exit(f"{arac} bulunamadı")
    with tempfile.TemporaryDirectory(prefix="llm_etiket_") as d:
        # proje dışı boş klasör; araç yok, global ayar / CLAUDE.md / hook yok
        r = subprocess.run([exe, "-p", "--tools", "", "--setting-sources", "", "--no-session-persistence",
                            "--model", ad, "--output-format", "json"],
                           input=paket, cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=SURE)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:] or r.stdout[-500:])
    o = json.loads(r.stdout)
    if o.get("is_error"):
        raise RuntimeError(str(o.get("result"))[:500])
    return o["result"], {"usage": o.get("usage"), "model": ad}


def calistir(llm: Path, model: str, paket_adi: str) -> dict:
    paket_yolu = llm / f"{paket_adi}.txt"
    hedef = llm / "cevap" / model / f"{paket_adi}.csv"
    if hedef.exists():
        return {"paket": paket_adi, "durum": "var, atlandı"}
    hedef.parent.mkdir(parents=True, exist_ok=True)
    beklenen = kart_listesi(paket_yolu.read_text(encoding="utf-8"))
    for deneme in (1, 2):
        t0 = time.time()
        kayit = {"paket": paket_adi, "deneme": deneme, "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            metin, meta = sor(model, paket_yolu)
        except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            kayit |= {"durum": "hata", "hata": str(e)[:500], "sure_sn": round(time.time() - t0)}
            sorun = None
        else:
            gecici = hedef.with_suffix(".tmp")
            gecici.write_text(csv_cikar(metin), encoding="utf-8")
            _, sorun = g.llm_oku([gecici], beklenen)
            kayit |= meta | {"sure_sn": round(time.time() - t0), "sorun": sorun}
            if not any(sorun.values()):
                gecici.replace(hedef)
                kayit["durum"] = "tamam"
            else:
                gecici.replace(hedef.with_suffix(".hatali.csv"))
                kayit["durum"] = "sorunlu"
        with KAYIT_KILIDI, open(hedef.parent / "kayit.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        if kayit["durum"] == "tamam":
            return kayit
    return kayit


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("llm", type=Path, help="06_Etiketleme/llm klasörü")
    ap.add_argument("--model", nargs="+", choices=list(MODELLER), required=True)
    ap.add_argument("--paket", choices=["deneme", "ana"], required=True)
    ap.add_argument("--paralel", type=int, default=1, help="aynı anda gönderilen paket (model başına)")
    x = ap.parse_args()
    paketler = ["deneme"] if x.paket == "deneme" else sorted(p.stem for p in x.llm.glob("ana_*.txt"))

    def bir(model, p):
        k = calistir(x.llm, model, p)
        print(model, p, k["durum"], k.get("sure_sn", ""), k.get("hata", "") or {a: b for a, b in (k.get("sorun") or {}).items() if b},
              flush=True)

    for model in x.model:
        with ThreadPoolExecutor(x.paralel) as ex:
            list(ex.map(lambda p: bir(model, p), paketler))
    return 0


if __name__ == "__main__":
    sys.exit(main())
