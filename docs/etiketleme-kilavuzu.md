# Reddit Hesap Etiketleme Kılavuzu (altın set)

**Sürüm 0.1 (2026-11-06, taslak)** · Plan: [plans/2026-11-06-altin-set.md](plans/2026-11-06-altin-set.md)
Deneme turundan sonra güncellenir; her değişiklik sonundaki sürüm notlarına yazılır, etiketlerde kılavuz sürümü saklanır.

## 1. Ne yapıyoruz?
Her kart bir Reddit hesabını gösterir: Nisan–Ekim 2026 arasında 6 kripto/borsa subreddit'inde yazdıkları, paylaştığı linkler ve zamanlar. Senden istenen, hesabın **bu dönemdeki davranışına** bakıp beş etiketten birini seçmen.

- Hesabın kim olduğunu bulmaya çalışma. Kart dışına (Reddit, Google) bakma. Herkes aynı bilgiyle karar versin.
- Diğer etiketçiyle konuşma, onun sayfasına bakma. Anlaşmazlık bir sorun değil, ölçtüğümüz şey.
- Emin değilsen bunu `guven` ile söyle; zorla karar verme.

## 2. Kartta neler var?
1. **Özet:** gönderi ve yorum sayısı, subreddit'ler, ilk ve son görülme, etkin gün sayısı.
2. **Zaman çizelgesi:** paylaşımların gün ve saat dağılımı.
3. **İçerik:** gönderi başlıkları ve metinleri, yorumlar (en çok 50, eskiden yeniye). Kaldırılmış/silinmiş içerik "kaldırıldı" diye görünür.
4. **Linkler:** paylaşılan dış linkler (kısa linklerin hedefiyle).
5. **Bağlam:** yanıt verdiği ve ona yanıt veren hesap sayısı. Plandaki karara göre aynı linki/metni paylaşan diğer hesapların içerikleri.

Kartta **yok:** hesabın gerçek adı (`r_…` takma kimlik), zayıf etiket skoru, örneklem katmanı, OSINT eşleşmesi. Bunları bilmemen bilerek.

## 3. Etiketler
Tek etiket seç. Birden çoğu uyuyorsa sıra: `dolandirici` > `koordineli` > `otomatik_zararsiz` > `normal`.

| Etiket | Kısa tanım |
|---|---|
| `dolandirici` | Okuyanı aldatmaya veya zarara uğratmaya çalışan içerik |
| `koordineli` | Başka hesaplarla birlikte, örgütlü görünen tanıtım/yönlendirme davranışı |
| `otomatik_zararsiz` | Kendini açıkça bot/servis olarak tanıtan, aldatmayan hesap |
| `normal` | Görüşü, sorusu, tartışması olan sıradan kullanıcı (sert, yanlış veya reklamcı olsa bile) |
| `karar_yok` | Karar vermeye yetecek içerik yok (çoğu kaldırılmış, 1–2 kısa yorum) |

Ayrıca **`guven`**: 1 = tahmin · 2 = büyük ihtimalle · 3 = eminim. **`not`** alanına kararı belirleyen şeyi bir cümleyle yaz (ör. "aynı airdrop linki 12 yorumda").

### 3.1 `dolandirici`: işaretler
- "DM me", "WhatsApp/Telegram'dan yaz", "hesabını kurtarırım", "fon kurtarma (recovery) servisi".
- Garanti/gerçek dışı kazanç: "günde %10", "1000 $ → 50.000 $", "risksiz".
- Sahte airdrop, "cüzdanını bağla", "token talep et" (claim) linkleri; tanınmış marka taklidi alan adları (`metamask-…`, `coinbase-support…`).
- Ön satış (presale), "yeni coin 100x olacak, şimdi al" çağrısının **tekrarlanması**. Tek bir heyecanlı yorum yetmez; tekrar ve yönlendirme gerekir.
- Kısa linkin hedefi kısaltıcı uyarı sayfası (`bitly.com/a/warning`) ise güçlü işaret.

### 3.2 `koordineli`: işaretler
- Aynı ya da neredeyse aynı metin farklı başlıklarda tekrar tekrar. Bağlamda başka hesapların da aynı metni yazdığı görünüyor.
- Aynı linki kısa aralıklarla başka hesaplarla birlikte paylaşma; birbirine övgü/yanıt veren küçük hesap grubu.
- Tek bir coin/hisse/site dışında neredeyse hiç konu yok; içerik "tanıtım", tartışma değil.
- Kısa sürede çok sayıda paylaşım ve sonra sessizlik (kampanya deseni).

### 3.3 `otomatik_zararsiz`
Kendini bot olarak tanıtan ("I am a bot", "beep boop"), fiyat/özet/hatırlatma servisi, moderasyon botu. Aldatma yoksa buraya. Aldatıyorsa `dolandirici`.

### 3.4 `normal`: bunları şüpheli sayma
- Kaba, saldırgan, çok fikirli ya da yanlış bilgi veren kullanıcı → **normal** (bizim konumuz otomasyon ve aldatma, kalite değil).
- Kendi blogunu/YouTube'unu ara sıra paylaşan, ama tartışmaya da katılan → normal.
- Çok aktif ama çeşitli konularda gerçek tartışan → normal.
- Yalnız bir coin'i seven ama kendi cümleleriyle tartışan → normal.

## 4. Zor durumlar
| Durum | Karar |
|---|---|
| İçeriğin çoğu "kaldırıldı", kalan 1–2 yorum sıradan | `karar_yok`; kaldırılma tek başına kanıt değil |
| Sıradan yorumlar arasında tek bir dolandırıcı link | `dolandirici`, `guven` 1–2; nota yaz |
| Referral (davet) linki bir kez, sohbet içinde | `normal`; sürekli ve konudan bağımsızsa `koordineli` |
| Haber linklerini yorumsuz paylaşan hesap | Çeşitli kaynak ve konu → `normal`; tek kaynak, yoğun ve zamanlı → `koordineli` |
| Dil makine çevirisi gibi | Tek başına işaret değil; tekrar/tanıtımla birlikteyse dikkate al |
| Emin değilim, `normal` ile `koordineli` arasında | Daha olası olanı seç, `guven` = 1 |

## 5. Kayıt
Kendi Google Sheets sayfanda, her kart bir satır: `kart_no`, `etiket`, `guven`, `not`, `sure_dk` (yaklaşık). Bir kartı sonradan değiştirirsen yalnız etiketi değiştir, notuna "değişti" yaz.

## 6. Gizlilik
- Kartlar maskeli ama kişisel veri içerebilir: ekran görüntüsü alma, ekip dışına gösterme, sunumda tekil kart kullanma.
- Metinde bir kullanıcı adı görürsen kimseyle paylaşma; Faruk'a haber ver (maskeleme kuralına eklenir).

## 7. Çalışma düzeni
- Günde en çok ~50 kart, 25 kartta bir mola. Yorgunken verilen kararlar en çok `normal`e kayıyor.
- Ortalama 3–5 dk/kart. 10 dakikayı geçen kartta `guven` 1 ile karar ver ve geç.

## Sürüm notları
- 0.1 (2026-11-06): ilk taslak.
