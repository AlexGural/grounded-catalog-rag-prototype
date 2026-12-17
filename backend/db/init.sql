CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS cities (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS hotels (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    city_id INTEGER NOT NULL REFERENCES cities(id),
    description TEXT NOT NULL DEFAULT '',
    embedding vector(384) NOT NULL
);
CREATE INDEX IF NOT EXISTS hotels_city_id_idx ON hotels (city_id);

CREATE INDEX IF NOT EXISTS hotels_embedding_idx
    ON hotels USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS experiences (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL CHECK (
        category IN ('freizeitpark', 'musical', 'wellness', 'staedtereise', 'konzert', 'festival', 'zoo')
    ),
    city_id INTEGER NOT NULL REFERENCES cities(id),
    venue TEXT NOT NULL,
    date_from DATE NOT NULL,
    date_to DATE NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price_from NUMERIC(10, 2) NOT NULL CHECK (price_from >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'EUR',
    embedding vector(384) NOT NULL,
    CHECK (date_from <= date_to)
);
CREATE INDEX IF NOT EXISTS experiences_city_id_idx ON experiences (city_id);

CREATE INDEX IF NOT EXISTS experiences_embedding_idx
    ON experiences USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS hotel_addons (
    id SERIAL PRIMARY KEY,
    hotel_id INTEGER NOT NULL REFERENCES hotels(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'EUR',
    embedding vector(384) NOT NULL
);

CREATE INDEX IF NOT EXISTS hotel_addons_embedding_idx
    ON hotel_addons USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS hotel_addons_hotel_id_idx ON hotel_addons (hotel_id);
