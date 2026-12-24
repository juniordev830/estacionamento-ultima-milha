-- Run as the schema administrator in an explicitly selected development DB.
-- NOLOGIN group: grant membership only to the local submission operator.
-- No status/verification fields, UPDATE, DELETE or place read privileges.
BEGIN;
CREATE ROLE cidade360_place_submitter NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_place_submitter;
GRANT SELECT (id,boundary) ON TABLE public.cities TO cidade360_place_submitter;
GRANT SELECT (city_id,boundary) ON public.municipal_boundaries TO cidade360_place_submitter;
GRANT SELECT (id,is_active) ON TABLE public.categories TO cidade360_place_submitter;
GRANT SELECT (id,is_active) ON TABLE public.data_sources TO cidade360_place_submitter;
GRANT INSERT (id,city_id,category_id,source_id,name,location)
    ON TABLE public.places TO cidade360_place_submitter;
COMMIT;
