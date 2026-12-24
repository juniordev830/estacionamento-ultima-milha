import unittest
from fastapi.testclient import TestClient
from cidade360.main import app


class WebCatalogTests(unittest.TestCase):
    def test_page_and_explicit_assets(self):
        with TestClient(app) as client:
            for path, mime in (("/", "text/html"), ("/catalog/catalog.css", "text/css"),
                               ("/catalog/catalog.js", "application/javascript")):
                result = client.get(path)
                self.assertEqual(result.status_code, 200)
                self.assertIn(mime, result.headers["content-type"])
                self.assertIn("connect-src 'self'", result.headers["content-security-policy"])
                self.assertIn("frame-ancestors 'none'", result.headers["content-security-policy"])
                self.assertEqual(result.headers["x-content-type-options"], "nosniff")
                self.assertEqual(result.headers["referrer-policy"], "no-referrer")
                self.assertEqual(result.headers["cache-control"], "no-store")
            self.assertEqual(client.get("/catalog/unknown.js").status_code, 404)
            self.assertEqual(client.get("/catalog/register_price.py").status_code, 404)

    def test_no_inline_or_external_dependencies_and_safe_location(self):
        with TestClient(app) as client:
            page = client.get("/")
            self.assertIn('lang="pt-BR"', page.text)
            self.assertIn('src="/catalog/catalog.js"', page.text)
            self.assertNotIn("<script>", page.text)
            self.assertNotIn("https://", page.text)
            js = client.get("/catalog/catalog.js").text
            self.assertNotIn("innerHTML", js)
            self.assertNotIn("localStorage", js)
            self.assertNotIn("navigator.geolocation", js)
            self.assertNotIn("https://", js)
