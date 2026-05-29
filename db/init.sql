-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Tabel log semua event deteksi
CREATE TABLE IF NOT EXISTS detection_events (
    id          BIGSERIAL PRIMARY KEY,
    event_id    VARCHAR(50) UNIQUE NOT NULL,   -- ID dari Frigate
    camera      VARCHAR(100) NOT NULL,
    event_type  VARCHAR(20) NOT NULL,          -- 'person', 'car', 'motorcycle'
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    snapshot_path TEXT,                        -- path file snapshot crop
    extra       JSONB DEFAULT '{}'             -- data tambahan (bbox, score, dll)
);

-- Tabel hasil face recognition
CREATE TABLE IF NOT EXISTS face_recognitions (
    id              BIGSERIAL PRIMARY KEY,
    event_id        VARCHAR(50) REFERENCES detection_events(event_id),
    matched_person_id BIGINT,                  -- NULL jika wajah tidak dikenal
    confidence      FLOAT,                     -- cosine similarity score (0-1)
    is_watchlist    BOOLEAN DEFAULT FALSE,
    recognized_at   TIMESTAMPTZ DEFAULT NOW()
);

-- Tabel hasil ALPR
CREATE TABLE IF NOT EXISTS plate_recognitions (
    id          BIGSERIAL PRIMARY KEY,
    event_id    VARCHAR(50) REFERENCES detection_events(event_id),
    plate_text  VARCHAR(20),
    confidence  FLOAT,
    is_watchlist BOOLEAN DEFAULT FALSE,
    recognized_at TIMESTAMPTZ DEFAULT NOW()
);

-- Tabel watchlist wajah (referensi — embedding disimpan di Qdrant)
CREATE TABLE IF NOT EXISTS watchlist_persons (
    id          BIGSERIAL PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    nik         VARCHAR(20),
    category    VARCHAR(50) DEFAULT 'blacklist',  -- blacklist, whitelist, vip, staff
    notes       TEXT,
    qdrant_id   VARCHAR(36) UNIQUE,                -- ID di Qdrant vector collection
    photo_path  TEXT,
    enrolled_at TIMESTAMPTZ DEFAULT NOW(),
    enrolled_by VARCHAR(100),
    is_active   BOOLEAN DEFAULT TRUE
);

-- Tabel watchlist plat nomor
CREATE TABLE IF NOT EXISTS watchlist_plates (
    id          BIGSERIAL PRIMARY KEY,
    plate_text  VARCHAR(20) UNIQUE NOT NULL,
    category    VARCHAR(50) DEFAULT 'blacklist',
    notes       TEXT,
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Tabel people counting per zona per jam
CREATE TABLE IF NOT EXISTS people_counts (
    id          BIGSERIAL PRIMARY KEY,
    camera      VARCHAR(100) NOT NULL,
    zone        VARCHAR(100) NOT NULL,
    count       INT NOT NULL DEFAULT 0,
    counted_at  TIMESTAMPTZ NOT NULL
);

-- Indexes untuk query cepat
CREATE INDEX IF NOT EXISTS idx_events_camera ON detection_events(camera);
CREATE INDEX IF NOT EXISTS idx_events_type ON detection_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_time ON detection_events(detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_face_rec_person ON face_recognitions(matched_person_id);
CREATE INDEX IF NOT EXISTS idx_plate_rec_text ON plate_recognitions(plate_text);
CREATE INDEX IF NOT EXISTS idx_plate_watchlist ON watchlist_plates(plate_text) WHERE is_active = TRUE;
