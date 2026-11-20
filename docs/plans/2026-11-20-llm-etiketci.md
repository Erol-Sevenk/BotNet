# Plan — İkinci etiketçi olarak LLM (Gemini) (2026-11-20)

**Durum:** Onaylandı (Faruk, 2026-11-20). Üst planlar: [altın set](2026-11-06-altin-set.md), [defter](2026-11-19-altin-set-defteri.md). Kılavuz: [0.4](../etiketleme-kilavuzu.md).

## Karar
- Etiketçi 1: Faruk (293 kart). Etiketçi 2: **Gemini (Antigravity, "Argon 4")**, API değil; kart paketleri doğrudan verilir. İnsan ikinci etiketçi bu bağlamdan çıktı; deneme turundaki etiketleri yalnız LLM doğrulamasında kullanılır (onaylı).
- Gemini'nin önünde **yalnız** paket dosyası (kılavuz + prompt + kartlar): repo / proje klasörü açık değil, her paket yeni sohbet. Kart katmanı ve zayıf sinyaller paketlerde yok.
- Gizlilik: maskeli kart metni Google'ın servisine gider → veri kullanım (eğitim) ayarı kapalı; ekip ve danışman bilgilendirilir; raporda yöntem ve sınırlılık notu.

## Adımlar
1. `gold_set.py paketler`: örneklemi yeniden çekip eşlemeyle aynı olduğunu doğrular; kartları düz metne çevirir (HTML kartla aynı içerik ve maskeler). Çıktı `06_Etiketleme/llm/`: `deneme.txt` (30), `ana_01.txt` … `ana_12.txt` (25'er; son paket 18). Her paket kendi başına: prompt + kılavuz 0.4 + kartlar.
2. Prompt (repoda `docs/llm-etiketci-prompt.md`): yalnız kart içeriği, dış bilgi / web / link açma yok, kartlar birbirinden bağımsız, çıktı CSV `kart_no,etiket,guven,not` (paketteki her kart bir satır).
3. `gold_set.py llm_oku`: cevap CSV'lerini okur, denetler (eksik / fazla kart, geçersiz etiket / güven); defter 12'de Etiketçi 2 sayfasına yazan hücre.
4. Deneme: Gemini 30 kart → kappa (Gemini–Faruk, Gemini–insan etiketçi 2, insan–insan 0,773). Eşik: Gemini–Faruk ikili kappa ≥ 0,6; altındaysa yöntem yeniden konuşulur.
5. Ana tur: Faruk 293, Gemini 12 paket → B (`TUR="ana"`).
6. Uzlaşma: Faruk, gerekçe notuyla. Raporda sonuçlar hem tüm set hem yalnız baştan uyuşan kartlar için.
7. Belgeler: altın set planı, kılavuz §6, sözlük §7.9.

## İlerleme
- 2026-11-20 Plan onaylandı. Faruk: insan etiketçi 2 ile paylaşılan kart klasörü ve sayfa paylaşımdan çıkarılacak.
- ✅ 2026-11-20 `paketler`, `card_text`, `llm_oku`, `yeniden_cek`; prompt `docs/llm-etiketci-prompt.md`; defter 12 L bölümü; kılavuz §6; sözlük §7.9.
  - Paketler Drive'a yerelden üretildi (`06_Etiketleme/llm/`): deneme 30 + ana 11 × 25 + 18 = 293; 74–176 bin karakter; eşleme bire bir aynı, `r_` yok; kılavuzun plan linkleri pakette düz metin.
  - `llm_oku` sahte cevapta eksik / fazla / tekrar / geçersiz etiket / geçersiz güveni yakaladı; ``` çitleri ve büyük-küçük harf düzeltiliyor; `uyum` LLM tablosuyla çalışıyor.
- ⏳ Faruk: paylaşımı kapat → Gemini'ye `deneme.txt` → `llm/cevap/deneme.csv` → defter 12 L ikinci hücre (`TUR="deneme"`).
