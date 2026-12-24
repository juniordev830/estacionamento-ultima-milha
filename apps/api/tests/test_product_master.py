import io
import json
import unittest
from uuid import uuid4

from cidade360.provision_products import run


class ProductMasterValidation(unittest.TestCase):
    def test_product_and_equivalence(self):
        product = dict(product_key="coffee-200ml", category_id=str(uuid4()),
                       name="Café", variant="Sem adicionais, 200 mL", unit="copo de 200 mL")
        equivalence = dict(product_id=str(uuid4()), source_id=str(uuid4()), item_key="coffee-a",
                           unit=product["unit"], observed_from="2026-12-01T12:00:00-03:00")
        for kind, item in (("product", product), ("equivalence", equivalence)):
            def invoke(data):
                out, err = io.StringIO(), io.StringIO()
                code = run([kind, "--validate"], io.BytesIO(json.dumps(data).encode()), out, err, "")
                return code
            with self.subTest(kind=kind):
                self.assertEqual(invoke(item), 0)
                self.assertEqual(invoke(dict(item, is_active=True)), 2)
                self.assertEqual(invoke(dict(item, unit=" kg ")), 2)
                self.assertEqual(invoke(dict(item, unit="\u0000")), 2)
                self.assertEqual(invoke(dict(item, unit="")), 2)
        for update in ({"item_key":"CAFÉ"}, {"observed_from":"2026-12-01"},
                       {"observed_from":"2026-12-01T12:00:00+00:60"}):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(run(["equivalence","--validate"], io.BytesIO(json.dumps(
                dict(equivalence, **update)).encode()), out, err, ""), 2)
