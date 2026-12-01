-- Cidade 360: estrutura geográfica inicial.
-- Requer PostgreSQL e PostGIS instalados. Executar primeiro em banco de desenvolvimento.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE cities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ibge_code CHAR(7) UNIQUE,
    name VARCHAR(120) NOT NULL,
    state_code CHAR(2) NOT NULL,
    country_code CHAR(2) NOT NULL DEFAULT 'BR',
    timezone VARCHAR(64) NOT NULL DEFAULT 'America/Sao_Paulo',
    boundary GEOMETRY(MultiPolygon, 4326),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT cities_ibge_code_format CHECK (ibge_code IS NULL OR ibge_code ~ '^[0-9]{7}$'),
    CONSTRAINT cities_state_code_valid CHECK (state_code IN (
        'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO',
        'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI',
        'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'
    )),
    CONSTRAINT cities_country_brazil CHECK (country_code = 'BR')
);

CREATE INDEX cities_name_state_idx ON cities (LOWER(name), state_code);
CREATE INDEX cities_boundary_gist_idx ON cities USING GIST (boundary);

CREATE TABLE neighborhoods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    city_id UUID NOT NULL REFERENCES cities(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    slug VARCHAR(140) NOT NULL,
    boundary GEOMETRY(MultiPolygon, 4326),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT neighborhoods_city_slug_unique UNIQUE (city_id, slug),
    CONSTRAINT neighborhoods_id_city_unique UNIQUE (id, city_id)
);

CREATE INDEX neighborhoods_city_name_idx ON neighborhoods (city_id, LOWER(name));
CREATE INDEX neighborhoods_boundary_gist_idx ON neighborhoods USING GIST (boundary);

CREATE TABLE categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_id UUID REFERENCES categories(id) ON DELETE RESTRICT,
    slug VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    description VARCHAR(500),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(160) NOT NULL,
    source_type VARCHAR(24) NOT NULL,
    base_url TEXT,
    attribution TEXT,
    license_url TEXT,
    terms_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT data_sources_type_valid CHECK (source_type IN (
        'PUBLIC', 'PARTNER', 'BUSINESS', 'COMMUNITY', 'PROVIDER', 'MANUAL'
    ))
);

CREATE TABLE places (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    city_id UUID NOT NULL REFERENCES cities(id) ON DELETE RESTRICT,
    neighborhood_id UUID,
    category_id UUID NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    source_id UUID REFERENCES data_sources(id) ON DELETE SET NULL,
    provider_place_id VARCHAR(200),
    name VARCHAR(160) NOT NULL,
    description TEXT,
    address TEXT,
    location GEOGRAPHY(Point, 4326) NOT NULL,
    opening_hours JSONB,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    last_verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT places_status_valid CHECK (status IN ('PENDING', 'ACTIVE', 'INACTIVE', 'REJECTED')),
    CONSTRAINT places_neighborhood_city_fk FOREIGN KEY (neighborhood_id, city_id)
        REFERENCES neighborhoods(id, city_id) ON DELETE RESTRICT,
    CONSTRAINT places_provider_identity_unique UNIQUE (source_id, provider_place_id)
);

CREATE INDEX places_city_category_idx ON places (city_id, category_id, status);
CREATE INDEX places_city_name_idx ON places (city_id, LOWER(name));
CREATE INDEX places_location_gist_idx ON places USING GIST (location);

CREATE TABLE price_observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    place_id UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE RESTRICT,
    item_name VARCHAR(180) NOT NULL,
    normalized_item_key VARCHAR(180),
    amount NUMERIC(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL DEFAULT 'BRL',
    unit VARCHAR(40) NOT NULL,
    source_type VARCHAR(16) NOT NULL,
    verification_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    observed_at TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT price_amount_positive CHECK (amount > 0),
    CONSTRAINT price_currency_format CHECK (currency ~ '^[A-Z]{3}$'),
    CONSTRAINT price_source_type_valid CHECK (source_type IN ('BUSINESS', 'PARTNER', 'COMMUNITY', 'ESTIMATED')),
    CONSTRAINT price_verification_valid CHECK (verification_status IN ('PENDING', 'VERIFIED', 'REJECTED', 'STALE')),
    CONSTRAINT price_validity_after_observation CHECK (valid_until IS NULL OR valid_until > observed_at)
);

CREATE INDEX price_observations_place_item_idx
    ON price_observations (place_id, normalized_item_key, observed_at DESC);
CREATE INDEX price_observations_status_time_idx
    ON price_observations (verification_status, observed_at DESC);

COMMIT;
