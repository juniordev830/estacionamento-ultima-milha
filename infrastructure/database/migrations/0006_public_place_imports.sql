BEGIN;
CREATE UNIQUE INDEX IF NOT EXISTS places_import_identity_idx ON public.places(id,source_id,provider_place_id);
CREATE TABLE IF NOT EXISTS public.public_place_imports (
    place_id UUID PRIMARY KEY,
    source_id UUID NOT NULL REFERENCES public.data_sources(id),
    provider_id VARCHAR(120) NOT NULL CHECK (provider_id ~ '^[A-Za-z0-9][-_.:A-Za-z0-9]*$'),
    dataset_url TEXT NOT NULL,
    dataset_version VARCHAR(100) NOT NULL,
    license_url TEXT NOT NULL,
    attribution TEXT NOT NULL,
    upstream_sha256 CHAR(64) NOT NULL CHECK(upstream_sha256 ~ '^[0-9a-f]{64}$'),
    payload_sha256 CHAR(64) NOT NULL CHECK(payload_sha256 ~ '^[0-9a-f]{64}$'),
    record_sha256 CHAR(64) NOT NULL CHECK(record_sha256 ~ '^[0-9a-f]{64}$'),
    retrieved_at TIMESTAMPTZ NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(place_id,source_id,provider_id) REFERENCES public.places(id,source_id,provider_place_id),
    UNIQUE(source_id,provider_id)
);
COMMIT;
