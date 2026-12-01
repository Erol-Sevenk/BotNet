# Botnet veritabanı imajı: pgvector'lü PostgreSQL 16 + şema.
# init.sql yalnız veri klasörü BOŞKEN (ilk açılışta) çalışır; veri yükleme betikleri ayrıca çalıştırılır.
FROM pgvector/pgvector:pg16
COPY init.sql /docker-entrypoint-initdb.d/01_init.sql
