-- Additive snapshot, without replacing any manually maintained city boundary.
BEGIN;
ALTER TABLE public.cities ADD COLUMN IF NOT EXISTS has_legacy_boundary BOOLEAN
    GENERATED ALWAYS AS (boundary IS NOT NULL) STORED;
CREATE UNIQUE INDEX IF NOT EXISTS cities_boundary_id_code_idx ON public.cities(id,ibge_code);
CREATE TABLE IF NOT EXISTS public.municipal_boundaries (
    city_id UUID PRIMARY KEY,
    ibge_code CHAR(7) NOT NULL UNIQUE CHECK (ibge_code ~ '^[0-9]{7}$'),
    source_url TEXT NOT NULL,
    source_version VARCHAR(60) NOT NULL CHECK (source_version='IBGE Malhas API v3; qualidade maxima'),
    payload_sha256 CHAR(64) NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    retrieved_at TIMESTAMPTZ NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    boundary GEOMETRY(MultiPolygon,4326) NOT NULL,
    FOREIGN KEY(city_id,ibge_code) REFERENCES public.cities(id,ibge_code),
    CHECK (source_url = 'https://servicodados.ibge.gov.br/api/v3/malhas/municipios/'||ibge_code||'?formato=application/vnd.geo%2Bjson&qualidade=maxima'),
    CHECK (NOT ST_IsEmpty(boundary) AND ST_IsValid(boundary)
           AND ST_NPoints(boundary) <= 200000
           AND ST_XMin(boundary) >= -75 AND ST_XMax(boundary) <= -25
           AND ST_YMin(boundary) >= -35 AND ST_YMax(boundary) <= 6)
);
COMMIT;
