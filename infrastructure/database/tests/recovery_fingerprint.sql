-- Disposable CI databases only: produce deterministic counts and row digests
-- without printing any payloads, UUIDs, coordinates or prices. UTC removes
-- dependence on the session timezone; order by JSON text, not physical rows.
SET TIME ZONE 'UTC';
SELECT format(
    'SELECT %L, count(*), md5(COALESCE(string_agg(to_jsonb(t)::text, E''\\n'' ORDER BY to_jsonb(t)::text COLLATE "C"), %L)) FROM %I.%I t;',
    tablename, '', schemaname, tablename)
FROM pg_tables
WHERE schemaname = 'public' AND tablename IN (
    'cities', 'neighborhoods', 'categories', 'data_sources', 'places',
    'price_observations', 'ibge_municipal_imports', 'product_masters',
    'product_equivalences', 'municipal_boundaries', 'public_place_imports', 'annual_municipal_boundaries'
)
ORDER BY tablename COLLATE "C"
\gexec
