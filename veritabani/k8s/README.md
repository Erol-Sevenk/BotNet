# Kubernetes kurulumu

İki iş yükü, `botnet` namespace'inde:

| Kaynak | Ne | Not |
|---|---|---|
| `postgres` StatefulSet + Service | PostgreSQL 16 + pgvector (`veritabani/db/Dockerfile`, şema imajın içinde) | 5 Gi kalıcı disk; init.sql yalnız ilk açılışta çalışır |
| `panel` Deployment + Service | Streamlit paneli (`veritabani/panel/Dockerfile`) | NodePort 30851; sağlık kontrolü `/_stcore/health` |
| `botnet-db` Secret | DB kullanıcı / şifre, panel parolası | **elle oluşturulur, repoda yok** (`secret.example.yaml`) |

## A) Yerelde (Docker Desktop → Settings → Kubernetes → Enable)

```bash
docker build -t botnet-db:yerel veritabani/db
docker build -t botnet-panel:yerel veritabani/panel
kubectl create namespace botnet
kubectl -n botnet create secret generic botnet-db --from-literal=POSTGRES_USER=admin --from-literal=POSTGRES_PASSWORD=<sifre> --from-literal=POSTGRES_DB=botnet_db --from-literal=PANEL_SIFRE=<parola>
kubectl apply -k veritabani/k8s
kubectl -n botnet get pods                     # ikisi de Running/Ready olmalı
```

Panel: http://localhost:30851

**Veriyi yükleme:** Kümedeki veritabanı boş şemayla açılır. Mevcut yükleme betikleri `localhost:5432`'ye bağlandığı için:

```bash
kubectl -n botnet port-forward svc/postgres 5432:5432
```

açıkken (Docker'daki eski `botnet_postgres` konteynerini durdurup) betikleri her zamanki sırayla çalıştır.
Not: port-forward açıkken 5432 portunu Docker'daki konteyner kullanmamalı.

## B) VPS'te (internetten erişilebilir)

1. 4 GB+ RAM'li bir Linux sunucuya k3s kur: `curl -sfL https://get.k3s.io | sh -`
2. Secret'ı yukarıdaki gibi oluştur (`PANEL_SIFRE` zorunlu).
3. `/etc/rancher/k3s/k3s.yaml` içeriğini al, `server: https://127.0.0.1:6443` satırını sunucunun IP'siyle değiştir,
   GitHub repo → Settings → Secrets → Actions → **KUBECONFIG** olarak ekle.
4. Bundan sonra `main`'e her push: test → imajlar GHCR'a → kümede güncellenir (`.github/workflows/panel.yml`).
   GHCR paketleri private ise kümeye `imagePullSecret` eklemek ya da paketleri public yapmak gerekir.
5. Alan adı / HTTPS için k3s'in Traefik'iyle bir Ingress eklenebilir (şimdilik NodePort: `http://<ip>:30851`).
