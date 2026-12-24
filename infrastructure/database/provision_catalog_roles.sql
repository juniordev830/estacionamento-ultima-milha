-- Development only, two separate NOLOGIN groups and dedicated trusted operators.
BEGIN;
CREATE ROLE cidade360_taxonomy_provisioner NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_taxonomy_provisioner;
GRANT SELECT(id,slug,name,parent_id,description,is_active),
      INSERT(id,slug,name,parent_id,description)
    ON public.categories TO cidade360_taxonomy_provisioner;

CREATE ROLE cidade360_source_submitter NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_source_submitter;
GRANT SELECT(id,registry_key,name,source_type,base_url,attribution,license_url,terms_url,is_active,reviewed_at),
      INSERT(id,registry_key,name,source_type,base_url,attribution,license_url,terms_url)
    ON public.data_sources TO cidade360_source_submitter;
COMMIT;
