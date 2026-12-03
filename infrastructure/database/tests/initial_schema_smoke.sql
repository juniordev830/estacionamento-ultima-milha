-- Run only against a disposable database after applying migration 0001.
BEGIN;

DO $$
DECLARE
    table_name TEXT;
    index_name TEXT;
    city UUID;
    category UUID;
    source UUID;
    place UUID;
    distance_meters DOUBLE PRECISION;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'cities', 'neighborhoods', 'categories', 'data_sources', 'places', 'price_observations'
    ] LOOP
        IF to_regclass('public.' || table_name) IS NULL THEN
            RAISE EXCEPTION 'Missing table: %', table_name;
        END IF;
    END LOOP;

    FOREACH index_name IN ARRAY ARRAY[
        'cities_boundary_gist_idx', 'neighborhoods_boundary_gist_idx', 'places_location_gist_idx'
    ] LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname = index_name
              AND indexdef LIKE '% USING gist %'
        ) THEN
            RAISE EXCEPTION 'Missing spatial GiST index: %', index_name;
        END IF;
    END LOOP;

    INSERT INTO cities (name, state_code) VALUES ('Cidade fictícia', 'RN') RETURNING id INTO city;
    INSERT INTO categories (slug, name) VALUES ('teste', 'Categoria fictícia') RETURNING id INTO category;
    INSERT INTO data_sources (name, source_type) VALUES ('Fonte fictícia', 'MANUAL') RETURNING id INTO source;
    INSERT INTO places (city_id, category_id, source_id, name, location)
    VALUES (city, category, source, 'Local fictício', ST_SetSRID(ST_MakePoint(-35.20, -5.80), 4326)::geography)
    RETURNING id INTO place;

    SELECT ST_Distance(location, ST_SetSRID(ST_MakePoint(-35.19, -5.80), 4326)::geography)
    INTO distance_meters
    FROM places WHERE id = place;
    IF distance_meters IS NULL OR distance_meters NOT BETWEEN 1000 AND 1200 THEN
        RAISE EXCEPTION 'Unexpected distance in meters: %', distance_meters;
    END IF;

    INSERT INTO price_observations (place_id, source_id, item_name, amount, unit, observed_at)
    VALUES (place, source, 'Item fictício', 12.34, 'unidade', NOW());
END;
$$;

ROLLBACK;
