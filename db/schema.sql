-- Bilgi tabanı şeması. Yükleme hattı her çalışmada uygular; her şey IF NOT EXISTS, yani tekrar güvenli.
-- {{EMBED_DIM}} yükleme sırasında ayardaki embedding boyutuyla (1536) değiştirilir.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id            text PRIMARY KEY,           -- manifest.json'daki belge kimliği
    title         text NOT NULL,
    department    text NOT NULL,
    access        text[] NOT NULL,            -- {herkes} ya da rol listesi
    version       text NOT NULL,
    doc_date      date NOT NULL,
    source_file   text NOT NULL,
    content_hash  text NOT NULL,              -- değişmeyen belge yeniden işlenmez
    ingested_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
    id           bigserial PRIMARY KEY,
    document_id  text NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index  int  NOT NULL,
    section      text NOT NULL,               -- kaynak gösterimi için bölüm başlığı
    content      text NOT NULL,
    access       text[] NOT NULL,             -- belgeden kopyalanır: aramada tek tabloda filtrelenir
    embedding    vector({{EMBED_DIM}}) NOT NULL,
    UNIQUE (document_id, chunk_index)
);

-- Belgenin kimi/neyi kapsadığını söyleyen cümle (yüklemede model üretir). ALTER: eski tabloya da eklensin.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS scope text NOT NULL DEFAULT '';

-- Yaklaşık en-yakın-komşu araması (kosinüs benzerliği)
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
-- Rol filtresi (AI-7)
CREATE INDEX IF NOT EXISTS chunks_access_idx ON chunks USING gin (access);
