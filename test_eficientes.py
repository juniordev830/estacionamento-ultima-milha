"""Compare efficient alternatives using fictitious inputs only."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).with_name("app.py")


def option(name, drive, walk, price):
    return dict(nome=name, local="Ponto fictício " + name, carro=drive,
                caminhada=walk, preco=price)


class EfficientOptions(unittest.TestCase):
    def setUp(self):
        self.data = dict(origem="Origem fictícia", destino="Destino fictício",
                         teto_reais=10, teto_caminhada_min=10, teto_total_min=20,
                         opcoes=[option("A", 5, 3, 5), option("B", 6, 3, 6),
                                 option("C", 8, 1, 4), option("D", 5, 3, 5),
                                 option("E", 1, 1, 11), option("F", 8, 5, 3)])

    def cli(self, data, *flags):
        return subprocess.run([sys.executable, str(SCRIPT), "-", *flags],
                              input=json.dumps(data).encode(), capture_output=True,
                              timeout=5)

    def test_tradeoffs_and_equal_alternatives_preserved(self):
        p = self.cli(self.data, "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        report = json.loads(p.stdout)
        self.assertEqual(report["dentro_do_limite"], 5)
        self.assertEqual(report["opcoes_dominadas"], 1)
        self.assertEqual(report["eficientes"], 4)
        self.assertEqual([item["nome"] for item in report["opcoes"]], ["A", "D", "C", "F"])
        self.assertEqual(report["opcoes"][2]["minutos_caminhada"], 1)

    def test_ordering_and_legacy_unchanged(self):
        data = dict(self.data, ordenar_por="preco")
        p = self.cli(data, "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual([x["nome"] for x in json.loads(p.stdout)["opcoes"]], ["F", "C", "A", "D"])
        report = json.loads(self.cli(self.data).stdout)
        self.assertEqual(len(report["opcoes"]), 5)
        self.assertNotIn("minutos_caminhada", report["opcoes"][0])
        self.assertNotIn("eficientes", report)

    def test_no_accepted_alternatives(self):
        p = self.cli(dict(self.data, teto_reais=0), "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(opcoes=[], dentro_do_limite=0,
                                                    eficientes=0, opcoes_dominadas=0))

    def test_validation_not_bypassed_and_formats_conflict(self):
        invalid = dict(self.data, opcoes=self.data["opcoes"] + [option("", 4, 1, 99)])
        p = self.cli(invalid, "--eficientes")
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, b"")
        self.assertNotIn(b"Traceback", p.stderr)
        for flag in ("--csv", "--resumo"):
            p = self.cli(self.data, "--eficientes", flag)
            self.assertEqual(p.returncode, 2)
            self.assertEqual(p.stdout, b"")

    def test_walking_can_keep_a_costlier_slower_option(self):
        data = dict(self.data, opcoes=[option("A", 2, 4, 2), option("B", 7, 1, 3)])
        p = self.cli(data, "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["eficientes"], 2)

    def test_maximum_catalog_and_duplicate_metrics(self):
        options = [option(f"F{i:03}", i, 100 - i, i) for i in range(100)]
        data = dict(self.data, teto_reais=100, teto_caminhada_min=100,
                    teto_total_min=100, opcoes=options)
        p = self.cli(data, "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["eficientes"], 100)
        p = self.cli(dict(data, opcoes=[option(f"F{i:03}", 1, 1, 1)
                                        for i in range(100)]), "--eficientes")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["eficientes"], 100)
