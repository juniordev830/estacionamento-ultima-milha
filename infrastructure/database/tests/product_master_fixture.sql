-- Only on disposable cidade360_ci; all values fictional.
CREATE ROLE cidade360_product_submitter_test LOGIN PASSWORD :'product_password';
GRANT cidade360_product_submitter TO cidade360_product_submitter_test;
CREATE ROLE cidade360_product_reviewer_test LOGIN PASSWORD :'product_password';
GRANT USAGE ON SCHEMA public TO cidade360_product_reviewer_test;
GRANT SELECT,UPDATE(is_active,reviewed_at,review_basis)
    ON public.product_masters,public.product_equivalences TO cidade360_product_reviewer_test;

INSERT INTO public.cities(id,name,state_code) VALUES
('71000000-0000-0000-0000-000000000001','Cidade mestre fictícia','RN');
INSERT INTO public.categories(id,slug,name,is_active) VALUES
('71000000-0000-0000-0000-000000000002','produto-mestre-fixture','Categoria mestre fictícia',true);
INSERT INTO public.data_sources(id,name,source_type,attribution,is_active) VALUES
('72000000-0000-0000-0000-000000000001','Segunda fonte fictícia','MANUAL','Fixture',true),
('72000000-0000-0000-0000-000000000002','Fonte sem equivalência','MANUAL','Fixture',true),
('72000000-0000-0000-0000-000000000003','Primeira fonte fictícia','MANUAL','Fixture',true),
('72000000-0000-0000-0000-000000000004','Fonte mestre inativa','MANUAL','Fixture',false);
INSERT INTO public.places(id,city_id,category_id,source_id,name,location,status) VALUES
('73000000-0000-0000-0000-000000000001','71000000-0000-0000-0000-000000000001','71000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000003','Lugar mestre A',ST_MakePoint(-35,-5)::geography,'ACTIVE'),
('73000000-0000-0000-0000-000000000002','71000000-0000-0000-0000-000000000001','71000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000003','Lugar mestre B',ST_MakePoint(-35.1,-5)::geography,'ACTIVE'),
('73000000-0000-0000-0000-000000000003','71000000-0000-0000-0000-000000000001','71000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000003','Lugar preço vencido',ST_MakePoint(-35.2,-5)::geography,'ACTIVE');
INSERT INTO public.price_observations(place_id,source_id,item_name,normalized_item_key,amount,currency,unit,
    verification_status,observed_at,valid_until) VALUES
('73000000-0000-0000-0000-000000000001','72000000-0000-0000-0000-000000000001','Café de teste','cafe-a',5.10,'BRL','unidade','VERIFIED',now()-interval '10 minutes',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000001','72000000-0000-0000-0000-000000000002','Não equivalente','cafe-a',0.01,'BRL','unidade','VERIFIED',now()-interval '5 minutes',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000001','72000000-0000-0000-0000-000000000001','Café de teste','cafe-a',0.01,'BRL','litro','VERIFIED',now()-interval '5 minutes',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000001','Café de teste','cafe-a',0.01,'BRL','unidade','PENDING',now()-interval '5 minutes',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000001','Café antigo','cafe-a',0.02,'BRL','unidade','VERIFIED',now()-interval '3 hours',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000001','72000000-0000-0000-0000-000000000003','Café de teste','cafe',5.90,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000002','72000000-0000-0000-0000-000000000003','Café de teste','cafe',4.90,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000001','72000000-0000-0000-0000-000000000003','Café de teste','cafe',0.10,'USD','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000003','72000000-0000-0000-0000-000000000003','Café de teste','cafe',0.20,'BRL','unidade','VERIFIED',now()-interval '2 hours',now()+interval '1 day'),
('73000000-0000-0000-0000-000000000003','72000000-0000-0000-0000-000000000003','Café de teste','cafe',0.10,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()-interval '30 minutes');
