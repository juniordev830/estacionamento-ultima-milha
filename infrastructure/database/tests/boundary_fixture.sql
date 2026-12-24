CREATE ROLE cidade360_boundary_importer_test LOGIN PASSWORD :'boundary_password';
GRANT cidade360_boundary_importer TO cidade360_boundary_importer_test;
INSERT INTO public.cities(id,ibge_code,name,state_code,boundary) VALUES
('81000000-0000-0000-0000-000000000001','2499901','Município limite fictício','RN',NULL),
('81000000-0000-0000-0000-000000000002','2499902','Município legado fictício','RN',
 ST_GeomFromText('MULTIPOLYGON(((-35 -5,-34.9 -5,-34.9 -4.9,-35 -5)))',4326)),
('81000000-0000-0000-0000-000000000003','2499903','Município sem limite fictício','RN',NULL);
