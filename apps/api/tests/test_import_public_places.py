import json
import unittest
from uuid import uuid4
from cidade360.import_public_places import parse_bundle


def bundle():
    return {"source_id":str(uuid4()),"ibge_code":"2499901",
            "dataset_url":"https://example.invalid/dataset","license_url":"https://example.invalid/license",
            "dataset_version":"fixture-v1","upstream_sha256":"a"*64,"retrieved_at":"2026-01-01T00:00:00Z",
            "records":[{"provider_id":"fixture-a","category_slug":"equipamentos-publicos-fixture",
                        "name":"Unidade pública fictícia A","latitude":-4.95,"longitude":-34.95,
                        "kind":"PUBLIC_INSTITUTION"}]}


class PublicPlaceValidationTests(unittest.TestCase):
    def test_strict_bundle(self):
        x=bundle()
        self.assertEqual(len(parse_bundle(json.dumps(x).encode()).records),1)
        for change in ({"dataset_url":"http://example.invalid"},{"license_url":None},
                       {"retrieved_at":"2026-01-01"},{"upstream_sha256":"bad"},
                       {"ibge_code":"9999999"},{"records":[]},{"records":x["records"]*2}):
            with self.assertRaises(ValueError):
                parse_bundle(json.dumps(x|change).encode())
        for change in ({"phone":"1234"},{"address":"privado"},{"name":" A"},
                       {"name":"A\u0000B"},{"latitude":"-5"},{"kind":"PRIVATE_PERSON"},
                       {"provider_id":"pessoa@example.invalid"},{"status":"ACTIVE"}):
            with self.assertRaises(ValueError):
                parse_bundle(json.dumps(x|{"records":[x["records"][0]|change]}).encode())
