-- Verify the prior row against the 0002 schema and reapplied migration.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.cities
        WHERE id='91000000-0000-0000-0000-000000000001'
          AND ibge_code='2400007' AND name='Município legado fictício' AND state_code='RN'
          AND timezone='America/Fortaleza' AND ibge_import_id IS NULL
          AND ST_Equals(boundary,ST_GeomFromText(
              'MULTIPOLYGON(((-35.1 -5.1,-34.9 -5.1,-34.9 -4.9,-35.1 -4.9,-35.1 -5.1)))',4326))
          AND created_at='2025-01-01T12:00:00Z' AND updated_at='2025-01-02T12:00:00Z'
    ) THEN RAISE EXCEPTION 'Legacy municipality was modified'; END IF;
    IF EXISTS (SELECT 1 FROM public.ibge_municipal_imports) THEN
        RAISE EXCEPTION 'Migration invented provenance';
    END IF;
END;
$$;
DELETE FROM public.cities WHERE id='91000000-0000-0000-0000-000000000001';
