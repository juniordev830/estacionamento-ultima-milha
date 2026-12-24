-- Only for the disposable cidade360_ci database; all records are fictional.
INSERT INTO public.cities (id, name, state_code, ibge_code) VALUES
    ('00000000-0000-0000-0000-000000000003', 'Vila Fictícia', 'RN', NULL),
    ('00000000-0000-0000-0000-000000000002', 'Lagoa Fictícia', 'RN', NULL),
    ('00000000-0000-0000-0000-000000000004', 'Serra Fictícia', 'PE', '9900004'),
    ('00000000-0000-0000-0000-000000000001', 'Lagoa Fictícia', 'RN', NULL);

-- Synthetic places and source metadata only.
INSERT INTO categories(id, slug, name, is_active) VALUES
('10000000-0000-0000-0000-000000000001','cafe','Cafés fictícios',true),
('10000000-0000-0000-0000-000000000002','parque','Parque fictício',true),
('10000000-0000-0000-0000-000000000003','inativa','Inativa',false);
INSERT INTO data_sources(id,name,source_type,attribution,is_active) VALUES
('20000000-0000-0000-0000-000000000001','Fonte teste','MANUAL','Apenas fixture',true),
('20000000-0000-0000-0000-000000000002','Fonte inativa','MANUAL',null,false);
INSERT INTO places(id,city_id,category_id,source_id,name,location,status) VALUES
('30000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café perto',ST_MakePoint(-35,-5)::geography,'ACTIVE'),
('30000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café longe',ST_MakePoint(-35.1,-5)::geography,'ACTIVE'),
('30000000-0000-0000-0000-000000000003','00000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Outra cidade',ST_MakePoint(-35,-5)::geography,'ACTIVE'),
('30000000-0000-0000-0000-000000000004','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Pendente',ST_MakePoint(-35,-5)::geography,'PENDING'),
('30000000-0000-0000-0000-000000000005','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000003','20000000-0000-0000-0000-000000000001','Categoria inativa',ST_MakePoint(-35,-5)::geography,'ACTIVE'),
('30000000-0000-0000-0000-000000000006','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000002','Fonte inativa',ST_MakePoint(-35,-5)::geography,'ACTIVE'),
('30000000-0000-0000-0000-000000000007','00000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000001','Parque perto',ST_MakePoint(-35,-5)::geography,'ACTIVE');

INSERT INTO price_observations(place_id,source_id,item_name,normalized_item_key,amount,currency,unit,verification_status,observed_at,valid_until) VALUES
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café fictício','cafe',5.90,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café fictício','cafe',1.00,'BRL','unidade','VERIFIED',now()-interval '2 hours',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'BRL','litro','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'USD','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000001','Café fictício','cafe',4.90,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'BRL','unidade','PENDING',now()-interval '1 minute',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000003','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000004','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000007','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.10,'BRL','unidade','VERIFIED',now()-interval '3 hours',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000007','20000000-0000-0000-0000-000000000001','Café fictício','cafe',0.20,'BRL','unidade','VERIFIED',now()-interval '2 hours',now()-interval '1 hour');

-- Historical and estimated fixtures; neither changes current verified comparisons.
INSERT INTO data_sources(id,name,source_type,attribution,is_active) VALUES
('20000000-0000-0000-0000-000000000003','Estimativa fictícia','ESTIMATED','Apenas fixture',true);
INSERT INTO price_observations(place_id,source_id,item_name,normalized_item_key,amount,currency,unit,verification_status,observed_at,valid_until) VALUES
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Café fictício','cafe',3.00,'BRL','unidade','STALE',now()-interval '5 hours',now()-interval '3 hours'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000003','Café estimado','cafe',2.00,'BRL','unidade','VERIFIED',now()-interval '4 hours',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Não publicado','oculto',1.00,'BRL','unidade','PENDING',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000004','20000000-0000-0000-0000-000000000001','Lugar pendente','pendente',1.00,'BRL','unidade','VERIFIED',now()-interval '1 hour',now()+interval '1 day'),
('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Observação futura','futuro',1.00,'BRL','unidade','VERIFIED',now()+interval '1 hour',now()+interval '1 day');
