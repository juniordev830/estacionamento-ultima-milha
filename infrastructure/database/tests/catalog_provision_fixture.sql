-- Disposable test identities only.
CREATE ROLE cidade360_taxonomy_test LOGIN PASSWORD :'catalog_password';
CREATE ROLE cidade360_taxonomy_fail_test LOGIN PASSWORD :'catalog_password';
GRANT cidade360_taxonomy_provisioner TO cidade360_taxonomy_test,cidade360_taxonomy_fail_test;
CREATE ROLE cidade360_source_submitter_test LOGIN PASSWORD :'catalog_password';
GRANT cidade360_source_submitter TO cidade360_source_submitter_test;
CREATE ROLE cidade360_catalog_reviewer_test LOGIN PASSWORD :'catalog_password';
GRANT USAGE ON SCHEMA public TO cidade360_catalog_reviewer_test;
GRANT SELECT(id,is_active), UPDATE(is_active,reviewed_at,review_basis)
    ON public.data_sources TO cidade360_catalog_reviewer_test;
GRANT SELECT(id,slug), UPDATE(description) ON public.categories TO cidade360_catalog_reviewer_test;
CREATE ROLE cidade360_catalog_auditor_test LOGIN PASSWORD :'catalog_password';
GRANT USAGE ON SCHEMA public TO cidade360_catalog_auditor_test;
GRANT SELECT ON public.categories,public.data_sources,public.places,public.price_observations
    TO cidade360_catalog_auditor_test;
-- Exact root exists already and must retain its identity and timestamps.
INSERT INTO public.categories (id,slug,name,description,created_at) VALUES
('93000000-0000-0000-0000-000000000001','alimentacao','Alimentação',
 'Estabelecimentos de alimentação.','2025-01-01T12:00:00Z');
-- Force rollback late in the batch only for the separate failing test login.
CREATE FUNCTION public.fail_taxonomy_test() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF current_user='cidade360_taxonomy_fail_test' AND NEW.slug='lazer-parques' THEN
        RAISE EXCEPTION 'Fictitious taxonomy failure';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER taxonomy_test_failure BEFORE INSERT ON public.categories
FOR EACH ROW EXECUTE FUNCTION public.fail_taxonomy_test();
