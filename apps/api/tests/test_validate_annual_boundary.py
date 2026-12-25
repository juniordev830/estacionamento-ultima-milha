import io
import json
from hashlib import sha256
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cidade360 import validate_annual_boundary as annual
from cidade360.import_boundary import parse_boundary


def fixture_archive():
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for ext in ("shp", "shx", "dbf", "prj", "cpg"):
            archive.writestr(f"{annual.BASE}.{ext}", b"synthetic")
        archive.writestr("../untrusted.txt", b"not extracted")
    return stream.getvalue()


def fixture_geometry(code="2499901"):
    return json.dumps({"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {"CD_MUN": code},
        "geometry": {"type": "Polygon", "coordinates": [[
            [-35, -5], [-34.9, -5], [-34.9, -4.9], [-35, -5]
        ]]},
    }]}).encode()


class AnnualBoundaryTests(unittest.TestCase):
    def test_unreviewed_archive_and_non_rn_code_fail_before_gdal(self):
        with patch.object(annual.subprocess, "run") as invoke:
            for raw, code in ((b"bad", "2499901"), (b"", "2499901"),
                              (b"bad", "2500001"), (b"bad", "24'--01")):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(annual.run(["--ibge-code", code], io.BytesIO(raw), out, err), 2)
                self.assertEqual(out.getvalue(), "")
                self.assertTrue(err.getvalue())
            invoke.assert_not_called()

    def test_selected_edition_and_conversion_provenance(self):
        raw, payload = fixture_archive(), fixture_geometry()
        def convert(command, **kwargs):
            self.assertEqual(kwargs["env"]["PROJ_NETWORK"], "OFF")
            if command[-1] == "--version":
                return subprocess.CompletedProcess(command, 0, stdout="GDAL synthetic\n")
            self.assertIn("CD_MUN = '2499901'", command)
            self.assertIn("EPSG:4674", command)
            self.assertIn("EPSG:4326", command)
            path = Path(command[-2])
            self.assertEqual(sorted(p.name for p in path.parent.iterdir()),
                             sorted(f"{annual.BASE}.{ext}" for ext in ("shp", "shx", "dbf", "prj", "cpg")))
            path.write_bytes(payload)
            return subprocess.CompletedProcess(command, 0)

        with patch.multiple(annual, ARCHIVE_BYTES=len(raw), ARCHIVE_SHA256=sha256(raw).hexdigest()), \
                patch.object(annual.subprocess, "run", side_effect=convert):
            report = annual.validate_annual(raw, "2499901")
            self.assertEqual(report["source_kind"], "IBGE_MMD_ANNUAL")
            self.assertEqual(report["source_edition"], 2023)
            self.assertEqual(report["archive_sha256"], sha256(raw).hexdigest())
            self.assertEqual(report["payload_sha256"], sha256(payload).hexdigest())
            self.assertEqual(report["vertices"], 4)
            self.assertEqual(report["converter"], "GDAL synthetic")
            self.assertFalse(report["postgis_validated"])
            self.assertFalse(report["stored"])
            payload = fixture_geometry("2499902")
            with self.assertRaises(ValueError):
                annual.validate_annual(raw, "2499901")

    def test_v3_parser_does_not_accept_annual_shape(self):
        with self.assertRaises(ValueError):
            parse_boundary(fixture_geometry(), "2499901")

    def test_apply_requires_reviewed_payload_and_local_dsn(self):
        geometry, report = {}, {"payload_sha256":"1"*64}
        with patch.object(annual, "convert_annual", return_value=(geometry,report)), \
                patch.object(annual, "store_annual") as store:
            for args, dsn in (([], ""), (["--expected-payload-sha256","1"*64], "host=remote")):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(annual.run(["--ibge-code","2499901","--apply",*args],
                                            io.BytesIO(b"fake"),out,err,dsn),2)
                self.assertEqual(out.getvalue(),"")
            store.assert_not_called()
