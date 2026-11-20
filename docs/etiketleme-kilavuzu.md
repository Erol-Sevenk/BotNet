# Reddit Hesap Etiketleme Kılavuzu (altın set)

**Sürüm 0.4 (2026-11-20)** · Plan: [plans/2026-11-06-altin-set.md](plans/2026-11-06-altin-set.md), [defter planı](plans/2026-11-19-altin-set-defteri.md)
Deneme turundan sonra güncellenir; her değişiklik sonundaki sürüm notlarına yazılır, etiketlerde kılavuz sürümü saklanır.

## 1. Ne yapıyoruz?
Her kart bir Reddit hesabını gösterir: Nisan–Ekim 2026 arasında 8 kripto/borsa subreddit'inde yazdıkları, paylaştığı linkler ve zamanlar. Senden istenen, hesabın **bu dönemdeki davranışına** bakıp beş etiketten birini seçmen.

- Hesabın kim olduğunu bulmaya çalışma. Kart dışına (Reddit, Google) bakma; **kartlardaki linkleri tarayıcıya yazıp açma** (dolandırıcılık sitesi olabilir; kartta bilerek tıklanamaz). Herkes aynı bilgiyle karar versin.
- Diğer etiketçiyle konuşma, onun sayfasına bakma. Anlaşmazlık bir sorun değil, ölçtüğümüz şey.
- Emin değilsen en olası etiketi seç ve `guven` = 1 ver. `karar_yok` yalnız içerik karar vermeye yetmiyorsa (belirsizlik için değil).
- Her kartı **kendi içeriğiyle** değerlendir. "Bu linki / metni başka kartlarda da gördüm" kanıt değil: kartlar birbirinden bağımsız etiketlenir.

## 2. Kartta neler var?
Kartlar tek bir dosyada (`kartlar.html`; deneme turu için `deneme_kartlar.html`, birlikte konuşacağımız 5 örnek için `ornek_kartlar.html`). Tarayıcıda aç; üstteki listeden kart numarasını seç ya da ← → tuşlarıyla geç. Dosya internete bağlanmaz; kaldığın kartı hatırlar.

1. **Özet:** gönderi ve yorum sayısı, subreddit'ler, ilk ve son görülme, etkin gün, yanıt verdiği ve ona yanıt veren hesap sayısı.
2. **Saat × gün (UTC):** paylaşımların haftanın günü ve saate göre dağılımı (koyu = çok).
3. **İçerik:** en çok 50 öğe, eskiden yeniye; önce gönderiler (en çok 10), yorumlar dönem boyunca eşit aralıkla seçilmiş. Başlıkta "İçerik (50 / 340)" gibi toplam görünür. Kaldırılmış/silinmiş içerik "[kaldırıldı]" diye görünür; uzun metinler "…" ile kısaltılmış.
4. **Dış linkler:** paylaşılan linkler (kısa linkler hedefiyle, "×3" = 3 kez); tıklanamaz. Reddit içi linkler (`/r/…/comments/…/baslik`) de link sayılır: adresin sonundaki başlık gönderinin konusunu gösterir. İçerik kaldırılmış olsa da linkleri burada kalır.
5. **Bağlam:** aynı metni ya da aynı linki paylaşan **başka** hesaplardan en çok 3 örnek ("Hesap A/B/C"). Her örnekte "bu hesaptan önce / sonra" yazar: kartın hesabı o metni / linki ilk kez ne zaman paylaştıysa ona göre. Kaç hesap olduğu bilerek yazmıyor. Bölüm boşsa ("Yok.") bu bir kanıt değil; **doluysa da tek başına kanıt değil** (§3.5).

Kartta **yok:** hesabın adı ya da takma kimliği (yalnız kart numarası), zayıf etiket skoru, örneklem katmanı, kara liste / OSINT eşleşmesi. Bunları bilmemen bilerek. Kart sırası karışık: numaradan hiçbir şey çıkmaz.

**Maskeler:** `[kullanici]` (Reddit adı, profil linki `r/u_[kullanici]` veya `@ad`), `[eposta]`, `[telefon]`, `t.me/[telegram]`, `wa.me/[whatsapp]`; linklerdeki parametreler (`?ref=…`) silinmiş. "Telegram'dan yaz" gibi yönlendirme maskelense de görünür: işaret olarak kullan.

## 3. Etiketler
Tek etiket seç. Birden çoğu uyuyorsa sıra: `dolandirici` > `koordineli` > `otomatik_zararsiz` > `normal`.

| Etiket | Kısa tanım |
|---|---|
| `dolandirici` | Okuyanı aldatmaya veya zarara uğratmaya çalışan içerik |
| `koordineli` | Başka hesaplarla birlikte, örgütlü görünen tanıtım/yönlendirme davranışı |
| `otomatik_zararsiz` | Kendini **açıkça** bot/servis olarak tanıtan, aldatmayan hesap (kalıplı paylaşım, haber akışı, reklam buraya girmez) |
| `normal` | Görüşü, sorusu, tartışması olan sıradan kullanıcı (sert, yanlış veya reklamcı olsa bile) |
| `karar_yok` | Karar vermeye yetecek içerik yok (çoğu kaldırılmış, 1–2 kısa yorum) |

Ayrıca **`guven`**: 1 = tahmin · 2 = büyük ihtimalle · 3 = eminim. **`not`** alanına kararı belirleyen şeyi bir cümleyle yaz (ör. "aynı airdrop linki 12 yorumda"). Etiket `normal` değilse ya da `guven` ≤ 2 ise `not` **zorunlu** (uzlaşmada anlaşmazlıklar notlarla konuşulur).

### 3.1 `dolandirici`: işaretler
Kartta **görünen** bir aldatma işareti gerekir. Aynı link ve şablon metin birçok hesapta tekrarlanıyor ama aldatma işareti görünmüyorsa `koordineli`.
- "DM me", "WhatsApp/Telegram'dan yaz", "hesabını kurtarırım", "fon kurtarma (recovery) servisi".
- Garanti/gerçek dışı kazanç: "günde %10", "1000 $ → 50.000 $", "risksiz".
- Sahte airdrop, "cüzdanını bağla", "token talep et" (claim) linkleri; tanınmış marka taklidi alan adları (`metamask-…`, `coinbase-support…`).
- Ön satış (presale), "yeni coin 100x olacak, şimdi al" çağrısının **tekrarlanması**. Tek bir heyecanlı yorum yetmez; tekrar ve yönlendirme gerekir.
- Kısa linkin hedefi kısaltıcı uyarı sayfası (`bitly.com/a/warning`) ise güçlü işaret.

### 3.2 `koordineli`: işaretler
- Aynı ya da neredeyse aynı metin farklı başlıklarda tekrar tekrar; bağlamda başka hesapların da aynı tanıtım metnini yazdığı görünüyor.
- Aynı linki kısa aralıklarla başka hesaplarla birlikte paylaşma; birbirine övgü/yanıt veren küçük hesap grubu.
- Tek bir coin/hisse/site dışında neredeyse hiç konu yok, içerik "tanıtım" **ve** aynı tanıtımı başka hesaplar da yapıyor (tek başına reklam yapan hesap: §3.4).
- Kısa sürede çok sayıda paylaşım ve sonra sessizlik (kampanya deseni).

### 3.3 `otomatik_zararsiz`
Yalnız hesabın kendisi bot ya da servis olduğunu açıkça söylüyorsa ("I am a bot", "beep boop", "bu bir fiyat botudur"): fiyat/özet/hatırlatma servisi, moderasyon botu. Aldatma yoksa buraya; aldatıyorsa `dolandirici`. Düzenli ya da kalıplı paylaşım, haber akışı, ürün duyurusu ve reklam **buraya girmez**: `normal` ya da (başka hesaplarla birlikteyse) `koordineli`.

### 3.4 `normal`: bunları şüpheli sayma
- Kaba, saldırgan, çok fikirli ya da yanlış bilgi veren kullanıcı → **normal** (bizim konumuz otomasyon ve aldatma, kalite değil).
- Kendi blogunu/YouTube'unu ara sıra paylaşan, ama tartışmaya da katılan → normal.
- Çok aktif ama çeşitli konularda gerçek tartışan → normal.
- Yalnız bir coin'i seven ama kendi cümleleriyle tartışan → normal.
- **Kendi ürününü** (uygulama, oyun, site) tanıtan tek hesap; gelen yanıtlara cevap veriyor, aldatma yok → normal, nota "reklam". Aynı tanıtımı başka hesaplar da yapıyorsa `koordineli`; gerçek para vaadi ya da §3.1 işaretleri varsa `dolandirici`.

### 3.5 Bağlamı okuma
- `koordineli` için hesabın **kendi** içeriği tanıtım ya da tekrar olmalı; bağlam bunu destekler, tek başına göstermez.
- "Bu hesaptan **sonra**" yazan örnekler bu hesabın metnini kopyalamış olabilir: hesap ilk yazandır, kopyalayanlar başkalarıdır (karma toplamak için popüler yorumları kopyalayan hesaplar var). Hesabın kendisi başka tanıtım yapmıyorsa → normal.
- Çok paylaşılan yararlı link (haber, güvenlik uyarısı, resmî duyuru) ya da yaygın bir şaka / kalıp cümle kanıt değil.

## 4. Zor durumlar
| Durum | Karar |
|---|---|
| İçeriğin çoğu "kaldırıldı", kalan 1–2 yorum sıradan **ve linkler de bir şey söylemiyor** | `karar_yok`; kaldırılma tek başına kanıt değil |
| Metin kaldırılmış ama dış linkler dolu | Linklere bak: hep aynı projeye / aynı gönderilere gidiyor, tekrarlanıyor (×2, ×3), bağlamda başka hesaplar da paylaşmış → `koordineli` (`guven` 1–2). Zamana yayılmış etkinlik tek başına `normal` kanıtı değil |
| Anlamadığın dilde içerik | Dilden bağımsız işaretlere bak: linkler, aynı metnin tekrarı, saat × gün deseni, bağlam. Yetiyorsa karar ver, `guven` en çok 2; yetmiyorsa `karar_yok`, nota "dil". Metni çeviri aracına yapıştırma (kart içeriği dışarı çıkmasın) |
| Sıradan yorumlar arasında tek bir dolandırıcı link (kartta görünen işaretle, §3.1) | `dolandirici`, `guven` 1–2; nota yaz |
| Hesap tek gün ya da kısa süre etkin | Tek başına kanıt değil; içeriğe bak. Okunabilir içerik varsa (trol, spam yorum dahil) karar ver, `karar_yok` değil |
| Referral (davet) linki bir kez, sohbet içinde | `normal`; sürekli ve konudan bağımsızsa `koordineli` |
| Haber linklerini yorumsuz paylaşan hesap | Çeşitli kaynak ve konu → `normal`; tek kaynak, yoğun ve zamanlı → `koordineli` |
| Dil makine çevirisi gibi | Tek başına işaret değil; tekrar/tanıtımla birlikteyse dikkate al |
| Emin değilim, `normal` ile `koordineli` arasında | Daha olası olanı seç, `guven` = 1 |

## 5. Kayıt
Kendi Google Sheets sayfanda (yalnız seninle paylaşılır), her kart bir satır: `kart_no`, `etiket` (açılır liste), `guven` (1–3, açılır liste), `not` (§3'teki koşulda zorunlu), `sure_dk` (yaklaşık; isteğe bağlı). Deneme turunda `deneme` sayfasını, ana turda `ana` sayfasını doldur. Bir kartı sonradan değiştirirsen yalnız etiketi değiştir, notuna "değişti" yaz.

## 6. Gizlilik
- İkinci etiketçi bir dil modeli (Gemini): kartların düz metin paketleri ona verilir (yöntem ve gizlilik notu: `docs/plans/2026-11-20-llm-etiketci.md`). Bunun dışında:
- Kartlar maskeli ama kişisel veri içerebilir: ekran görüntüsü alma, etiketçiler ve ekip dışında kimseye gösterme, kart dosyasını indirip başka yere kopyalama, sunumda tekil kart kullanma.
- Metinde bir kullanıcı adı görürsen kimseyle paylaşma; Faruk'a haber ver (maskeleme kuralına eklenir).

## 7. Çalışma düzeni
- Günde en çok ~50 kart, 25 kartta bir mola. Yorgunken verilen kararlar en çok `normal`e kayıyor.
- Ortalama 3–5 dk/kart. 10 dakikayı geçen kartta `guven` 1 ile karar ver ve geç.

## Sürüm notları
- 0.1 (2026-11-06): ilk taslak.
- 0.2 (2026-11-19): 8 subreddit; kart dosyası ve gezinme; kart içeriği gerçek hâliyle (içerik seçimi, bağlam en çok 3 örnek, sayısız); ek maskeler; linkler tıklanamaz ve açılmaz; kayıt sayfasında açılır liste.
- 0.3 (2026-11-20, örnek kart konuşmasından): anlaşılmayan dil kuralı; metni kaldırılmış ama linkleri dolu hesap; Reddit içi linkler; profil linkindeki Reddit adı maskelendi (kartlar yeniden üretildi).
- 0.4 (2026-11-20, deneme turundan; ikili kappa 0,77, 5 sınıf 0,38): `otomatik_zararsiz` yalnız açıkça bot/servis; bağlam tek başına kanıt değil, kartta "bu hesaptan önce / sonra" (§3.5; kartlar yeniden üretildi); kendi ürününü tanıtan hesap; `dolandirici` için görünen aldatma işareti; `karar_yok` belirsizlik için değil; kısa etkinlik tek başına kanıt değil; kartlar birbirinden bağımsız; `not` zorunluluğu, `sure_dk` isteğe bağlı.
