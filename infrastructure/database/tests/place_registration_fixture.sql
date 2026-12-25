-- Disposable CI only: test identity and synthetic geofence.
CREATE ROLE cidade360_submitter_test LOGIN PASSWORD :'writer_password';
GRANT cidade360_place_submitter TO cidade360_submitter_test;
UPDATE public.cities SET boundary=ST_GeomFromText(
    'MULTIPOLYGON(((-35.1 -5.1,-34.9 -5.1,-34.9 -4.9,-35.1 -4.9,-35.1 -5.1)))',4326)
WHERE id='00000000-0000-0000-0000-000000000001';
-- Independent test reviewer represents explicit approval by the administrator.
CREATE ROLE cidade360_reviewer_test LOGIN PASSWORD :'reviewer_password';
GRANT USAGE ON SCHEMA public TO cidade360_reviewer_test;
GRANT SELECT (id,status), UPDATE (status,last_verified_at,updated_at)
    ON public.places TO cidade360_reviewer_test;

-- These identities simulate accidental extra grants; no forbidden write is executed.
CREATE ROLE cidade360_submitter_extra_read_test LOGIN PASSWORD :'writer_password';
CREATE ROLE cidade360_submitter_extra_insert_test LOGIN PASSWORD :'writer_password';
CREATE ROLE cidade360_submitter_extra_truncate_test LOGIN PASSWORD :'writer_password';
GRANT cidade360_place_submitter TO cidade360_submitter_extra_read_test,
    cidade360_submitter_extra_insert_test,cidade360_submitter_extra_truncate_test;
GRANT SELECT(name) ON public.places TO cidade360_submitter_extra_read_test;
GRANT INSERT(last_verified_at) ON public.places TO cidade360_submitter_extra_insert_test;
GRANT TRUNCATE ON public.places TO cidade360_submitter_extra_truncate_test;
