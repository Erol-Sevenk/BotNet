# Plan — TwiBot-20/22 Ekip Erişimi, Yükleme ve EDA (2026-10-24)

**Durum:** Onaylandı (2026-10-24)

## Bağlam
- `twibot_access` grubunda yalnız Faruk (gmail hesabı) üye; onay e-postası **ekip içi paylaşıma izin veriyor**.
- Kaynak dosyaların sahibi `bunsenfeng` → doğrudan yeniden paylaşılamaz; Faruk'un Drive'ında kopya alınır.
- Ekibin hepsinde Colab Pro var; işlem Colab'da yapılır. Colab yalnız not defterini çalıştıran hesabın Drive'ını bağlar.
- TwiBot-22 ≈ 105 GB, bunun 97 GB'ı `tweet_0..8.json`. Önce tweet'siz çekirdek (~7 GB).

## Kararlar
- **Ekip klasörü:** Ortak proje klasörü `Botnet -Veri Madenciliği/02_Veri/HAM/` → `Twibot22/`, `Twibot20/` (salt-okunur kabul edilir). Kopyaların sahibi Faruk → kota Faruk'un 5 TB'ından düşer.
- **Kopya:** Drive API `files.copy` ile sunucu tarafında, adlar korunarak; Colab'a/yerele inmez. Sabit sürüm sağlar (`edge.csv` 2025'te güncellenmiş).
- **MANIFEST:** `HAM/MANIFEST.csv` — boyut, Drive md5, kaynak dosya id'si, kaynaktaki değiştirilme tarihi, kopya tarihi. 105 GB için ayrıca SHA-256 hesaplanmaz.
- **Ekip üyeleri:** `Botnet -Veri Madenciliği` klasörünü kendi Drive'ım'a kısayol olarak ekler, Colab'ı kendi hesabıyla kullanır.
- **Araçlar:** CSV için DuckDB (belleğe almadan Parquet'e yazar), büyük JSON için ijson (akış).
- **Gizlilik/lisans:** Veri ekip dışına çıkmaz; not defteri çıktılarında ham tweet/kullanıcı satırı bırakılmaz.

## Adımlar
0. Ekip Drive'ında `02_Veri/HAM/Twibot20`, `Twibot22` klasörleri (Faruk, elle). ✅
1. Envanter güncellemesi: readme bulguları, Drive kotası, ekip erişim düzeni.
2. `requirements.txt`: `duckdb`, `ijson`.
3. `notebooks/00_twibot_snapshot.ipynb`: kaynak → `HAM/` kopyası + MANIFEST (Faruk Colab'da çalıştırır).
4. Biçim keşfi: JSON dizi mi / JSON Lines mı; ID önekleri (`u`, `t`, `l`, `h`?).
5. `src/twibot_to_parquet.py`: label, split, user, edge → Parquet (`02_Veri/İŞLENMİŞ/`); edge ilişki tipine göre bölünür. TwiBot-20-Format22 ve TwiBot-22 için aynı betik.
6. `notebooks/02_twibot_eda.ipynb` (01 Parquet dönüşümü oldu): sınıf dengesi, split, eksik değerler, derece dağılımı, ilişki × (kaynak, hedef öneki) tablosu, 20↔22 ID çakışması.
7. (Sonra) tweet'ler ijson ile dosya dosya; temel model + BotRGCN.

## İlerleme (2026-10-24)
- ✅ 1 Envanter · ✅ 2 requirements · ✅ 3 Kopya: 20 dosya, 119,8 GB (ondalık; Drive'da ≈ 112 GiB), ATLANDI/FARKLI yok — ⦸ simgeli TwiBot-20 dosyaları da kopyalandı. Sunucu tarafı kopya 19 sn sürdü.
- Kaynak sürümleri (`HAM/MANIFEST.csv`): `edge.csv` 2025-04-10, `tweet_0.json` 2025-01-27, `TwiBot-20-Format22.zip` 2024-09-21, `Twibot-20.zip` 2025-08-05.

- ✅ Repo: yerel çalışma https://github.com/Erol-Sevenk/BotNet `main`'e taşındı (`edd0c01`; ekip doğrudan `main`'e commit'i onayladı).
- ✅ 4 Biçim keşfi (TwiBot-22, Drive for Desktop üzerinden dosya başları): bulgular envanterde. Önemli: JSON'lar tek satırlık dizi, `edge.csv` sırası `source_id,relation,target_id`, iç referanslar öneksiz tamsayı. TwiBot-20-Format22 zip içinde → 5. adımda doğrulanacak.
- ✅ Otomatik arşiv: Drive for Desktop kuruldu, `DRIVE_EXPORT_DIR` = `G:\.shortcut-targets-by-id\<klasör id>\…\HAM\osint-feeds` (kısayol `Drive'ım` altında dosya olarak görünüyor, gerçek yol bu); `export` denemesi başarılı.
- ✅ Yerel ham veri setleri (`data/raw/*`) aynı klasör adlarıyla `02_Veri/HAM/` altına elle yüklendi; doğrulama: repodaki `data/raw/MANIFEST.csv`.

## Sıradaki (oturum 2026-10-24'te durduruldu)
- ✅ **5. adım** (2026-10-29): [2026-10-25-twibot-parquet.md](2026-10-25-twibot-parquet.md) — TwiBot-22 (4,67 GB) ve TwiBot-20 (0,21 GB) `02_Veri/İŞLENMİŞ/` altında.
- ✅ **6. adım** (2026-10-29): [2026-10-29-twibot-eda.md](2026-10-29-twibot-eda.md) — bulgular `docs/twibot-eda-raporu.md`.
- **Sıradaki:** veri sözlüğü (`docs/veri-sozlugu.md`), sonra 7. adım.
- **Ön koşul (her ekip üyesi kendi hesabıyla):** GitHub **classic** token, yalnız `repo` kapsamı, süreli → Colab Gizli anahtarlar'a `GITHUB_TOKEN`. Fine-grained token başkasının kişisel reposunda collaborator erişimini desteklemiyor (GitHub belgeleri). Faruk ✅ (klon denemesi OK). Kurulum adımları 5. adımın not defterinin başına yazılacak.

## Ek — Otomatik arşiv kopyası (2026-10-24, onaylandı)
- **Sorun:** `url_archive.sqlite` yalnız Faruk'un bilgisayarında, günde 2 kez yazılıyor; canlı SQLite dosyası senkron klasörüne konursa yazma anında bozuk kopya oluşabilir.
- **Karar:** `collect_feeds.py` her çalıştırmanın sonunda `url_archive.sqlite` + `vt_domains.sqlite` için SQLite backup API ile anlık görüntü alır, `.tmp` adıyla kopyalayıp ad değiştirir → `DRIVE_EXPORT_DIR` (Drive for Desktop: `02_Veri/HAM/osint-feeds/`). Değişken boşsa davranış değişmez; toplayıcı ekipte tek bilgisayarda çalışır.
- **Deneme:** `python src/collect_feeds.py export` yalnız kopyalar.
- **Kurulum (Faruk):** Drive for Desktop (gmail hesabı) → ortak klasörü Drive'ım'a kısayol olarak ekle → yolu `.env`'e yaz → `export` ile dene.
