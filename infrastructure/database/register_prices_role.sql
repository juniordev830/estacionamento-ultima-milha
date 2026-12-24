-- Development DB only. Distinct group for local price observation submission.
BEGIN;
CREATE ROLE cidade360_price_submitter NOLOGIN;
GRANT USAGE ON SCHEMA public TO cidade360_price_submitter;
GRANT SELECT (id,category_id,source_id,status) ON public.places TO cidade360_price_submitter;
GRANT SELECT (id,is_active) ON public.categories TO cidade360_price_submitter;
GRANT SELECT (id,is_active) ON public.data_sources TO cidade360_price_submitter;
GRANT INSERT (id,place_id,source_id,item_name,normalized_item_key,amount,currency,
              unit,observed_at,valid_until)
    ON public.price_observations TO cidade360_price_submitter;
COMMIT;
