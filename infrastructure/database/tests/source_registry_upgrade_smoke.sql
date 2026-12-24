DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.data_sources
        WHERE id='92000000-0000-0000-0000-000000000001'
          AND name='Fonte legada fictícia' AND source_type='MANUAL'
          AND attribution='Apenas fixture' AND is_active
          AND created_at='2025-01-01T12:00:00Z'
          AND registry_key IS NULL AND reviewed_at IS NULL AND review_basis IS NULL
    ) THEN RAISE EXCEPTION 'Legacy source was modified'; END IF;
END;
$$;
DELETE FROM public.data_sources WHERE id='92000000-0000-0000-0000-000000000001';
