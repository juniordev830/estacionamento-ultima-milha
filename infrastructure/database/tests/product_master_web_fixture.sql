-- Disposable fixtures only. Re-enable the reviewed sample after API revocation tests.
UPDATE public.product_masters SET is_active=true WHERE product_key='cafe-ficticio-200ml';
UPDATE public.product_equivalences SET is_active=true
WHERE source_id='72000000-0000-0000-0000-000000000001'
  AND product_id=(SELECT id FROM public.product_masters WHERE product_key='cafe-ficticio-200ml');
INSERT INTO public.product_masters(id,product_key,category_id,name,variant,unit)
VALUES('74000000-0000-0000-0000-000000000001','mestre-pendente-fixture',
       '71000000-0000-0000-0000-000000000002','Mestre pendente fictício','Não revisado','unidade');
