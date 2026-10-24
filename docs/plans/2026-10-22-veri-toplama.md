# Plan — Veri Kaynaklarını Araştırma ve Toplama (2026-10-22)

**Durum:** Onaylandı (2026-10-22)
**Kapsam:** 14 haftalık planın Hafta 1–3 aşaması (Veri Toplama ve Ön İşleme).

## Kararlar

- **X tarafı (etiketli, statik):** TwiBot-22 + TwiBot-20 + Cresci-2017. Yedek: MGTAB / Cresci-2015.
  - Roller (2026-10-23 eklendi): **Cresci-17** = özellik tabanlı temel model · **TwiBot-20** = geliştirme/prototip + yayımlanmış sonuçlarla karşılaştırma · **TwiBot-22** = ana değerlendirme.
  - Veri setleri birleştirilmez; her biri kendi split'iyle değerlendirilir. Çapraz deneyde önce kullanıcı çakışması kontrol edilir.
- **X canlı veri:** Ana kaynak değil. Maliyeti resmî fiyatlardan kesin olarak hesaplanacak; demo için küçük tek seferlik çekim opsiyonel.
- **Reddit tarafı:** Kripto ve borsa/maliye subreddit'leri.
  - Tarihsel: Arctic Shift arşivleri → yanıt (reply) grafiği + URL listesi.
  - Canlı: Resmî Reddit Data API (PRAW), ticari olmayan/akademik kullanım.
  - Bot etiketleri: zayıf etiket (r/BotDefense, topluluk listeleri, Reddit şeffaflık raporu).
- **SNAP soc-RedditHyperlinks:** Ana kaynak değil; opsiyonel topluluk tespiti benchmark'ı.
- **OSINT:** VirusTotal + AbuseIPDB API; etiketli zararlı URL kaynağı olarak URLhaus / OpenPhish / PhishTank.
- **Depolama:** Ortak Drive tek doğru kaynak (`raw/` salt-okunur + `MANIFEST.csv` checksum'lar); yerelde çalışma kopyası; `processed/` betikle yeniden üretilebilir. API anahtarları `.env`'de. Reddit kullanıcı adları işlenmiş veride takma adlaştırılır.

## Adımlar

1. **Başvurular:** TwiBot-22 erişimi, Reddit API uygulaması, VirusTotal ve AbuseIPDB anahtarları — başvuru metinleri hazırlanır, başvuruyu ekip yapar.
2. **Veri envanteri:** `docs/veri-kaynaklari.md` — her kaynak için erişim, lisans, boyut, şema, kenar tipleri, etiketler, projedeki rol; fiyat/kotalar resmî kaynaklardan doğrulanır. X canlı veri maliyet hesabı dahil.
3. **İskelet:** `git init`, `data/raw`, `data/processed`, `notebooks/`, `src/`, `.gitignore`, Drive klasör düzeni, manifest betiği.
4. **Cresci-17:** İndirme, EDA, tweet'lerden retweet/yanıt kenar listesi.
5. **Reddit pilot:** Arctic Shift'ten 2–3 kripto/finans subreddit'i, 1 aylık veri → yanıt grafiği + URL listesi. ✅ 2026-10-22 — [reddit-pilot-raporu.md](../reddit-pilot-raporu.md)

## İlerleme (2026-10-22)
- ✅ 1 Başvurular: TwiBot-22 ve Reddit API gönderildi; VirusTotal, AbuseIPDB, URLhaus anahtarları alındı; X app + token hazır (kredi ~10. hafta).
- ✅ 2 Envanter: `docs/veri-kaynaklari.md`.
- ✅ 3 İskelet: klasörler, `.gitignore`, `.env.example`, `src/manifest.py`, git init (commit yok).
- ⏸ 4 Cresci-17: indirildi + şema doğrulandı; EDA ertelendi (paket kurulumu kararı bekliyor).
- ✅ 5 Reddit pilot.
- ➕ 2026-10-23: TwiBot-20/22 erişimi onaylandı (Google grubu + Drive). Reddit API talebi reddedildi → Reddit tarafı yalnız Arctic Shift; hesap yaşı vekili için `src/reddit_author_age.py` ([plan](2026-10-23-reddit-hesap-yasi.md)).
- ➕ Ek: zararlı URL arşivi (`src/collect_feeds.py`, günde 2 kez Görev Zamanlayıcı); SNAP, OpenPhish, PhishTank, URLhaus indirildi.
