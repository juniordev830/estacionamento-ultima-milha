-- Disposable test before 0002, using legacy schema only.
INSERT INTO public.cities(id,ibge_code,name,state_code,timezone,boundary,created_at,updated_at)
VALUES ('91000000-0000-0000-0000-000000000001','2400007','Município legado fictício',
        'RN','America/Fortaleza',
        ST_GeomFromText('MULTIPOLYGON(((-35.1 -5.1,-34.9 -5.1,-34.9 -4.9,-35.1 -4.9,-35.1 -5.1)))',4326),
        '2025-01-01T12:00:00Z','2025-01-02T12:00:00Z');
