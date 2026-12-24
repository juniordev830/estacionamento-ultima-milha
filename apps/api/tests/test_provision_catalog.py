import io
import json
import unittest
from unittest.mock import patch
from cidade360.provision_catalog import PILOT_CATEGORIES, parse_source, run


def fixture():
    return {"registry_key":"fonte-ficticia", "name":"Fonte fictícia",
            "source_type":"MANUAL", "base_url":None, "attribution":"Apenas fixture",
            "license_url":None, "terms_url":None}


class ProvisionTests(unittest.TestCase):
    def test_pilot_hierarchy_and_preview_offline(self):
        seen = set()
        for category in PILOT_CATEGORIES:
            self.assertNotIn(category.slug, seen)
            if category.parent_slug:
                self.assertIn(category.parent_slug, seen)
            seen.add(category.slug)
        self.assertGreaterEqual(len(seen), 15)
        out, err = io.StringIO(), io.StringIO()
        with patch("cidade360.provision_catalog.provision_categories") as provision:
            self.assertEqual(run(["--pilot-categories","--validate"],io.BytesIO(),out,err,"",""),0)
            self.assertEqual(json.loads(out.getvalue())["count"],len(seen))
            provision.assert_not_called()

    def test_explicit_source_fields_and_clean_https(self):
        raw=json.dumps(fixture()).encode()
        item=parse_source(raw)
        self.assertIsNone(item.license_url)
        self.assertIsNone(item.terms_url)
        self.assertEqual(item.source_type,"MANUAL")
        item=parse_source(json.dumps(fixture() | {"source_type":"PUBLIC","base_url":"https://example.invalid/data",
                          "terms_url":"https://example.invalid/terms"}).encode())
        self.assertEqual(item.terms_url,"https://example.invalid/terms")
        bad=[b'{}',b'{"name":"x","name":"y"}',b'\xff',b'x'*16385]
        for changes in (
            {"registry_key":"Uppercase"},{"registry_key":"x y"},{"registry_key":""},
            {"name":"secret\u202e"},{"name":" "},{"name":" A"},{"attribution":None},
            {"attribution":"a"*501},{"source_type":"official"},{"is_active":True},
            {"reviewed_at":"2030-01-01"},{"base_url":"http://example.invalid"},
            {"base_url":"https://user:pass@example.invalid"},
            {"license_url":"https://example.invalid/license?token=secret"},
            {"terms_url":"https://example.invalid/#private"},
            {"base_url":"https://127.0.0.1"},{"base_url":"https://localhost"},
            {"base_url":"https://service.local"},{"base_url":"https://example.invalid:444"},
            {"base_url":"https://example.invalid/%0a"}, {"base_url":"https://example.invalid/ a"},
        ):
            bad.append(json.dumps(fixture() | changes).encode())
        incomplete=fixture()
        del incomplete["license_url"]
        bad.append(json.dumps(incomplete).encode())
        for raw in bad:
            with self.subTest(size=len(raw)):
                with self.assertRaises((ValueError,RecursionError)):
                    parse_source(raw)

    def test_apply_needs_correct_local_dsn_and_does_not_echo_metadata(self):
        local="host=127.0.0.1 user=operator dbname=local"
        raw=json.dumps(fixture()).encode()
        for args, dsns, expected in (
            (["--source","--apply"],("",""),2),
            (["--source","--apply"],(local,"host=external.example user=operator dbname=local"),2),
            (["--source","--apply"],("",local),0),
            (["--pilot-categories","--apply"],("",local),2),
            (["--pilot-categories","--apply"],(local,""),0),
        ):
            out,err=io.StringIO(),io.StringIO()
            with patch("cidade360.provision_catalog.provision_categories",return_value={"inserted":21}) as categories, patch(
                    "cidade360.provision_catalog.provision_source",return_value={"status":"PENDING_REVIEW"}) as source:
                self.assertEqual(run(args,io.BytesIO(raw),out,err,*dsns),expected)
                self.assertEqual(categories.call_count, int(expected==0 and args[0]=="--pilot-categories"))
                self.assertEqual(source.call_count, int(expected==0 and args[0]=="--source"))
                self.assertNotIn("Fonte fictícia",out.getvalue()+err.getvalue())
