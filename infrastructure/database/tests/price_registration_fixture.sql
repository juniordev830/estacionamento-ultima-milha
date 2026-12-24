-- Disposable CI only: independent submitter and reviewer identities.
CREATE ROLE cidade360_price_writer_test LOGIN PASSWORD :'price_writer_password';
GRANT cidade360_price_submitter TO cidade360_price_writer_test;
CREATE ROLE cidade360_price_reviewer_test LOGIN PASSWORD :'price_reviewer_password';
GRANT USAGE ON SCHEMA public TO cidade360_price_reviewer_test;
GRANT SELECT (id,verification_status), UPDATE (verification_status)
    ON public.price_observations TO cidade360_price_reviewer_test;
