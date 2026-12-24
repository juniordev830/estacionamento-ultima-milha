BEGIN;
CREATE ROLE cidade360_public_place_importer NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_public_place_importer;
GRANT SELECT(id,ibge_code,state_code,boundary) ON public.cities TO cidade360_public_place_importer;
GRANT SELECT(city_id,boundary) ON public.municipal_boundaries TO cidade360_public_place_importer;
GRANT SELECT(id,is_active,slug) ON public.categories TO cidade360_public_place_importer;
GRANT SELECT(id,source_type,base_url,license_url,attribution,is_active,registry_key,reviewed_at)
 ON public.data_sources TO cidade360_public_place_importer;
GRANT INSERT(id,city_id,category_id,source_id,provider_place_id,name,location)
 ON public.places TO cidade360_public_place_importer;
GRANT SELECT(place_id,source_id,provider_id,record_sha256,dataset_url,license_url,attribution),
 INSERT(place_id,source_id,provider_id,dataset_url,dataset_version,license_url,attribution,
 upstream_sha256,payload_sha256,record_sha256,retrieved_at)
 ON public.public_place_imports TO cidade360_public_place_importer;
COMMIT;
