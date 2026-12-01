# Botnet paneli (Streamlit)

Ekibin bütün çıktılarını tek ekranda gösteren, **salt-okuma** panel. Veriyi `veritabani/db` şemasındaki
PostgreSQL'den okur; hiçbir şeyi değiştiremez (bağlantı `readonly`).

| Sayfa | Ne gösterir | Kaynak tablolar |
|---|---|---|
| Genel bakış | hesap / içerik / link / kara liste / küme sayıları, kaynak ve etiket dağılımı | actors, contents, urls, interactions |
| Küme gezgini | kümelerin şüpheli oranı ve kara liste linki; seçilen kümenin hesapları, alan adları, içerikleri | actors, urls, contents, cluster_cards_reddit |
| Hesap detayı | bir hesabın graf skorları, bot skoru, altın set etiketi, içerik / link / etkileşimleri | actors, altin_set, contents, urls, interactions |
| Ağ grafiği | kümenin etkileşim ağı (interaktif, pyvis); renk = etiket, boyut = PageRank | actors, interactions |
| Tehdit / kara liste | MetaMask eşleşen alan adları, kümeler, zaman, en çok yayan hesaplar | urls, actors |
| Altın set ve erken uyarı | etiket dağılımı, zayıf etiket × altın set, katman oranları; eşik aşan kümeler | altin_set, actors, urls |

Kenar çubuğundaki **Veri kaynağı** (Hepsi / Reddit / TwiBot-22) tüm sayfaları filtreler.
Yeni gösterge eklemek: `sayfalar/` altına bir `.py` dosyası yaz, `app.py` içindeki `st.navigation` listesine ekle;
sorgular için `db.sorgu(sql, params)` kullan (5 dk önbellekli).

## Yerelde çalıştırma (Docker'daki mevcut veritabanıyla)

```bash
cd veritabani/panel
pip install -r requirements.txt
copy .streamlit\secrets.toml.example .streamlit\secrets.toml   # şifreyi .env'dekiyle doldur
streamlit run app.py                                          # http://localhost:8501
```

## Test

```bash
pip install -r requirements-dev.txt
set POSTGRES_PASSWORD=...   (Linux/mac: export)
python -m pytest -q tests    # her sayfa × her kaynak hatasız açılıyor mu + bağlantı gerçekten salt-okuma mı
```

## Parola

`PANEL_SIFRE` ortam değişkeni (ya da secrets.toml'da `panel_sifre`) ayarlıysa panel parola sorar.
**İnternete açılan her kurulumda ayarla:** TwiBot-22 verisi ekip dışına çıkmamalı.

## Kubernetes ve otomatik deploy

Bkz. `veritabani/k8s/README.md` ve `.github/workflows/panel.yml`.
