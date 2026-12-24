-- Explicitly apply after 0001, in a selected development database.
BEGIN;
CREATE TABLE IF NOT EXISTS public.ibge_municipal_imports (
    id UUID PRIMARY KEY,
    source_url TEXT NOT NULL DEFAULT 'https://servicodados.ibge.gov.br/api/v1/localidades/municipios',
    payload_sha256 CHAR(64) NOT NULL UNIQUE,
    record_count INTEGER NOT NULL CHECK (record_count BETWEEN 1 AND 10000),
    retrieved_at TIMESTAMPTZ NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (source_url = 'https://servicodados.ibge.gov.br/api/v1/localidades/municipios'),
    CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    CHECK (retrieved_at <= imported_at)
);
-- The Localidades API does not specify timezone; only new imported rows use NULL.
ALTER TABLE public.cities ALTER COLUMN timezone DROP NOT NULL;
ALTER TABLE public.cities ADD COLUMN IF NOT EXISTS ibge_import_id UUID
    REFERENCES public.ibge_municipal_imports(id) ON DELETE RESTRICT;
-- Refuse to continue if an incompatible manually added foreign key/column
-- is present instead of the expected versioned migration.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_attribute a
        JOIN pg_constraint c ON c.conrelid=a.attrelid AND c.conkey=ARRAY[a.attnum]
        WHERE a.attrelid='public.cities'::regclass AND a.attname='ibge_import_id'
          AND a.atttypid='uuid'::regtype AND NOT a.attnotnull AND NOT a.attisdropped
          AND c.contype='f' AND c.confrelid='public.ibge_municipal_imports'::regclass
          AND c.confdeltype='r'
    ) THEN RAISE EXCEPTION 'Unexpected IBGE provenance relationship'; END IF;
END;
$$;
COMMIT;
