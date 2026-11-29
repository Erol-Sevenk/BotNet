# Plan — Altın set: dört LLM etiketçi, insan etiketçisiz ana tur (2026-11-29)

**Durum:** Onaylandı (Faruk, 2026-11-29). Önceki: [LLM etiketçi (Gemini)](2026-11-20-llm-etiketci.md) — ana tur yapılmadan bu planla değişti. Üst planlar: [altın set](2026-11-06-altin-set.md), [defter](2026-11-19-altin-set-defteri.md). Kılavuz: 0.4 (paketlerdeki metin; değişmez).

## Karar
- Faruk ana turu etiketlemez (zaman). Etiketçiler: **Claude**, **Gemini**, **GLM**, **Qwen**, **DeepSeek** (2026-11-29 eklendi), her biri 293 kartın hepsi.
- İnsan çapası yalnız **deneme turu** (30 kart: Faruk + insan etiketçi 2, kılavuz 0.3). Her model denemede Faruk'la **ikili kappa ≥ 0,6** almadan ana tura girmez.
- Son etiket: **çoğunluk** (bir etiket, katılan model sayısının yarısından fazla oy: 5 modelde ≥ 3, 4 modelde ≥ 3). Çoğunluk yoksa uzlaşma sayfası; o kartlara **yalnız Faruk** karar verir (modellerin etiket ve notları yanında).
- Çin modelleri: sorun yok (Faruk). GLM ve Qwen Fireworks AI üzerinden (OpenCode).
- Rapor sınırlılığı: ana turda insan etiketçi yok; insanla ölçülen tek uyum 30 deneme kartı. Sonuçlar hem tüm set hem çoğunluğun tam uyuştuğu (4/4) kartlar için.

## Çalışma ortamı (her model için aynı kural: önünde yalnız paket)
| Model | Araç | Nasıl |
|---|---|---|
| Claude | Claude Code, `claude -p` | proje dışı boş klasör, `--tools ""` (araç yok), `--setting-sources ""` (global CLAUDE.md / hook / plugin yok), oturum saklanmaz; paket stdin'den |
| GLM, Qwen | OpenCode, `opencode run --pure` | proje dışı boş klasör, `opencode.json` ile bütün araçlar kapalı + izinler `deny`, `OPENCODE_DISABLE_CLAUDE_CODE=1`; paket ek (`-f`) |
| Gemini | Antigravity (elle) | proje dışı boş workspace, her paket yeni sohbet, bilgi / bellek kapalı; deneme 2026-11-20'de yapıldı, aynı model (Argon 4) |

- Model sürümleri sabit (router / "latest" değil): Claude `claude-opus-5-5`, GLM `fireworks-ai/accounts/fireworks/models/glm-5p3`, Qwen `fireworks-ai/accounts/fireworks/models/qwen3p8-max`.
- 2026-11-29 doğrulandı: iki CLI'da da global talimatlar yüklenmiyor; OpenCode'da araç çağrısı yapılamıyor, ek dosya tam okunuyor.

## Adımlar
1. `src/llm_etiketle.py` (yerelde; CLI'lar burada): paket × model döngüsü, her çağrı yeni geçici boş klasörde; cevaptan CSV çıkarır, `llm_oku` ile denetler (paketteki kart listesine karşı), sorunluysa bir kez yeniden sorar; `cevap/<model>/<paket>.csv` + `cevap/<model>/kayit.jsonl` (model, tarih, token, deneme sayısı). Var olan cevabı atlar.
2. Gemini'nin deneme cevabı `cevap/deneme.csv` → `cevap/gemini/deneme.csv`.
3. Deneme: Claude, GLM, Qwen → defter 12 L (deneme): her model için Faruk ve insan 2 ile kappa; eşik.
4. Ana: geçen modeller 12 paket (Claude / GLM / Qwen betikle, Gemini elle) → L (ana): `g.coklu` → Fleiss kappa (5 sınıf, ikili), çift kappa, dağılım, oylar → `llm_ana_oylar.csv`, `uyum_ana_llm.json`; çoğunluksuz kartlar için uzlaşma sayfası.
5. Faruk uzlaşma sayfasını doldurur → C: `g.son(eslesme, oylar, uzlasma, …)` → `etiket.parquet`, `sonuc.json`.
6. Belgeler: sözlük §7.9, eski LLM planına yönlendirme, defter açıklamaları. Kılavuz §6 paket metninde olduğu için ana tur bitene kadar değişmez; sonra sürüm notuyla.

## İlerleme
- 2026-11-29 Plan onaylandı. Faruk: modelleri Claude Code çalıştırır, ana tur dahil.
- ✅ `llm_etiketle.py`, `gold_set.coklu` / `fleiss` / çok etiketçili `son`, defter 12 L / uzlaşma / C, sözlük §7.9; Gemini deneme cevabı `cevap/gemini/`.
- Deneme (Faruk–model ikili kappa; insan 2 ile; 28–29 kart): Gemini 0,845 / 0,713 (2026-11-20, yeniden hesap aynı), **Claude 0,764 / 0,638 → geçti**. Faruk–insan 2 0,773.
- ⚠️ GLM, Qwen: OpenCode `-f` eki kesiyor (model ~18–22 bin token gördü, paket ~69 bin; Claude tamamını gördü) → cevap boş / eksik, GLM ayrıca kalan satırları okumaya çalıştı (araç çağrısı reddedildi). OpenCode ile yapılamaz.
- GLM, Qwen → doğrudan Fireworks API (Faruk onayı); paket tek kullanıcı mesajı, araç tanımı yok.
- Gemini: CLI kişisel hesabı artık kabul etmiyor ("migrate to Antigravity") → Gemini API (AI Studio, faturalı; Faruk onayı). Model Argon 4 olmayacak → deneme yeniden; Antigravity denemesi `cevap/gemini_antigravity/` (karşılaştırma için).
- Deneme (Fireworks / Gemini API): **GLM 0,845 / 0,713**, **Qwen 0,680 / 0,563**, **Gemini API (`gemini-4-argon`, Antigravity'deki Argon 4) 0,746 / 0,615** → dördü de geçti. GLM ilk denemede 32.768 çıktı sınırına takıldı (düşünme ~29 bin) → `MAX_TOKENS` 65.536. `llm_oku`: tırnaksız virgüllü not artık nota eklenir (Gemini cevabında çöküyordu).
- ✅ Claude ana tur: 293 kart, denetim temiz; normal 190, koordineli 85, dolandirici 9, karar_yok 8, otomatik_zararsiz 1.
- ✅ Gemini ana tur: 293 kart, denetim temiz; normal 180, koordineli 104, karar_yok 5, dolandirici 3, otomatik_zararsiz 1. Claude–Gemini ikili kappa 0,861, 5 sınıf 0,822, uyum %91,1.
- ⛔ GLM, Qwen ana tur: Fireworks hesabı askıya alındı (HTTP 412, aylık harcama sınırı / fatura); cevap yazılmadı.
- GLM, Qwen → **Alibaba Model Studio (uluslararası, OpenAI uyumlu; `QWEN_API_KEY`)** (Faruk, 2026-11-29): `glm-5.3`, `qwen3.8-max-0902` (Fireworks'tekiyle aynı modeller). Sağlayıcı değişti → deneme yeniden; Fireworks denemeleri `cevap/glm_fireworks/`, `cevap/qwen_fireworks/`. DeepSeek anahtarı eklendi ama planda DeepSeek etiketçi yok.
- DeepSeek eklendi (Faruk, 2026-11-29): `deepseek-v4-pro`, DeepSeek API (`DEEP_SEEK_API_KEY`); beşinci etiketçi, aynı deneme eşiği.
- Deneme (Model Studio / DeepSeek API): **GLM 0,845 / 0,713 → geçti** (Fireworks ile aynı); **DeepSeek 0,593 / 0,486 → eşik altı** (normal 24, koordineli 5, dolandirici 1; tek çalıştırma). Kural gereği ana tura girmez; eşiği yakalamak için yeniden çalıştırma yapılmaz. **Faruk kararı (2026-11-29): DeepSeek ana tura alınmaz**; deneme sonucu raporda "eşik altı" olarak geçer. Ana tur dört model (Claude, Gemini, GLM, Qwen) → çoğunluk ≥ 3 oy.
- GLM ana tur (Model Studio) ilk denemede `ana_01`'de 30 dk asılı kaldı (denemede ~100 token/sn → üretim değil bağlantı). Akışsız istekte uzun düşünme sırasında bağlantıdan veri akmıyor. Çözüm: OpenAI uyumlu sağlayıcılarda akışlı istek (SSE), 180 sn sessizlik = hata ve yeniden deneme; `--paralel N`. Süreç durduruldu, cevap yazılmamıştı.
- ✅ GLM ana tur (akışlı, 4 paralel; paket 3–9,5 dk): 293 kart, denetim temiz; normal 171, koordineli 107, dolandirici 11, karar_yok 3, otomatik_zararsiz 1.
- ✅ Üç model birlikte (yerel `g.coklu`): **Fleiss kappa 5 sınıf 0,805, ikili 0,839** (284 kart); çift ikili kappa Claude–Gemini 0,861, Claude–GLM 0,812, Gemini–GLM 0,839. Oy: 3/3 250 kart, 2/3 42, 1/1/1 **1 kart (uzlaşmaya)**. Çoğunluk: normal 181, koordineli 96, dolandirici 9, karar_yok 5, otomatik_zararsiz 1.
- ⏳ Faruk: defter 12 L (deneme, sonra ana) + uzlaşma sayfası (1 kart) → C.
- Qwen deneme (Model Studio, `qwen3.8-max-0902`): **0,593 / 0,486 → eşik altı** (normal 24, koordineli 6). Aynı model Fireworks'te 0,680 almıştı → aynı modelde çalıştırmalar arası fark ~0,09; 28 kartlık eşik kararı gürültülü. **Faruk kararı (2026-11-29): Qwen ana tura alınmaz** (kural herkese aynı; ana turu yapacak sağlayıcının denemesi sayılır). **Ana tur üç model: Claude, Gemini, GLM → çoğunluk ≥ 2 / 3 oy**; üç farklı etiket çıkan kartlar uzlaşmaya. Raporda Qwen'in iki denemesi (0,680 Fireworks, 0,593 Model Studio) ve eşik kararının gürültüsü yazılır.
- ✅ 2026-11-29 **Altın set tamam** (C, Colab): uzlaşma 1 kart (K276 → koordineli, Faruk). Son dağılım: normal 181, koordineli 97, dolandirici 9, karar_yok 5, otomatik_zararsiz 1. **Şüpheli kuralı (skor ≥ 2) precision 0,906** (53 kart, Wilson 0,797–0,959); tam uyum kartlarında 0,917 (48). Sinyal başına ağırlıklı precision: kopya 0,855, link 0,712, koord 0,248, genç + hızlı 0,153. Rastgele katmanda şüpheli 0 / 99 (üst sınır %3,7). `altin_set/etiket.parquet` + `sonuc.json` Drive'da.
