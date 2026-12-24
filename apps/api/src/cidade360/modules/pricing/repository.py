"""Read comparable, explicitly valid verified observations (no price guarantees)."""

from uuid import UUID

from cidade360.modules.cities.repository import _readonly_connection
from .schemas import PriceComparison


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
