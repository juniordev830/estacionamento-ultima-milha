import json
import unittest
from cidade360.import_boundary import parse_boundary, MAX_BYTES


def fixture(code="2400001"):
    return {"type":"FeatureCollection","features":[{"type":"Feature","properties":{"codarea":code},
            "geometry":{"type":"Polygon","coordinates":[[[-35,-5],[-34.9,-5],[-34.9,-4.9],[-35,-5]]]}}]}


class BoundaryTests(unittest.TestCase):
    def test_polygon_and_multipolygon(self):
        x=fixture()
        g,n=parse_boundary(json.dumps(x).encode(),"2400001")
        self.assertEqual(g["type"],"MultiPolygon")
        self.assertEqual(n,4)
        x["features"][0]["geometry"]=g
        self.assertEqual(parse_boundary(json.dumps(x).encode(),"2400001"),(g,n))

    def test_invalid_inputs(self):
        for update in ({"type":"Point"}, {"coordinates":[]},
                       {"coordinates":[[[-5,-35],[-5,-34.9],[-4.9,-34.9],[-5,-35]]]},
                       {"coordinates":[[[-35,-5,1],[-34.9,-5],[-34.9,-4.9],[-35,-5]]]},
                       {"coordinates":[[[-35,-5],[-34.9,-5],[-34.9,-4.9],[-35,-5.1]]]}):
            x=fixture()
            x["features"][0]["geometry"].update(update)
            with self.assertRaises(ValueError):
                parse_boundary(json.dumps(x).encode(),"2400001")
        for raw in (json.dumps(fixture("2400002")).encode(), b'{"type":"FeatureCollection","type":"FeatureCollection"}',b" "* (MAX_BYTES+1)):
            with self.assertRaises(ValueError):
                parse_boundary(raw,"2400001")
