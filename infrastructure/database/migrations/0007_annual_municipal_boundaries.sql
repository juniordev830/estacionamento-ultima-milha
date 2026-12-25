-- Historical annual edition; never selected by the active geofence.
BEGIN;
CREATE TABLE IF NOT EXISTS public.annual_municipal_boundaries (
    city_id UUID NOT NULL,
    ibge_code CHAR(7) NOT NULL CHECK (ibge_code ~ '^24[0-9]{5}$'),
    source_edition INTEGER NOT NULL CHECK (source_edition = 2023),
    archive_sha256 CHAR(64) NOT NULL CHECK (archive_sha256 = '84e30c80f3d0638cc1cc4621e0096ed46f454f47f25b488057bd26f660c7dc46'),
    payload_sha256 CHAR(64) NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    converter TEXT NOT NULL CHECK (length(converter) BETWEEN 1 AND 200),
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    boundary GEOMETRY(MultiPolygon,4326) NOT NULL,
    PRIMARY KEY(city_id,source_edition),
    FOREIGN KEY(city_id,ibge_code) REFERENCES public.cities(id,ibge_code),
    CHECK (NOT ST_IsEmpty(boundary) AND ST_IsValid(boundary) AND ST_Area(boundary)>0
           AND ST_NPoints(boundary) <= 200000
           AND ST_XMin(boundary) >= -75 AND ST_XMax(boundary) <= -25
           AND ST_YMin(boundary) >= -35 AND ST_YMax(boundary) <= 6)
);
COMMIT;
