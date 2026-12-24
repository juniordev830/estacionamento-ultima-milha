-- Disposable fixture uses old schema and old source default before 0003.
INSERT INTO public.data_sources(id,name,source_type,attribution,created_at)
VALUES ('92000000-0000-0000-0000-000000000001','Fonte legada fictícia','MANUAL',
        'Apenas fixture','2025-01-01T12:00:00Z');
