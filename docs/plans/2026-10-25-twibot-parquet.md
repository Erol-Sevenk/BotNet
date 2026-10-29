# Plan — TwiBot → Parquet (2026-10-25)

**Durum:** Onaylandı (2026-10-25). Üst plan: [2026-10-24-twibot-yukleme.md](2026-10-24-twibot-yukleme.md) 5. adım.

## Bağlam
- Ekip kararı (2026-10-25, `docs/kararlar.md`): analiz/işleme Parquet + DuckDB.
- Yerelde zip doğrulanamadı (Drive for Desktop kapalı) → TwiBot-20-Format22 zip içeriği not defterinin ilk adımında doğrulanır.

## Betik — `src/twibot_to_parquet.py <ham_klasörü> <çıktı_klasörü>`
TwiBot-22 ve TwiBot-20-Format22 için aynı betik; dönüşümleri DuckDB yapar (belleğe almadan).

| Girdi | Çıktı | Not |
|---|---|---|
| `label.csv` + `split.csv` | `label.parquet` (`id, label, split`) | Birleştirilir; eşleşmeyen satır sayısı yazdırılır |
| `edge.csv` (6,2 GB) | `edge/relation=<tip>/…parquet` (`source_id, target_id`) | İlişki tipine göre bölünür; sütunlar başlıktaki adla seçilir (sıra farkına dayanıklı) |
| `user.json` | `user.parquet` | `public_metrics` sütunlara açılır, `created_at` zaman damgası, iç içe alanlar JSON metni |
| `list.json`, `hashtag.json` | `list.parquet`, `hashtag.parquet` | Varsa; `own`/`membership`/`contain` kenarlarını yorumlamak için |
| `tweet_*.json` | — | 7. adım |

- Önce `<çıktı>.tmp`'e yazar, bitince adını değiştirir → yarıda kesilirse bozuk çıktı kalmaz. Hedef varsa durur.
- Kontrol çıktısı yalnız sayılar: tablo satır sayıları, ilişki başına kenar, split × label. Hedef: 1 M kullanıcı, 170.185.937 kenar. Ham satır yazdırılmaz.

## Not defteri — `notebooks/01_twibot_parquet.ipynb`
Token kurulumu → repo klonu → Drive bağlama → zip içeriği doğrulama + yerel diske açma → betik (iki veri seti) Colab yerel diskine → `02_Veri/İŞLENMİŞ/twibot22/`, `twibot20/` (önce `.tmp` adıyla kopya, sonra ad değişikliği).
- Sapma: EDA not defteri `02_twibot_eda.ipynb` olur.

## Test
Gerçek biçimi taklit eden küçük sahte veriyle yerelde (tek satırlık JSON dizisi, `source_id,relation,target_id`). Gerçek çalıştırma Faruk'ta, Colab'da.

## İlerleme
- ✅ 2026-10-25: betik + not defteri yazıldı; sahte veriyle yerelde denendi (DuckDB 2.0): label birleşimi (eşleşmeyenler dahil), edge bölme, `public_metrics` açma, `created_at` → TIMESTAMPTZ, iç içe/yalnız-null alanlar → JSON metni, hedef varsa durma; not defterinin zip hücresi sahte zip'le denendi.
- ✅ 2026-10-26 TwiBot-22 Colab'da dönüştürüldü (3 dk): `label` 1.000.000 (eksik label/split 0), `edge` 170.185.937 / 14 tip, `user` 1.000.000 × 17 sütun (created_at boş 0), `list` 21.870, `hashtag` 5.146.289. Makaledeki sayılarla birebir.
- ⚠️ TwiBot-20-Format22 zip'inde `user.json` yok: kullanıcılar `node.json`'da (5,77 GB, tek satırlık dizi, kullanıcı + tweet karışık, ilk kayıt kullanıcı ve alanları TwiBot-22 `user.json` ile aynı). CSV başlıkları TwiBot-22 ile aynı. Ayrıca `user_info.pt` (0,72 GB, yazarların hazır tensörü) ve `test.ipynb` — kullanılmıyor.
- ✅ 2026-10-29 (onaylı sapma): `user.json` yoksa `node.json`'dan yalnız `u…` kayıtları, ilk kullanıcı kaydının alanları ve sırasıyla alınır (TwiBot-22 `user.parquet` ile aynı şema; sahte veride doğrulandı). Not defteri: zip hücresi `node.json`'u açar, kopya hücresi yerelde olmayan veri setini atlar. Not: birleşik şema yüzünden TwiBot-20 `entities` JSON'unda tweet'e özgü anahtarlar `null` olarak görünür.
- 2026-10-29 TwiBot-20 ilk çalıştırma: `label` 229.580 (etiketli 11.826; `support` 217.754 etiketsiz komşu), `edge` 33.716.171 / 3 tip (post 33.488.192 · friend 117.110 · follow 110.869), `user` 229.580 × 17 — **ama `created_at` tümü boş.** Biçim denetimi (rakam→9, harf→a): 229.484 kayıt `aaa aaa 99 99:99:99 +9999 9999 ` (Twitter v1.1, sonda boşluk), 96 kayıtta yok.
- ✅ Düzeltme: `created_at` önce TIMESTAMPTZ'ye, olmazsa `try_strptime(trim(…), '%a %b %d %H:%M:%S %z %Y')`; iki biçim sahte veride doğrulandı, TwiBot-22 sonucu değişmez.
- ✅ 2026-10-29 TwiBot-20 yeniden çalıştırıldı: diğer sayılar aynı, `created_at boş 96`. Drive'daki `İŞLENMİŞ/twibot20/user.parquet` içerikten doğrulandı (229.580 satır, 96 boş), 0,21 GB.
- Ders: kopya hücresinin sonundaki `flush_and_unmount` Drive'ı ayırıyordu; yeniden çalıştırmada kopya yerel diske gitti. Not defteri düzeltildi (`33ee837`): kopya hücresi Drive bağlı değilse durur, ayırma ayrı son hücrede. Drive'da görünen dosya saati = dönüşüm saati (`copytree` mtime'ı korur).
- **5. adım tamam.**
