-- Local trusted operator; independent reviewer granted UPDATE on review columns only.
BEGIN;
CREATE ROLE cidade360_product_submitter NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_product_submitter;
GRANT SELECT(id,is_active) ON public.categories,public.data_sources TO cidade360_product_submitter;
GRANT SELECT(id,product_key,category_id,name,variant,unit,is_active,reviewed_at),
      INSERT(id,product_key,category_id,name,variant,unit)
    ON public.product_masters TO cidade360_product_submitter;
GRANT SELECT(id,product_id,source_id,item_key,unit,observed_from,is_active,reviewed_at),
      INSERT(id,product_id,source_id,item_key,unit,observed_from)
    ON public.product_equivalences TO cidade360_product_submitter;
COMMIT;
