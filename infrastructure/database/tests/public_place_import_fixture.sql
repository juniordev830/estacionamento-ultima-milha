-- Synthetic institutions, no real dataset or license claim.
CREATE ROLE cidade360_public_place_importer_test LOGIN PASSWORD :'public_places_password';
GRANT cidade360_public_place_importer TO cidade360_public_place_importer_test;
INSERT INTO public.categories(id,slug,name,is_active) VALUES
('82000000-0000-0000-0000-000000000001','equipamentos-publicos-fixture','Equipamentos fictícios',true);
INSERT INTO public.data_sources(id,registry_key,name,source_type,base_url,license_url,attribution,is_active,reviewed_at,review_basis) VALUES
('82000000-0000-0000-0000-000000000002','fonte-publica-fixture','Fonte pública fictícia','PUBLIC',
 'https://example.invalid/dataset','https://example.invalid/license','Apenas fixture',true,now(),'Licença simulada para teste'),
('82000000-0000-0000-0000-000000000003','fonte-publica-pendente-fixture','Fonte pública pendente fictícia','PUBLIC',
 'https://example.invalid/dataset','https://example.invalid/license','Apenas fixture',false,NULL,NULL);
GRANT SELECT(place_id,source_id,provider_id,record_sha256) ON public.public_place_imports TO cidade360_reviewer_test;
