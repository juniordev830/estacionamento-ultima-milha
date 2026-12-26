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

    @unittest.skipUnless(getattr(sys, 'get_int_max_str_digits', lambda: 0)(),
                         'Python runtime without integer conversion limit')
    def test_resultado_nao_convertivel_nao_emite_relatorio_parcial(self):
        # Each value fits the runtime's decimal conversion limit, but their sum
        # does not. A normal first option would precede the failing CSV row.
        digits = sys.get_int_max_str_digits()
        if digits > 100_000:
            self.skipTest('runtime conversion limit exceeds input fixture budget')
        huge = 10 ** digits - 1
        candidate = dict(self.valid, nome='Ponto fictício B', preco=3,
                         carro=huge, caminhada=huge)
        data = dict(self.data, teto_caminhada_min=huge, opcoes=[self.valid, candidate])
        del data['teto_total_min']
        payload = json.dumps(data).encode()
        script = Path(__file__).with_name('app.py')
        for flags in ([], ['--csv']):
            with self.subTest(flags=flags):
                result = subprocess.run([sys.executable, str(script), '-', *flags],
                                        input=payload, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b'')
                self.assertNotIn(b'Traceback', result.stderr)
