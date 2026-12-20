# BotNet

**Sosyal Medyada Koordineli Bot Ağlarının Graf Madenciliği ve LLM Destekli Kanıt Raporlarıyla Tespiti**

Afyon Kocatepe Üniversitesi, Bilgisayar Mühendisliği Bölümü, Bitirme Projesi (Veri Madenciliği) · Aralık 2026

| | |
|---|---|
| Ekip | Murat Enes ULUSOY, Erol ŞEVENK, Faruk AKBAYRAK |
| Danışman | Dr. Öğr. Üyesi Kerem GENCER |

## Ne yapıyor?

Zararlı etkiyi çoğu zaman tek tek hesaplar değil, aynı içeriği ve bağlantıları birlikte yayan **hesap grupları** yaratır. Bu proje:

1. Kripto para ve borsa odaklı 8 subreddit'te (229.622 yazar) hesaplar arası graflar kurar ve **Leiden** ile kümeler çıkarır.
2. Kümeleri, sayıları kodun hesapladığı, LLM'in yalnızca yorumladığı ve her iddiası bir doğrulayıcıdan geçen **RAG küme raporlarıyla** açıklar.
3. Yöntemleri etiketli **TwiBot-22** (1 milyon hesap, resmî bölme) üzerinde ölçer.
4. Her şeyi salt-okuma bir **Streamlit paneli** ile sunar.

İki kural bütün çalışmada geçerlidir: eşik ve model seçimi yalnızca eğitim/doğrulama bölmesinde yapılır (test yalnızca raporlama içindir); bir etiketi üreten bilgi modele ya da kümelemeye **özellik olarak verilmez** (döngüsellik kuralı).

## Başlıca sonuçlar

| Konu | Sonuç |
|---|---|
| Reddit kampanya kümesi | Yanıt grafında (197.377 hesap, 1.007.606 kenar) 87 şüpheliden 48'i tek bir 356 hesaplık kümede toplandı (`rd_k5_1`) |
| Küme kararlılığı | Beş tohumda ARI 0,947, NMI 0,909 (ortalama); ince sınırlar tohuma duyarlı |
| TwiBot-22 hesap skoru | HistGradientBoosting, 53 özellik (profil + içerik, graf/takip özelliği yok): test PR-AUC 0,591, ROC-AUC 0,765, F1 0,572 |
| Graf katkısı | Takip derecesi test PR-AUC'yi +0,018 artırdı ama bot oranıyla ilişkisi bölmeler arasında yön değiştirdiği için teslim edilen modele **alınmadı**; diğer etkileşim graflarının katkısı ±0,002 |
| Etiketleme | 293 kartlık altın set, üç LLM'in çoğunluk oyu, Fleiss κ 0,839 (ikili); zayıf etiket "şüpheli" kuralının precision'ı 0,906 |
| RAG | 448 raporun tamamı otomatik şema/sayı/kaynak kontrolünden geçti; TwiBot-22'de rapor seviyesi ile gerçek bot oranı Spearman ρ = +0,25 |

### Sınırlar (rapordan)

- Reddit'te gerçek etiket yok. Zayıf etiket büyük ölçüde **tek bir kampanyayı** temsil ediyor ve kümeler zenginleşmeye bakılarak seçildiği için oranlar iyimser.
- Altın setin ana turunda insan etiketçi yok (insanla uyum yalnızca 30 kartta ölçüldü).
- TwiBot-22'de hiperparametre ayarı yapılmadı, model 570/600 yinelemede durdu (sınıra yakın), graf sinir ağı ve Cresci-17 dış testi denenmedi.
- Küme üyeliği kampanyaya katılımı kanıtlamaz. Kümede normal kullanıcılar da var.

Ayrıntı ve tüm tablolar için bitirme raporuna bakın.

## Veri ve gizlilik

**Bu depoda yalnızca kod vardır.** Veri Google Drive'da (`02_Veri/`) durur.

- TwiBot-22 / TwiBot-20 verisi kullanım koşulları gereği **ekip dışına çıkmaz**; bu yüzden defterlerin çıktıları temizlenerek yüklenir (Colab: *Düzenle → Tüm çıktıları temizle*). Çıktıda hesap kimliği, kullanıcı adı ya da metin bırakmayın.
- Reddit yazar adları tuzlu SHA-256 ile takma kimliğe çevrilmiştir.
- Şifre ve anahtarlar `.env` dosyalarındadır (`.env.example` şablon). Depoya konmaz.

| Veri seti | Rol |
|---|---|
| Reddit (8 subreddit, Nis–Kas 2026, Arctic Shift arşivi) | Asıl uygulama alanı, etiketsiz (zayıf etiket) |
| TwiBot-22 (1 M hesap) | Ana ölçüm, resmî train/val/test bölmesi |
| TwiBot-20, Cresci-17 | Pilot / kapsam dışı (isteğe bağlı dış test yapılmadı) |
| Bluesky (Jetstream) | Platformlar arası deneme; ortak bağlantı çok az olduğu için kapsam dışı bırakıldı |

## Depo yapısı

```
notebooks/        Colab defterleri (numara sırası boru hattı sırasıdır)
  00-05           TwiBot-22: anlık görüntü, parquet, EDA, temizlik, tweet, Co-URL
  06, 09          Reddit: parquet, kenar
  07, 08, 10      Cresci-17: parquet, EDA, temizlik
  11, 12, 13      Zayıf etiket, altın set, MetaMask tehdit listesi
  14              Graf: TwiBot-22 graf özellikleri, takip ablasyonu, bot skoru
  15              Graf: Reddit Kasım güncellemesi, kümeleme, ARI/NMI
  16              RAG kanıt paketi
graph_analizi.ipynb   İlk graf defteri (Nisan–Ekim koşusu, çıktıları temizlenmiş)
src/              Veri toplama, temizlik, etiketleme ve RAG kanıt betikleri
veritabani/       PostgreSQL + pgvector şeması, yükleme betikleri, hibrit arama,
                  RAG, Streamlit paneli (panel/), Kubernetes (k8s/)
docs/             Karar defteri (kararlar.md), veri sözlüğü, planlar, EDA raporları,
                  etiketleme kılavuzu
data/             Veri yer tutucuları (veri yok), MANIFEST
.github/workflows Panel için test → imaj → deploy
```

Raporda "karar n" diye anılan maddeler `docs/kararlar.md` dosyasındadır.

## Hat nasıl işliyor?

```
Veri toplama / ön işleme (Faruk) ──► Parquet (Drive) ──► Graflar + Leiden + bot skoru (Erol)
                                                    │
        Zayıf etiket + altın set (yalnızca ölçüm) ──┤
                                                    ▼
              PostgreSQL + pgvector (Murat) ◄── graf skorları, küme kartları
                         │
                         ├─► Hibrit arama (tam metin + vektör, RRF k = 60)
                         ├─► RAG küme raporları (kanıt paketi → LLM → doğrulayıcı)
                         └─► Streamlit paneli (salt-okuma)
```

## Çalıştırma

- **Analiz (Colab):** defterleri sırayla çalıştırın. Drive'daki `02_Veri/` klasörü bağlanır, sorgular DuckDB ile parquet üzerinde yapılır. Graf kısmı için gereken paketler: `python-igraph`, `scikit-learn`, `scipy`, `duckdb`, `pandas`.
- **Veritabanı ve RAG:** [`veritabani/README.md`](veritabani/README.md)
- **Panel:** [`veritabani/panel/README.md`](veritabani/panel/README.md). Yerelde `streamlit run app.py`; `PANEL_SIFRE` ile parola korumalı.

### Graf çıktıları (Drive, depoda yok)

| Klasör | İçerik |
|---|---|
| `02_Veri/GRAF_CIKTI/` | TwiBot-22 graf özellikleri, küme tabloları, `bot_skoru_t22_v2.parquet` (53 özellikli, takipsiz, 5 katlı out-of-fold skor) |
| `02_Veri/GRAF_CIKTI_kasim/` | Reddit Kasım koşusu: `graf_skorlari_reddit`, `kume_karti_reddit` (178 küme), `kume_ozet_reddit`, `kenar_reddit_yanit`, `alan_adi_bilesen_reddit`, `tohum_ari_nmi.csv`, `gorseller/` |

Bu tabloların hepsi **tek bir koşudan** gelir. Küme kimlikleri (`rd_k5_1` gibi) koşuya özgüdür. Yeniden çalıştırma farklı kimlikler üretebilir, bu yüzden tablolar birlikte yüklenmelidir.

## Kaynaklar

Kaynakça bitirme raporunun 6. bölümündedir.
