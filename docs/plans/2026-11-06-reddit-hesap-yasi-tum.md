# Plan — Reddit Hesap Yaşı: Tüm Yazarlar (2026-11-06)

**Durum:** Onaylandı (Faruk, 2026-11-06). Önceki plan: [2026-10-23-reddit-hesap-yasi.md](2026-10-23-reddit-hesap-yasi.md). Değişen: "yalnız seçili yazarlar" → **tüm yazarlar**.

## Neden tümü
- Tek içerikli yazarlar (102.781) daha şüpheli: içeriği moderasyonla kaldırılanların oranı %15,2 (≥2 içeriklilerde %11,4). "Yeni hesap, tek link" deseni ancak hesap yaşıyla görülür; bu yazarlarda hız hesaplanamasa da yaş tek başına sinyal.
- `yanit` kenarı yazarların %88'ini kapsıyor; yaş bir düğüm özelliği, yarısında eksik kalmasın.
- Maliyet yalnız süre (~5–6 gün); CPU/bellek/ağ önemsiz.

## Değişiklikler — `src/reddit_author_age.py`
- **Sıra:** ≥2 içerikli yazarlar (çoktan aza) → tek içerikli ve dış link paylaşmış ya da içeriği kaldırılmış → kalan tek içerikliler. ≥2 içerikliler ilk ~2,5–3 günde biter, o sonuçlar hemen kullanılabilir.
- **Hız:** istek başına ayrıca 1 sn uyumak yerine iki isteğin başlangıcı arası en az 1 sn (`MIN_INTERVAL`). Yazar başına ~4 sn → ~2,5 sn.
- **Hata:** hatalı yazar sonraki çalıştırmalarda en çok 3 kez yeniden denenir.
- **Yeni veri:** ham dosya listesi değişince (aylık yenileme) yeni yazarlar kendiliğinden sıraya girer; iş yoksa hemen çıkar.
- **Çıktı:** `data/processed/reddit_hesap_yasi.parquet` → Drive `İŞLENMİŞ/reddit_hesap_yasi.parquet` (2 saatte bir ve sonda). Sütunlar: `author_id` (`r_…`, `reddit_parquet.py` ile aynı tuz ve formül), `ilk_yorum`, `ilk_gonderi`, `ilk_etkinlik`, `durum` (`tamam` · `bulunamadi` · `hata`), `sorgu_zamani`. Gerçek ad yalnız yerel önbellekte.
- **Çalıştırma:** Görev Zamanlayıcı, oturum açılınca + saatlik (çalışıyorsa yenisi açılmaz): `src/register_author_age_task.ps1` (Faruk kaydeder).

## Kullanım notu (veri sözlüğü)
- Vekil = Reddit genelindeki ilk etkinlik, açılış tarihi değil (hesap açılıp uzun süre kullanılmamış olabilir).
- Zayıf etiket sinyali olarak kullanılıyorsa modele özellik olarak verilmez (döngüsellik kuralı) — hangisi olacağı zayıf etiket planında.

## İlerleme
- ✅ 2026-11-06 Betik güncellendi ve denendi: 199.077 yazar sırada; ilk 16 (en aktifler, 1.028–5.844 içerik) tamam, takma kimliklerin 16'sı da `author.parquet`'te. Çok aktif yazarlarda API "Timeout" verip 15 sn bekletiyor (ilk dilimde ~6 sn/yazar). Drive'a `İŞLENMİŞ/reddit_hesap_yasi.parquet`. Veri sözlüğü §7.7.
- ⏳ Görev kaydı: Faruk (`src/register_author_age_task.ps1`).
