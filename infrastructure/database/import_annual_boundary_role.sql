BEGIN;
CREATE ROLE cidade360_annual_boundary_importer NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_annual_boundary_importer;
GRANT SELECT(id,ibge_code,state_code) ON public.cities TO cidade360_annual_boundary_importer;
GRANT SELECT(city_id,ibge_code,source_edition,archive_sha256,payload_sha256,converter),
      INSERT(city_id,ibge_code,source_edition,archive_sha256,payload_sha256,converter,boundary)
    ON public.annual_municipal_boundaries TO cidade360_annual_boundary_importer;
COMMIT;
