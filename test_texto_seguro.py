"""Regression checks for safe single-line parking labels and CSV exports."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from app import run
from relatorio_csv import celula


class TextoSeguroTest(unittest.TestCase):
    def setUp(self):
        self.data = dict(origem="Origem fictícia", destino="Destino fictício",
                         teto_reais=10, teto_caminhada_min=10,
                         opcoes=[dict(nome="Ponto fictício", local="Rua A",
                                      carro=3, caminhada=2, preco=1)])

    def test_controls_rejected_even_for_filtered_options(self):
        for field in ("nome", "local"):
            for control in ("\x00", "\r", "\n", "\t", "\x1b", "\x7f", "\x85"):
                with self.subTest(field=field, control=repr(control)):
                    rejected = dict(self.data["opcoes"][0], preco=11)
                    rejected[field] = "MARCADOR" + control + "FICTÍCIO"
                    with self.assertRaisesRegex(ValueError, "controle"):
                        run(dict(self.data, opcoes=[rejected]))

    def test_cli_rejects_controls_without_disclosing_input_or_partial_output(self):
        for field in ("origem", "destino"):
            for flags in ([], ["--csv"], ["--resumo"]):
                with self.subTest(field=field, flags=flags):
                    payload = json.dumps(dict(self.data, **{field: "MARCADOR\x1b"})).encode()
                    result = subprocess.run([sys.executable, str(Path(__file__).with_name("app.py")),
                                             "-", *flags], input=payload, capture_output=True, timeout=5)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"controle", result.stderr)
                    self.assertNotIn(b"MARCADOR", result.stderr)

    def test_bom_whitespace_cannot_mask_spreadsheet_formula(self):
        for prefix in ("\ufeff", " \ufeff ", "\ufeff\ufeff\u00a0"):
            for formula in ("=A1", "+A1", "-A1", "@A1", "＝A1"):
                with self.subTest(prefix=prefix, formula=formula):
                    value = prefix + formula
                    self.assertEqual(celula(value), "'" + value)
        self.assertEqual(celula("\ufeffAção"), "\ufeffAção")

    def test_unicode_valid_labels_still_accepted(self):
        item = dict(self.data["opcoes"][0], nome="Estação 🅿️", local="Praça São José")
        result = run(dict(self.data, opcoes=[item]))
        self.assertEqual(result["opcoes"][0]["nome"], "Estação 🅿️")
