-- Explicit upgrade after 0002, known schema only. Legacy records are retained.
BEGIN;
ALTER TABLE public.data_sources ADD COLUMN IF NOT EXISTS registry_key VARCHAR(100) UNIQUE
    CHECK (registry_key IS NULL OR registry_key ~ '^[a-z0-9]+([-_.][a-z0-9]+)*$');
ALTER TABLE public.data_sources ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
ALTER TABLE public.data_sources ADD COLUMN IF NOT EXISTS review_basis VARCHAR(500);
-- A new source is inactive until independent review, including direct CLI inserts.
ALTER TABLE public.data_sources ALTER COLUMN is_active SET DEFAULT FALSE;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint
                   WHERE conrelid='public.data_sources'::regclass
                     AND conname='data_sources_registry_review_required') THEN
        ALTER TABLE public.data_sources ADD CONSTRAINT data_sources_registry_review_required
            CHECK (registry_key IS NULL OR NOT is_active OR
                   (reviewed_at IS NOT NULL AND review_basis IS NOT NULL
                    AND char_length(btrim(review_basis)) BETWEEN 1 AND 500));
    END IF;
END;
$$;
COMMIT;
