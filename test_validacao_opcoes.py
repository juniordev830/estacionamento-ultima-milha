"""Validate the input catalog before publishing a filtered comparison."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from app import run


class ValidationBeforeFiltering(unittest.TestCase):
    def setUp(self):
        self.valid = dict(nome="Ponto fictício A", local="Rua A", carro=5, caminhada=3, preco=2)
        self.data = dict(origem="Origem fictícia", destino="Destino fictício",
                         teto_reais=10, teto_caminhada_min=10, teto_total_min=15,
                         opcoes=[self.valid])

    def test_invalid_text_cannot_be_hidden_by_any_filter(self):
        for filter_out in (dict(preco=11), dict(caminhada=11), dict(carro=16)):
            for field, invalid in (("nome", ""), ("local", None),
                                   ("nome", chr(0xD800)), ("local", chr(0xD800))):
                with self.subTest(filter_out=filter_out, field=field, invalid=repr(invalid)):
                    candidate = dict(self.valid, **filter_out)
                    candidate[field] = invalid
                    with self.assertRaises(ValueError):
                        run(dict(self.data, opcoes=[self.valid, candidate]))

    def test_invalid_duration_cannot_be_hidden_by_price_filter(self):
        candidate = dict(self.valid, preco=11, carro=1e308, caminhada=1e308)
        with self.assertRaisesRegex(ValueError, "duração total"):
            run(dict(self.data, opcoes=[self.valid, candidate]))

    def test_valid_filtered_records_remain_excluded(self):
        candidate = dict(self.valid, preco=11, nome="Ponto fictício B")
        self.assertEqual(run(dict(self.data, opcoes=[self.valid, candidate])), run(self.data))

    def test_invalid_filtered_record_produces_no_partial_output(self):
        candidate = dict(self.valid, preco=11, nome="Marcação fictícia " + chr(0xD800))
        payload = json.dumps(dict(self.data, opcoes=[self.valid, candidate])).encode()
        script = Path(__file__).with_name("app.py")
        for flags in ([], ["--csv"]):
            with self.subTest(flags=flags):
                result = subprocess.run([sys.executable, str(script), "-", *flags],
                                        input=payload, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"Unicode incompleto", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertNotIn(b"Mar", result.stderr)
