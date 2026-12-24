"""Read comparable, explicitly valid verified observations (no price guarantees)."""

from datetime import datetime
from uuid import UUID

from cidade360.modules.cities.repository import _readonly_connection
from .schemas import PriceComparison, ProductSummary


def compare_prices(dsn: str, *, city_id: UUID, item_key: str, currency: str,
                   unit: str, limit: int, offset: int) -> list[PriceComparison]:
    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            WITH eligible AS (
                SELECT DISTINCT ON (o.place_id)
                    o.id, o.place_id, o.source_id, o.item_name, o.normalized_item_key,
                    o.amount, o.currency, o.unit, o.verification_status,
                    o.observed_at, o.valid_until, p.name AS place_name, s.source_type,
                    jsonb_build_object('id',s.id,'name',s.name,'source_type',s.source_type,
                        'attribution',s.attribution,'license_url',s.license_url,'terms_url',s.terms_url) AS source
                FROM public.price_observations o
                JOIN public.places p ON p.id=o.place_id
                JOIN public.categories c ON c.id=p.category_id
                JOIN public.data_sources ps ON ps.id=p.source_id
                JOIN public.data_sources s ON s.id=o.source_id
                WHERE p.city_id=%s AND p.status='ACTIVE' AND c.is_active
                    AND ps.is_active AND s.is_active AND s.source_type <> 'ESTIMATED'
                    AND o.normalized_item_key=%s AND o.currency=%s AND o.unit=%s
                    AND o.verification_status='VERIFIED' AND o.observed_at <= CURRENT_TIMESTAMP
                ORDER BY o.place_id, o.observed_at DESC, o.id
            )
            SELECT * FROM eligible
            WHERE valid_until > CURRENT_TIMESTAMP
            ORDER BY amount, place_name COLLATE "C", place_id
            LIMIT %s OFFSET %s
        """, (city_id, item_key, currency, unit, limit, offset)).fetchall()
    return [PriceComparison.model_validate(row) for row in rows]


def list_products(dsn: str, *, city_id: UUID, q: str | None, currency: str | None,
                  unit: str | None, limit: int, offset: int) -> list[ProductSummary]:
    """Select observed product/currency/unit tuples, never combine different units."""
    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            WITH groups AS (
                SELECT DISTINCT ON (o.normalized_item_key, o.currency, o.unit)
                    o.normalized_item_key, o.item_name, o.currency, o.unit
                FROM public.price_observations o
                JOIN public.places p ON p.id=o.place_id
                JOIN public.categories c ON c.id=p.category_id
                JOIN public.data_sources ps ON ps.id=p.source_id
                JOIN public.data_sources s ON s.id=o.source_id
                WHERE p.city_id=%s AND p.status='ACTIVE' AND c.is_active
                    AND ps.is_active AND s.is_active
                    AND o.verification_status IN ('VERIFIED','STALE')
                    AND o.observed_at <= CURRENT_TIMESTAMP
                    AND o.normalized_item_key IS NOT NULL AND btrim(o.normalized_item_key)<>''
                    AND (%s::text IS NULL OR strpos(lower(o.normalized_item_key), lower(%s)) > 0)
                    AND (%s::text IS NULL OR o.currency=%s)
                    AND (%s::text IS NULL OR o.unit=%s)
                ORDER BY o.normalized_item_key, o.currency, o.unit, o.observed_at DESC, o.id
            )
            SELECT * FROM groups ORDER BY normalized_item_key COLLATE "C", currency, unit COLLATE "C"
            LIMIT %s OFFSET %s
        """, (city_id, q, q, currency, currency, unit, unit, limit, offset)).fetchall()
    return [ProductSummary.model_validate(row) for row in rows]


def price_history(dsn: str, *, place_id: UUID, item_key: str, currency: str, unit: str,
                  observed_from: datetime | None, observed_before: datetime | None,
                  limit: int, offset: int) -> list[PriceComparison]:
    """Published observations only; expired or stale entries remain historical."""
    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            SELECT o.id, o.place_id, o.source_id, o.item_name, o.normalized_item_key,
                   o.amount, o.currency, o.unit, o.verification_status,
                   o.observed_at, o.valid_until, p.name AS place_name, s.source_type,
                   jsonb_build_object('id',s.id,'name',s.name,'source_type',s.source_type,
                     'attribution',s.attribution,'license_url',s.license_url,'terms_url',s.terms_url) AS source
            FROM public.price_observations o
            JOIN public.places p ON p.id=o.place_id
            JOIN public.categories c ON c.id=p.category_id
            JOIN public.data_sources ps ON ps.id=p.source_id
            JOIN public.data_sources s ON s.id=o.source_id
            WHERE p.id=%s AND p.status='ACTIVE' AND c.is_active AND ps.is_active AND s.is_active
                AND o.normalized_item_key=%s AND o.currency=%s AND o.unit=%s
                AND o.verification_status IN ('VERIFIED','STALE')
                AND o.observed_at <= CURRENT_TIMESTAMP
                AND (%s::timestamptz IS NULL OR o.observed_at >= %s)
                AND (%s::timestamptz IS NULL OR o.observed_at < %s)
            ORDER BY o.observed_at DESC, o.id LIMIT %s OFFSET %s
        """, (place_id, item_key, currency, unit, observed_from, observed_from,
                observed_before, observed_before, limit, offset)).fetchall()
    return [PriceComparison.model_validate(row) for row in rows]


def list_product_masters(dsn: str, *, limit: int, offset: int):
    from .schemas import ProductMaster

    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            SELECT m.id,m.product_key,m.category_id,m.name,m.variant,m.unit
            FROM public.product_masters m
            JOIN public.categories c ON c.id=m.category_id AND c.is_active
            WHERE m.is_active AND m.reviewed_at <= CURRENT_TIMESTAMP
            ORDER BY m.product_key COLLATE "C",m.id LIMIT %s OFFSET %s
        """, (limit, offset)).fetchall()
    return [ProductMaster.model_validate(row) for row in rows]


def compare_product_master(dsn: str, *, city_id: UUID, product_id: UUID, currency: str,
                           limit: int, offset: int) -> list[PriceComparison]:
    """Compare source-specific approved equivalents in exactly one unit/currency."""
    with _readonly_connection(dsn) as connection:
        rows = connection.execute("""
            WITH eligible AS (
                SELECT DISTINCT ON (o.place_id)
                    o.id,o.place_id,o.source_id,o.item_name,o.normalized_item_key,
                    o.amount,o.currency,o.unit,o.verification_status,
                    o.observed_at,o.valid_until,p.name AS place_name,s.source_type,
                    jsonb_build_object('id',s.id,'name',s.name,'source_type',s.source_type,
                        'attribution',s.attribution,'license_url',s.license_url,'terms_url',s.terms_url) AS source
                FROM public.product_masters m
                JOIN public.categories mc ON mc.id=m.category_id AND mc.is_active
                JOIN public.product_equivalences e ON e.product_id=m.id AND e.unit=m.unit
                JOIN public.price_observations o ON o.source_id=e.source_id
                    AND o.normalized_item_key=e.item_key AND o.unit=e.unit
                    AND o.observed_at >= e.observed_from
                JOIN public.places p ON p.id=o.place_id
                JOIN public.categories c ON c.id=p.category_id
                JOIN public.data_sources ps ON ps.id=p.source_id
                JOIN public.data_sources s ON s.id=o.source_id
                WHERE m.id=%s AND m.is_active AND m.reviewed_at <= CURRENT_TIMESTAMP
                    AND e.is_active AND e.reviewed_at <= CURRENT_TIMESTAMP
                    AND p.city_id=%s AND p.status='ACTIVE' AND c.is_active
                    AND ps.is_active AND s.is_active AND s.source_type <> 'ESTIMATED'
                    AND o.currency=%s AND o.verification_status='VERIFIED'
                    AND o.observed_at <= CURRENT_TIMESTAMP
                ORDER BY o.place_id,o.observed_at DESC,o.id
            )
            SELECT * FROM eligible WHERE valid_until > CURRENT_TIMESTAMP
            ORDER BY amount,place_name COLLATE "C",place_id LIMIT %s OFFSET %s
        """, (product_id, city_id, currency, limit, offset)).fetchall()
    return [PriceComparison.model_validate(row) for row in rows]
