# Başvurular (Adım 1)

Başvuruları kurumsal (üniversite) e-posta ile yapın.

| Başvuru | Kim | Durum | Tarih |
|---|---|---|---|
| TwiBot-20/22 erişimi | Faruk Akbayrak | Onaylandı (23.10.2026) — her ekip üyesi `twibot_access` Google grubuna katılmalı; Drive bağlantıları onay e-postasında | 22.10.2026 |
| Reddit API erişim talebi (researcher) | Faruk Akbayrak | **Reddedildi** (talep #18642158, standart ret metni: "lacks detail / eligibility criteria / Responsible Builder Policy"). Ana yol Arctic Shift; danışman üzerinden yeniden başvuru opsiyonel | 22.10.2026 |
| VirusTotal hesabı | Faruk Akbayrak | Tamam — anahtar `.env`'de, test 200 OK | 22.10.2026 |
| AbuseIPDB hesabı | Faruk Akbayrak | Tamam — anahtar `.env`'de | 22.10.2026 |
| URLhaus Auth-Key | Faruk Akbayrak | Tamam — anahtar `.env`'de, ilk dump indirildi | 22.10.2026 |
| OpenPhish Academic | Faruk Akbayrak | Zamanlama kararı (60 gün erişim) | |
| Cresci-2017 tam sürüm (genuine tweet'leri kesik) | Faruk Akbayrak | Tamam (02.11.2026) — yazar MIB sayfasındaki şifreli paylaşımı verdi; şifre e-postada. Şart: atıf, yeniden dağıtım yok | 02.11.2026 |
| X Developer (opsiyonel, S1 demo) | Faruk Akbayrak | Hesap + app hazır, Bearer Token `.env`'de (test: 402 credits depleted = token geçerli). Kredi ~10. hafta, harcama limiti 50 $ | 22.10.2026 |

---

## 1. TwiBot-22 — e-posta

**Gönderen:** faruk.akbayrak@usr.aku.edu.tr
**Kime:** shangbin@cs.washington.edu
**CC:** kgencer@aku.edu.tr
**Konu:** TwiBot-22 Dataset Access Request — Afyon Kocatepe University

> Dear Shangbin Feng,
>
> I am an undergraduate student in Computer Engineering at Afyon Kocatepe University, working under the supervision of Asst. Prof. Dr. Kerem Gencer (kgencer@aku.edu.tr, cc'd).
>
> As part of our Data Mining course project, our team of three is developing a research prototype that maps coordinated bot networks on social media using graph mining (PageRank, Louvain community detection, and GNN-based classification) and links them to cyber threat intelligence signals such as phishing URLs. TwiBot-22's heterogeneous graph structure is central to our methodology, and we would use it strictly for non-commercial academic research and for benchmarking against the baselines reported in your paper.
>
> Could you kindly grant us access to the dataset? We would also appreciate confirmation that sharing the data among our three team members (on a private, access-restricted drive) is consistent with your terms of use. We will cite TwiBot-22 in all resulting work.
>
> Thank you for making this resource available to the research community.
>
> Best regards,
> Faruk Akbayrak
> Computer Engineering, Afyon Kocatepe University
> faruk.akbayrak@usr.aku.edu.tr

---

## 2. Reddit API uygulaması

https://www.reddit.com/prefs/apps → "create another app…" → tür: **script** (yalnız veri okuma için).

- **name:** aku-datamining-research
- **description:**
  > Non-commercial academic research for a university Data Mining course project at Afyon Kocatepe University. Read-only collection of public posts and comments from cryptocurrency and finance subreddits to study coordinated inauthentic behavior and the spread of phishing/scam links using network analysis. No posting, voting, or messaging. Data is stored privately, usernames are pseudonymized, and deleted content is honored. Supervisor: Asst. Prof. Dr. Kerem Gencer, kgencer@aku.edu.tr.
- **redirect uri:** http://localhost:8080

**Güncelleme (22.10.2026):** "create app" self-servis kapalı — Responsible Builder Policy gereği önce erişim talebi onaylanmalı. Yol: aynı sayfadaki **"register to use the API"** bağlantısı → talep formu → neden: **"I'm a researcher"**. Bir üçüncü taraf kaynak formun **31.10.2026**'da yeni talep almayı bırakacağını söylüyor (doğrulanamadı) → **bu hafta gönder**.

**Talep formu metni (use case):**
> I am an undergraduate Computer Engineering student at Afyon Kocatepe University (Türkiye), requesting read-only Data API access for a non-commercial academic Data Mining course project supervised by Asst. Prof. Dr. Kerem Gencer (kgencer@aku.edu.tr).
>
> **Purpose:** Study coordinated inauthentic behavior and the spread of scam/phishing links in cryptocurrency and finance communities using network analysis (reply graphs, community detection, centrality).
>
> **Data read:** Public posts and comments, and their public metadata, from a small set of subreddits: r/CryptoCurrency, r/Bitcoin, r/CryptoMarkets, r/SatoshiStreetBets, r/wallstreetbets, r/stocks, r/investing, r/pennystocks.
>
> **Access pattern:** Read-only. No posting, commenting, voting, messaging, or automated accounts. Single script client, estimated well under 10,000 requests per day, staying within the published free-tier rate limit. User-Agent: `script:datamining-research:v0.1 (by /u/Agreeable_Height_190)`.
>
> **Storage and privacy:** Data is stored privately on access-restricted university project storage, used only by our three-person team. Usernames are pseudonymized in all processed data and outputs. Content deleted on Reddit is removed from our dataset on each refresh. No data is sold, shared, or published in raw form; only aggregate results appear in our course report.
>
> **AI/ML:** Reddit data will not be used to train generative AI or large language models. It is used for graph analysis and to evaluate bot-detection methods developed on separate public benchmark datasets.
>
> **Duration:** Project ends in February 2027; raw data will be deleted afterwards.

**Formun gerçek alanları (researcher) — gönderilecek metinler:**

- **Educational institution:** Afyon Kocatepe University
- **Location of educational institution (Country):** Türkiye
- **Research purpose:**
> **Research purpose.** I am an undergraduate Computer Engineering student at Afyon Kocatepe University (Türkiye). This is a non-commercial academic Data Mining course project supervised by Asst. Prof. Dr. Kerem Gencer (kgencer@aku.edu.tr). We study coordinated inauthentic behavior (bot-like account networks) and the spread of scam and phishing links in cryptocurrency and finance communities, which are frequent targets of pump-and-dump schemes and financial fraud. We use network analysis: building reply graphs between accounts, detecting tightly coordinated communities (Louvain), computing centrality (PageRank), and checking shared external links against public threat-intelligence lists.
>
> **Data requirements.** Read-only access to public posts and comments and their public metadata (author name, timestamps, score, parent/reply IDs, link URLs) from a limited set of subreddits: r/CryptoCurrency, r/Bitcoin, r/CryptoMarkets, r/SatoshiStreetBets, r/wallstreetbets, r/stocks, r/investing, r/pennystocks. No private data, no direct messages, no user-level data beyond what is publicly visible. One script client, estimated well under 10,000 requests per day, within the published rate limits. No posting, commenting, voting, messaging, or bot accounts.
>
> **Ethical considerations.** (1) Privacy: usernames are replaced with pseudonymous IDs in all processed data; no attempt is made to identify real-world persons. (2) Deletion: content deleted on Reddit is removed from our dataset on each refresh. (3) Storage: raw data is kept on access-restricted storage used only by our three-person team and is deleted at the end of the project. (4) Publication: only aggregate statistics and anonymized network visualizations appear in our course report; no raw content or usernames are published or shared. (5) AI/ML: Reddit data will not be used to train generative AI or large language models; it is used for graph analysis and to evaluate bot-detection methods developed on separate public benchmark datasets. (6) No commercial use.
- **What is your project's estimated timeline and current status?**
> 14-week project, October 2026 – January 2027. Current status: literature review completed and approved by our supervisor; we are now in the data collection phase (weeks 1–3), followed by graph modeling, analysis, and the final report.
- **Onay kutusu:** ✔ I understand that my research must be non-commercial and for academic purposes only.
- **Attachments:** boş.

**Ek seçenek:** Reddit for Researchers programı (r/reddit4researchers) — akademik bağlantı istiyor; başvuruyu danışman yaparsa şans artar.
**Onay gelmezse:** Arctic Shift (anahtarsız) tarihsel + yakın-güncel veri için ana yol olur; proje Reddit API'ye bağımlı değil.

---

## 3. VirusTotal

https://www.virustotal.com/gui/join-us → hesap → profil → **API Key**. Ücretsiz Public API: 4 istek/dk, 500/gün, ticari kullanım yok. Ekipte **tek hesap** (birden çok hesapla limit aşmak yasak).

## 4. AbuseIPDB

https://www.abuseipdb.com/register → hesap → **API** sekmesi → anahtar oluştur (APIv2). Ücretsiz: 1.000 kontrol/gün.

## 5. URLhaus (abuse.ch) Auth-Key

https://auth.abuse.ch → giriş yap → profilde **Auth-Key** oluştur → `.env`: `URLHAUS_AUTH_KEY=`. Ücretsiz; dump'ları 5 dakikadan sık çekme.

## 6. OpenPhish Academic — e-posta

**Gönderen:** faruk.akbayrak@usr.aku.edu.tr (özel adresler otomatik reddediliyor)
**Kime:** OpenPhish support (adres: https://openphish.com/academic_use.html sayfasındaki iletişim bağlantısı)
**CC:** kgencer@aku.edu.tr
**Konu:** Academic Use Program Request — Afyon Kocatepe University

> Dear OpenPhish team,
>
> I am an undergraduate Computer Engineering student at Afyon Kocatepe University (Türkiye), working under the supervision of Asst. Prof. Dr. Kerem Gencer (kgencer@aku.edu.tr, cc'd). I would like to apply for the OpenPhish Academic Use Program.
>
> Our non-commercial Data Mining course project detects coordinated bot networks on social media (X/Twitter and Reddit cryptocurrency/finance communities) with graph mining, and checks the links these networks share against threat-intelligence sources. We would use the academic feed and the 30-day archive as labeled ground truth to evaluate how well our pipeline flags phishing URLs spread by suspicious account clusters. Data would be used only by our three-person team, not redistributed, and only aggregate results would appear in our course report.
>
> Thank you for considering our request.
>
> Best regards,
> Faruk Akbayrak
> Computer Engineering, Afyon Kocatepe University
> faruk.akbayrak@usr.aku.edu.tr

Not: Kontenjan sınırlı, **tek başvuru** yapılır; yalnız onaylanırsa yanıt gelir. 60 günlük erişim → veri toplama sonrası analiz haftalarına denk gelecek şekilde zamanla (ör. 4. haftada başvur).

## 7. X Developer (S1 demo, opsiyonel)

https://console.x.com → X hesabıyla giriş → geliştirici sözleşmesi + kullanım açıklaması → proje + app oluştur → **Bearer Token** → `.env`: `X_BEARER_TOKEN=`. Kredi satın alma ve **harcama limiti: 50 $** (Developer Console → Billing). Kart kaydı + ilk alımda 20 $ promosyon kredisi.

## 8. Anahtarların saklanması

Anahtarlar yalnız proje kökündeki `.env` dosyasına yazılır (şablon: `.env.example`). `.env` git'e ve Drive'a girmez; ekip içinde güvenli kanaldan paylaşılır.
