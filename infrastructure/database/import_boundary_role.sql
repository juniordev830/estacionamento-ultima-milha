BEGIN;
CREATE ROLE cidade360_boundary_importer NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_boundary_importer;
GRANT SELECT(id,ibge_code,boundary,state_code) ON public.cities TO cidade360_boundary_importer;
GRANT SELECT(city_id,ibge_code,source_url,source_version,payload_sha256,retrieved_at),
      INSERT(city_id,ibge_code,source_url,source_version,payload_sha256,retrieved_at,boundary)
    ON public.municipal_boundaries TO cidade360_boundary_importer;
-- Also upgrades an existing place submission group, when already provisioned.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='cidade360_place_submitter') THEN
        GRANT SELECT(city_id,boundary) ON public.municipal_boundaries TO cidade360_place_submitter;
    END IF;
END $$;
COMMIT;
