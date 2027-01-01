"""Critérios de exclusão com dados inteiramente fictícios."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("app.py")


def catalog():
    data = dict(origem="ORIGEM_FICTICIA", destino="DESTINO_FICTICIO",
                teto_reais=10, teto_caminhada_min=8, teto_total_min=20,
                opcoes=[])
    for cost, walk, total in itertools.product((False, True), repeat=3):
        walking = 9 if walk else 8
        data["opcoes"].append(dict(nome="NOME_FICTICIO", local="LOCAL_FICTICIO",
                                  carro=(21 if total else 20) - walking,
                                  caminhada=walking, preco=11 if cost else 10))
    return data


class DiagnosticoLimitesTest(unittest.TestCase):
    def cli(self, data, *flags):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.json"
            raw = json.dumps(data).encode()
            path.write_bytes(raw)
            p = subprocess.run([sys.executable, str(SCRIPT), str(path),
                                "--diagnostico-limites", *flags],
                               capture_output=True, timeout=5)
            self.assertEqual(path.read_bytes(), raw)
            return p

    def test_all_combinations_and_privacy(self):
        result = self.cli(catalog())
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report, {
            "total_opcoes": 8, "dentro_do_limite": 1, "fora_do_limite": 7,
            "limite_total_configurado": True,
            "por_criterio": {"preco": 4, "caminhada": 4, "tempo_total": 4},
            "combinacoes_exclusivas": {
                "preco": 1, "caminhada": 1, "tempo_total": 1,
                "preco+caminhada": 1, "preco+tempo_total": 1,
                "caminhada+tempo_total": 1, "preco+caminhada+tempo_total": 1,
            }})
        self.assertNotIn(b"FICTICI", result.stdout)
        self.assertNotIn(b"google", result.stdout)

    def test_optional_total_and_empty_catalog(self):
        data = catalog()
        del data["teto_total_min"]
        report = json.loads(self.cli(data).stdout)
        self.assertFalse(report["limite_total_configurado"])
        self.assertEqual(report["dentro_do_limite"], 2)
        self.assertEqual(report["por_criterio"]["tempo_total"], 0)
        self.assertEqual(sum(report["combinacoes_exclusivas"].values()), 6)
        data["opcoes"] = []
        report = json.loads(self.cli(data).stdout)
        self.assertEqual(report["total_opcoes"], 0)
        self.assertEqual(sum(report["combinacoes_exclusivas"].values()), 0)

    def test_validation_and_format_conflict(self):
        data = catalog()
        data["opcoes"][-1]["nome"] = ""
        result = self.cli(data)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        for flag in ("--csv", "--eficientes", "--resumo"):
            result = self.cli(catalog(), flag)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
