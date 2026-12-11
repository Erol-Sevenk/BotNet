-- Botnet / Sosyal Ağ Madenciliği — PostgreSQL + pgvector şeması (servis / RAG katmanı)
-- Docker ilk açılışta bu dosyayı çalıştırır (db/docker-compose.yml).
-- Not: Eski kurulumlarda eksik sütunları yükleme betikleri ALTER TABLE ... IF NOT EXISTS ile ekler.

CREATE EXTENSION IF NOT EXISTS vector;

-- Hesaplar (Reddit, TwiBot-22, ...)
CREATE TABLE actors (
    actor_id          TEXT PRIMARY KEY,
    platform          VARCHAR(20) NOT NULL,          -- Reddit | X | Bluesky
    dataset_source    VARCHAR(30) NOT NULL,          -- reddit_live | twibot22 | ...
    username          TEXT,
    created_at        TIMESTAMPTZ,
    followers_count   BIGINT,
    following_count   BIGINT,
    post_count        BIGINT,
    is_bot            BOOLEAN,       -- TwiBot: gerçek etiket; Reddit: yalnız zayıf etiketli şüpheliler TRUE, diğerleri NULL
    label_type        VARCHAR(20),   -- ground_truth | weak | unlabeled
    split             VARCHAR(20),   -- TwiBot resmi train/val/test
    pagerank_score    DOUBLE PRECISION,  -- graf ekibi; boş = grafta yok (NULL, NaN değil)
    betweenness_score DOUBLE PRECISION,
    cluster_id        VARCHAR(50),       -- tek Leiden koşusuna ait, kalıcı kimlik değil
    bot_score         DOUBLE PRECISION,  -- TwiBot-22 model bot olasılığı (OOF; performans iddiası değil)
    secim             VARCHAR(20) DEFAULT 'pilot'  -- pilot (şüpheli/altın set ağırlıklı, taraflı) | kume_rastgele (scripts/rastgele_yukle.py)
);

-- İçerikler + vektör + tam metin arama
CREATE TABLE contents (
    content_id       TEXT PRIMARY KEY,
    actor_id         TEXT REFERENCES actors(actor_id),
    platform         VARCHAR(20) NOT NULL,
    dataset_source   VARCHAR(30) NOT NULL,
    content_type     VARCHAR(20),
    text_content     TEXT NOT NULL,
    created_at       TIMESTAMPTZ,
    engagement_score BIGINT,
    embedding        vector(384),    -- all-MiniLM-L6-v2 (scripts/vektorle.py)
    text_search      tsvector GENERATED ALWAYS AS (to_tsvector('english', COALESCE(text_content, ''))) STORED
);

-- Paylaşılan linkler
CREATE TABLE urls (
    url_row_id     SERIAL PRIMARY KEY,
    content_id     TEXT,
    actor_id       TEXT,
    platform       VARCHAR(20) NOT NULL,
    dataset_source VARCHAR(30) NOT NULL,
    url            TEXT,
    url_norm       TEXT,             -- kısa link açıldıysa hedef adres
    domain         TEXT,
    is_shortener   BOOLEAN,
    created_at     TIMESTAMPTZ,
    threat_score   DOUBLE PRECISION DEFAULT 0.0,  -- 1 = MetaMask kara listesinde (yalnız RAG/rapor, modele özellik değil)
    threat_source  TEXT,
    threat_domain  TEXT
);

-- Hesaplar arası kenarlar (yanıt, co_url, mention, retweet, ...)
CREATE TABLE interactions (
    interaction_id   SERIAL PRIMARY KEY,
    source_actor_id  TEXT,
    target_actor_id  TEXT,
    target_url       TEXT,
    interaction_type VARCHAR(30) NOT NULL,
    weight           BIGINT DEFAULT 1,
    platform         VARCHAR(20) NOT NULL,
    dataset_source   VARCHAR(30) NOT NULL
);

-- Altın set (Faruk): LLM konsensüsü + 30 deneme kartında insan referansı
CREATE TABLE altin_set (
    kart_no        VARCHAR(10) PRIMARY KEY,
    actor_id       TEXT,
    katman         VARCHAR(5),       -- Y | S | R
    alt_katman     VARCHAR(20),
    agirlik        DOUBLE PRECISION, -- oranlar bu ağırlıkla hesaplanır
    deneme         BOOLEAN,
    son_etiket     VARCHAR(20),      -- normal | koordineli | dolandirici | otomatik_zararsiz | karar_yok
    supheli        BOOLEAN,          -- koordineli/dolandirici = TRUE, karar_yok = NULL
    oy             INT,
    cogunluk       VARCHAR(20),
    etiket_claude  VARCHAR(20), guven_claude INT,
    etiket_gemini  VARCHAR(20), guven_gemini INT,
    etiket_glm     VARCHAR(20), guven_glm    INT,
    belirsiz       BOOLEAN,          -- değerlendirmede ayrı raporla / dışarıda bırak
    belirsiz_neden TEXT,
    etiket_kaynagi TEXT,
    kilavuz_surumu VARCHAR(10)
);
-- Diğer tablolar betiklerle oluşturulur: cluster_summaries_reddit, cluster_summaries_t22,
-- cluster_cards_reddit, domain_components_reddit (kume_ozet_yukle.py), actor_features_t22 (ek_yukle.py).

CREATE INDEX idx_contents_embedding   ON contents USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_contents_text_search ON contents USING GIN (text_search);
CREATE INDEX idx_contents_actor       ON contents (actor_id);
CREATE INDEX idx_contents_source      ON contents (dataset_source);
CREATE INDEX idx_actors_cluster       ON actors (cluster_id);
CREATE INDEX idx_actors_pagerank      ON actors (pagerank_score DESC);
CREATE INDEX idx_actors_source        ON actors (dataset_source);
CREATE INDEX idx_urls_actor           ON urls (actor_id);
CREATE INDEX idx_urls_domain          ON urls (domain);
CREATE INDEX idx_urls_threat          ON urls (threat_score) WHERE threat_score > 0;
CREATE INDEX idx_interactions_source  ON interactions (source_actor_id);
CREATE INDEX idx_interactions_target  ON interactions (target_actor_id);
CREATE INDEX idx_altin_actor          ON altin_set (actor_id);
