-- NOLOGIN group for one local trusted municipal importer. No updates/deletes.
BEGIN;
CREATE ROLE cidade360_ibge_importer NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_ibge_importer;
GRANT SELECT (ibge_code,name,state_code) ON public.cities TO cidade360_ibge_importer;
GRANT INSERT (ibge_code,name,state_code,country_code,timezone,ibge_import_id)
    ON public.cities TO cidade360_ibge_importer;
GRANT SELECT (id,payload_sha256,record_count), INSERT (id,payload_sha256,record_count,retrieved_at)
    ON public.ibge_municipal_imports TO cidade360_ibge_importer;
COMMIT;
