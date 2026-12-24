-- Only for the disposable browser fixture, after ordinary catalog integration.
-- Additional fictional municipalities exercise genuine API pagination.
INSERT INTO public.cities(name,state_code)
SELECT 'Paginacao fictícia ' || lpad(n::text,2,'0'),'RN'
FROM generate_series(1,13) AS n;
