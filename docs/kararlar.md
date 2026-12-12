# Ekip Kararları

Alınan kararlar, tarihi ve gerekçesiyle. Yeni karar en alta eklenir; değişen karar silinmez, üstü çizilip yenisine bağlanır.

## 2026-10-25 — Ekip toplantısı

1. **Depolama:** Veri analizi ve işleme → Parquet + DuckDB. LLM entegrasyonu ve dashboard → PostgreSQL (vektör araması için pgvector önerildi).
   Gerekçe: TwiBot-22 ≈ 105 GB JSON/CSV; Parquet sütun bazlı okuma ve sıkıştırma sağlıyor, DuckDB Colab RAM'ine sığmayan veriyi diskten sorgulayabiliyor. Dashboard/LLM tabloları küçük, çok kullanıcılı erişim gerekiyor.
2. **Kapsam:** Ana omurga Reddit (Arctic Shift, 2026) + X (TwiBot-22/20, Cresci-17, etiketli). Platformlar arası Co-URL kenarı → Reddit + Bluesky.
   Gerekçe: TwiBot 2022 verisi, Reddit 2026 → aynı dönemde ortak link olamaz. Canlı X verisi ayda ≈ 200 $+; Bluesky ücretsiz ve anahtarsız. 20 dk denemede 18 kripto domain'inin 10'u Reddit verimizde de var. **Danışman onayladı (2026-10-28).**
3. **wallstreetbets kapsam dışı.**
   Gerekçe: Nis–Eyl 2026'da 4,63 M yorum; diğer 6 subreddit'in toplamının (~1,07 M) 4 katından fazla. Kripto dolandırıcılık odağını sulandırır, işleme maliyetini ~5 katına çıkarır.
4. **Reddit zayıf etiket yaklaşımı kabul edildi** (ayrıntı: `docs/veri-kaynaklari.md` → "Bot etiketleri"). Elle etiketleme (altın set) o hafta görevli olan üye tarafından yapılır.
5. **Faruk'un toplama betikleri** şimdilik `src/` kökünde kalır; `src/collection/` taşıması ertelendi.

## 2026-10-28 — Danışman görüşmesi

6. **Bluesky** platformlar arası Co-URL kenarı için yardımcı kaynak olarak onaylandı (karar 2). Sıradaki: 1 haftalık pilot planı.
7. **Reddit sinyal stratejisi** (zayıf etiket: bağımsız sinyaller + altın set + döngüsellik kuralı) onaylandı (karar 4).

## 2026-10-29 — Bluesky pilotu

8. **Pasif hesaplar:** kullanıcının kendi kararı (`deleted`, `deactivated`) → hesabın tüm satırları silinir. Moderasyon kararı (`takendown`, `throttled` vb.) → satırlar yerelde "kaldırıldı" işaretiyle tutulur, dışarı çıkmaz, raporda yalnız toplu sayı.
   Gerekçe: moderasyonla kaldırılma, Reddit'te göremediğimiz "askıya alındı" sinyalinin karşılığı → zayıf etiketlerin isabetini kontrol etmek için.

## 2026-11-01 — Çalışma ortamı (ekip kararı, Faruk aktardı)

9. **Kodlar olabildiğince Colab'de yazılır ve çalıştırılır;** veri Drive'dan okunur, çıktı Drive'a yazılır. Yerelde kalanlar: sürekli çalışan toplayıcılar (Bluesky, OSINT beslemeleri) ve gizli bilgiler (takma kimlik tuzu, API anahtarları — Colab'da gizli anahtar olarak).

## 2026-11-04 — Ekip toplantısı

10. **Cresci-17'nin rolü: dış test seti + literatür karşılaştırması** (önceden "temel model"). Model Cresci'de eğitilmez; TwiBot-22'de eğitilen model yeniden eğitilmeden, yalnız bütün gruplarda dolu profil özellikleriyle test edilir; TwiBot-20/22 ile ortak hesaplar test kümesinden çıkarılır. Sonuç, sığ ağaç kısayol tablosuyla birlikte raporlanır.
    Gerekçe: Cresci'de etiket toplama izlerinden okunabiliyor (toplama tarihi tek başına %100, derinlik-1 profil ağacı 0,97); hesaplar arası kenar seyrek ve grup içi → GNN testi anlamlı değil. Ayrıntı: `docs/cresci-eda-raporu.md`.

## 2026-11-05 — Veri seti rolleri (Faruk onayladı)

11. **TwiBot-20 = geliştirme/prototip + yayımlanmış sonuçlarla karşılaştırma; TwiBot-22 = ana eğitim ve değerlendirme** (resmî split, eşik val'de, F1 + PR-AUC). "Temel model" (baseline) bir veri seti değil, model: TwiBot-22 train'de eğitilen basit profil özellikli model + TwiBot-22 makalesinin yayımlanmış sonuçları. TwiBot-20'de eğitilen model TwiBot-22'de test edilirse TwiBot-20'nin TwiBot-22 val/test'inde de bulunan 194 etiketli hesabı çıkarılır.
    Gerekçe: karar 10 ile Cresci'nin eğitim rolü kalktı; TwiBot rolleri 2026-10-23 planındaki gibi kalıyor.

## 2026-11-15 — Reddit kapsamı (Faruk onayladı)

12. **Reddit veri setine r/ethereum ve r/defi eklendi** (mevcut 6 ile aynı dönem, Nisan 2026'dan itibaren; aylık yenileme 8 subreddit'le sürer).
    Gerekçe: `co_url` Reddit'te seyrek (yazarların %0,8'i). 7 günlük ölçümde 9 adaydan bu ikisi "1.000 yeni yazar başına eklenen kenar ≥ 3× taban" kuralını geçti (defi 6,9×; ethereum 6,0× `co_url`, 3,1× `reddit_bluesky`). Tam veride: yazar +%3,0 (205.114), `co_url` +%10,6 (3.911 çift). CryptoCurrencyTrading tek gözleme dayandığı, btc sınırda (2,0×) kaldığı için eklenmedi. Ayrıntı: `docs/plans/2026-11-10-subreddit-olcum.md`, `docs/plans/2026-11-15-ethereum-defi-ekleme.md`.

## 2026-11-10 — Bluesky toplamasının bitişi (ekip kararı, Faruk aktardı)

13. **Bluesky sürekli toplanmaz; toplama 2026-12-01 00:00 UTC'de biter.** Bluesky veri seti 2026-10-29 15:20 – 2026-12-01 00:00 UTC (üç dosya, `İŞLENMİŞ/bluesky/url_*.parquet`); `reddit_bluesky` kenarı bu dönemle son hâlini aldı (2026-12-03). `bluesky.sqlite` yalnız Faruk'un bilgisayarında saklanır (gerçek DID içerir, Parquet'in tek kaynağı).
    Gerekçe: platformlar arası ortak link kenarı beklentiyi karşılamadı (pilotta 24 saatlik eşleşme 65 link; sürekli toplamada da seyrek kaldı) → toplamayı sürdürmenin getirisi yok; kenarın sonraki durumu karar 15. Uygulama (2026-12-02, Faruk): karar 8 gereği pilot dosyası bitişteki moderasyon / silme durumuyla yeniden üretildi (6.564.021 → 6.043.149 satır). Ayrıntı: `docs/plans/2026-11-16-aralik-basi.md`.

## 2026-12-11 — RAG küme raporları (Faruk onayladı)

14. **RAG modeli Vertex AI `google/gemini-4-argon` (Google Cloud kredisi); TwiBot-22 kapsamda ama metinsiz.** Küme raporlarını LLM yorumlar, sayıları kod hesaplar; etiket, zayıf etiket ve bot skoru pakete girmez. TwiBot kümelerinde yalnız toplu sayılar ve alan adları gönderilir (tweet metni, kullanıcı adı yok); raporlar val/test etiketleriyle değerlendirilir. GPU kullanılmaz (sorgu gömmesi CPU'da).
    Gerekçe: TwiBot verisi veri sahiplerinin erişim koşulu gereği ekip dışına çıkamaz; AI Studio anahtarı kredi yerine karttan ücretlendirir; GPU geceleri başka projede. Seviyeler ön değerlendirmedir, modele özellik olarak verilmez (Reddit'te MetaMask döngüselliği). Sonuçlar: `docs/veri-sozlugu.md` §12, ayrıntı `docs/plans/2026-12-11-rag.md`.

## 2026-12-12 — Bluesky kenarlarının kapsamı (Faruk onayladı)

15. **`reddit_bluesky` kenarı modele ve graf analizine girmez; raporda olumsuz bulgu olarak verilir. Bluesky içi Co-URL kenarı kurulmaz** (karar 2 ve 6'daki "platformlar arası Co-URL kaynağı" rolü kapanır).
    Gerekçe: kenar 33 günde 425 link, 4.653 kenar, 347 Reddit yazarı (229.622 yazarın %0,15'i) üretti ve Reddit yazarlarını birbirine değil etiketsiz Bluesky hesaplarına (2.432) bağlıyor. Bu 347 yazarda zayıf etiket sinyali sayılamayacak kadar az (şüpheli 3, zararlı link 1, genç-hızlı 3, kopya metin 1). Pilotun sorusu ("platformlar arası ortak link veri üretir mi?") böylece cevaplandı: kripto subreddit'lerinde neredeyse hiç. Bluesky içi Co-URL'nin etiketi ve hesap bilgisi olmadığından değerlendirmesi yalnız betimsel kalırdı; ekip platformlar arası kenarı hedefliyordu. Veri (`bluesky/`, `reddit_bluesky`) Drive'da olduğu gibi kalır.

## 2026-12-12 — Veri toplamanın bitişi (Faruk)

16. **Aylık Reddit yenilemesi sona erdi; Reddit veri seti Nisan–Kasım 2026'da sabit** (son indirme 2026-12-03, Kasım). Karar 12'deki "aylık yenileme sürer" kaydı ve sözlükteki aylık yenileme adımları (06/09/11/13 yeniden çalıştırma, MetaMask commit yükseltme) artık uygulanmaz; MetaMask `6284ea8`'de sabit. Toplayıcı görevlerin hepsi kapalı (hesap yaşı 2026-12-12'de devre dışı).
17. **Cresci-2015 kapsam dışı** (indirilmedi, indirilmeyecek). Cresci ailesinden yalnız Cresci-17 dış test seti olarak kalır (karar 10).
