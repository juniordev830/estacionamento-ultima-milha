import unittest
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from pydantic import ValidationError

from cidade360.modules.cities.schemas import CityCreate
from cidade360.modules.places.schemas import PlaceCreate
from cidade360.modules.pricing.schemas import PriceObservationCreate


class CitySchemaTests(unittest.TestCase):
    def test_normalizes_city_name_and_state_code(self):
        city = CityCreate(name="  Natal  ", state_code="rn", ibge_code="2408102")

        self.assertEqual(city.name, "Natal")
        self.assertEqual(city.state_code, "RN")
        self.assertEqual(city.country_code, "BR")

    def test_ibge_code_matches_ascii_digits_required_by_database(self):
        valid = CityCreate(name="Natal", state_code="RN", ibge_code="2408102")
        self.assertEqual(valid.ibge_code, "2408102")
        for code in ("２４０８１０２", "٢٤٠٨١٠٢"):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                CityCreate(name="Natal", state_code="RN", ibge_code=code)

    def test_rejects_invalid_brazilian_state_code(self):
        with self.assertRaises(ValidationError):
            CityCreate(name="Natal", state_code="XX", ibge_code="2408102")

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError):
            CityCreate(name="Natal", state_code="RN", ibge_code="2408102", fake=True)

    def test_rejects_unknown_timezone(self):
        with self.assertRaises(ValidationError):
            CityCreate(name="Natal", state_code="RN", timezone="Mars/Olympus")


class PlaceSchemaTests(unittest.TestCase):
    def test_accepts_valid_coordinates(self):
        place = PlaceCreate(
            city_id=uuid4(),
            category_id=uuid4(),
            name="Estacionamento Central",
            latitude=-5.7945,
            longitude=-35.211,
        )

        self.assertEqual(place.name, "Estacionamento Central")
        self.assertEqual(place.latitude, -5.7945)

    def test_rejects_coordinates_outside_geographic_bounds(self):
        with self.assertRaises(ValidationError):
            PlaceCreate(
                city_id=uuid4(),
                category_id=uuid4(),
                name="Local inválido",
                latitude=120,
                longitude=-35.211,
            )


class PriceObservationSchemaTests(unittest.TestCase):
    def test_requires_timezone_aware_observation_timestamp(self):
        with self.assertRaises(ValidationError):
            PriceObservationCreate(
                place_id=uuid4(),
                source_id=uuid4(),
                item_name="Arroz 1 kg",
                amount=Decimal("6.90"),
                unit="unidade",
                observed_at=datetime(2026, 11, 30, 12, 0),
            )

    def test_rejects_invalid_currency_code(self):
        with self.assertRaises(ValidationError):
            PriceObservationCreate(
                place_id=uuid4(),
                source_id=uuid4(),
                item_name="Arroz 1 kg",
                amount=Decimal("6.90"),
                currency="R$",
                unit="unidade",
                observed_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
            )

    def test_rejects_client_controlled_verification_fields(self):
        with self.assertRaises(ValidationError):
            PriceObservationCreate(
                place_id=uuid4(),
                source_id=uuid4(),
                item_name="Arroz 1 kg",
                amount=Decimal("6.90"),
                unit="unidade",
                observed_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
                source_type="PARTNER",
                verification_status="VERIFIED",
            )

    def test_rejects_non_positive_price(self):
        with self.assertRaises(ValidationError):
            PriceObservationCreate(
                place_id=uuid4(),
                source_id=uuid4(),
                item_name="Arroz 1 kg",
                amount=Decimal("0"),
                unit="unidade",
                observed_at=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
            )


if __name__ == "__main__":
    unittest.main()
