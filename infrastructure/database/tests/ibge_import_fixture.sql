-- Disposable database only, no real municipality records.
CREATE ROLE cidade360_ibge_importer_test LOGIN PASSWORD :'importer_password';
GRANT cidade360_ibge_importer TO cidade360_ibge_importer_test;
CREATE ROLE cidade360_ibge_auditor_test LOGIN PASSWORD :'auditor_password';
GRANT USAGE ON SCHEMA public TO cidade360_ibge_auditor_test;
GRANT SELECT ON public.cities,public.ibge_municipal_imports TO cidade360_ibge_auditor_test;
INSERT INTO public.cities (ibge_code,name,state_code,timezone,boundary) VALUES
('2400001','Municipio preexistente fictício','RN','America/Fortaleza',
 ST_GeomFromText('MULTIPOLYGON(((-35.1 -5.1,-34.9 -5.1,-34.9 -4.9,-35.1 -4.9,-35.1 -5.1)))',4326)),
(NULL,'Sem código fictício','RN','America/Fortaleza',NULL);
-- Deliberate failure during insertion, to confirm rollback after earlier writes.
CREATE FUNCTION public.fail_ibge_test_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.ibge_code='2400009' THEN RAISE EXCEPTION 'Fictitious test failure'; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER ibge_test_failure BEFORE INSERT ON public.cities
FOR EACH ROW EXECUTE FUNCTION public.fail_ibge_test_row();
