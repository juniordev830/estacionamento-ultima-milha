-- Only for the disposable cidade360_ci database.
CREATE ROLE cidade360_reader LOGIN PASSWORD :'reader_password';
GRANT USAGE ON SCHEMA public TO cidade360_reader;
GRANT SELECT (id, name, state_code, country_code, ibge_code, ibge_import_id,has_legacy_boundary)
    ON TABLE public.cities TO cidade360_reader;
GRANT SELECT (id, parent_id, slug, name, description, is_active)
    ON TABLE public.categories TO cidade360_reader;
GRANT SELECT (id, name, source_type, attribution, license_url, terms_url, is_active)
    ON TABLE public.data_sources TO cidade360_reader;
GRANT SELECT (id, city_id, category_id, source_id, name, address, location, status, last_verified_at, updated_at)
    ON TABLE public.places TO cidade360_reader;
GRANT SELECT (id, place_id, source_id, item_name, normalized_item_key, amount, currency, unit,
              verification_status, observed_at, valid_until)
    ON TABLE public.price_observations TO cidade360_reader;
GRANT SELECT (id,source_url,payload_sha256,record_count,retrieved_at,imported_at)
    ON public.ibge_municipal_imports TO cidade360_reader;
GRANT SELECT(id,product_key,category_id,name,variant,unit,is_active,reviewed_at)
    ON public.product_masters TO cidade360_reader;
GRANT SELECT(id,product_id,source_id,item_key,unit,observed_from,is_active,reviewed_at)
    ON public.product_equivalences TO cidade360_reader;
GRANT SELECT(city_id,source_url,source_version,payload_sha256,retrieved_at,imported_at)
    ON public.municipal_boundaries TO cidade360_reader;
GRANT SELECT(place_id,source_id,dataset_url,dataset_version,license_url,attribution,
    upstream_sha256,payload_sha256,retrieved_at,imported_at)
    ON public.public_place_imports TO cidade360_reader;
