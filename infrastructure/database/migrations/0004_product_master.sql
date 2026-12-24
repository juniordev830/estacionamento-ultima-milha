-- Additive local catalog: existing observations retain their original meaning.
BEGIN;
CREATE TABLE IF NOT EXISTS public.product_masters (
    id UUID PRIMARY KEY,
    product_key VARCHAR(100) NOT NULL UNIQUE CHECK (product_key ~ '^[a-z0-9]+([-_.][a-z0-9]+)*$'),
    category_id UUID NOT NULL REFERENCES public.categories(id),
    name VARCHAR(180) NOT NULL CHECK (char_length(btrim(name)) >= 2),
    variant VARCHAR(180) NOT NULL CHECK (char_length(btrim(variant)) >= 1),
    unit VARCHAR(40) NOT NULL CHECK (char_length(btrim(unit)) >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    reviewed_at TIMESTAMPTZ,
    review_basis VARCHAR(500),
    UNIQUE(id, unit),
    CHECK (NOT is_active OR (reviewed_at IS NOT NULL AND review_basis IS NOT NULL
          AND char_length(btrim(review_basis)) BETWEEN 1 AND 500))
);
CREATE TABLE IF NOT EXISTS public.product_equivalences (
    id UUID PRIMARY KEY,
    product_id UUID NOT NULL,
    source_id UUID NOT NULL REFERENCES public.data_sources(id),
    item_key VARCHAR(180) NOT NULL CHECK (item_key ~ '^[a-z0-9]+([-_.][a-z0-9]+)*$'),
    unit VARCHAR(40) NOT NULL,
    observed_from TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    reviewed_at TIMESTAMPTZ,
    review_basis VARCHAR(500),
    FOREIGN KEY(product_id, unit) REFERENCES public.product_masters(id, unit),
    UNIQUE(source_id, item_key, unit),
    CHECK (NOT is_active OR (reviewed_at IS NOT NULL AND review_basis IS NOT NULL
          AND char_length(btrim(review_basis)) BETWEEN 1 AND 500))
);
CREATE INDEX IF NOT EXISTS product_equivalence_product_idx
    ON public.product_equivalences (product_id, source_id, item_key, unit);
COMMIT;
