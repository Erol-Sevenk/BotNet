# Pilot + Erol'un dosyaları -> tek zip (pilot hesaplarına süzülmüş), tarayıcıya indir
import os, zipfile, shutil, subprocess, duckdb
from google.colab import files
VERI = "/content/drive/MyDrive/Botnet -Veri Madenciliği/02_Veri"
G_DRIVE = f"{VERI}/GRAF_CIKTI"
O = "/content/pilot_out"; P = "/content/paket"; GL = "/content/graf"
os.makedirs(P, exist_ok=True); os.makedirs(GL, exist_ok=True)
for f in ["graf_skorlari_reddit", "kume_karti_reddit", "alan_adi_bilesen_reddit",
          "bot_skoru_t22", "hesap_icerik_ozellik_t22", "kenar_t22_etkilesim"]:
    subprocess.run(["cp", f"{G_DRIVE}/{f}.parquet", f"{GL}/{f}.parquet"], check=True)
for f in ["t22_actors", "t22_contents", "t22_urls"]:
    shutil.copy(f"{O}/{f}.parquet", f"{P}/{f}.parquet")
for f in ["graf_skorlari_reddit", "kume_karti_reddit", "alan_adi_bilesen_reddit"]:
    shutil.copy(f"{GL}/{f}.parquet", f"{P}/{f}.parquet")   # üçü aynı Leiden koşusu, birlikte

con = duckdb.connect()
con.execute(f"CREATE TEMP TABLE pilot AS SELECT CAST(actor_id AS VARCHAR) AS actor_id FROM '{O}/t22_actors.parquet'")
def kimlik(dosya):
    kol = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{dosya}'").fetchall()]
    return kol, next(c for c in ["actor_id", "author_id", "id", "user_id"] if c in kol)
for ad, cikti in [("bot_skoru_t22", "t22_bot_skoru"), ("hesap_icerik_ozellik_t22", "t22_icerik_ozellik")]:
    kol, k = kimlik(f"{GL}/{ad}.parquet")
    con.execute(f"COPY (SELECT * FROM '{GL}/{ad}.parquet' WHERE CAST({k} AS VARCHAR) IN (SELECT actor_id FROM pilot)) TO '{P}/{cikti}.parquet' (FORMAT PARQUET)")
    print(ad, "sütunlar:", kol)
kol = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{GL}/kenar_t22_etkilesim.parquet'").fetchall()]
s, d = (("src", "dst") if "src" in kol else ("source_id", "target_id"))
con.execute(f"""COPY (SELECT * FROM '{GL}/kenar_t22_etkilesim.parquet'
    WHERE CAST({s} AS VARCHAR) IN (SELECT actor_id FROM pilot) OR CAST({d} AS VARCHAR) IN (SELECT actor_id FROM pilot))
    TO '{P}/t22_etkilesim.parquet' (FORMAT PARQUET)""")
print("kenar sütunlar:", kol)

z = "/content/pilot_paket.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(os.listdir(P)):
        n = con.execute(f"SELECT COUNT(*) FROM '{P}/{f}'").fetchone()[0]
        print(f"{f}: {n:,} satır"); zf.write(f"{P}/{f}", f)
print(f"\npilot_paket.zip: {os.path.getsize(z)/1e6:.1f} MB")
files.download(z)
