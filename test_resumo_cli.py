"""Verifica o relatório agregado pela interface pública do comparador."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


COMMAND = [sys.executable, str(Path(__file__).with_name("app.py")), "-"]


class ResumoCliTest(unittest.TestCase):
    def fixture(self):
        return {
            "origem": "ORIGEM_FICTICIA_PRIVADA",
            "destino": "DESTINO_FICTICIO_PRIVADO",
            "teto_reais": 12,
            "teto_caminhada_min": 15,
            "teto_total_min": 22,
            "opcoes": [
                {"nome": "NOME_PRIVADO_A", "local": "LOCAL_PRIVADO_A", "carro": 10, "caminhada": 5, "preco": 12},
                {"nome": "NOME_PRIVADO_B", "local": "LOCAL_PRIVADO_B", "carro": 4, "caminhada": 7, "preco": 5},
                {"nome": "NOME_PRIVADO_C", "local": "LOCAL_PRIVADO_C", "carro": 20, "caminhada": 3, "preco": 2},
                {"nome": "NOME_PRIVADO_D", "local": "LOCAL_PRIVADO_D", "carro": 2, "caminhada": 2, "preco": 13},
                {"nome": "NOME_PRIVADO_E", "local": "LOCAL_PRIVADO_E", "carro": 1, "caminhada": 16, "preco": 2},
            ],
        }

    def invoke(self, data, *flags):
        return subprocess.run(COMMAND + list(flags), input=json.dumps(data).encode(),
                              capture_output=True, timeout=4)

    def test_apenas_agregados_e_limites(self):
        data = self.fixture()
        for order in ("tempo", "preco", "caminhada"):
            with self.subTest(order=order):
                data["ordenar_por"] = order
                result = self.invoke(data, "--resumo")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {
                    "total_opcoes": 5,
                    "dentro_do_limite": 2,
                    "fora_do_limite": 3,
                    "custo_minimo": 5,
                    "custo_maximo": 12,
                    "tempo_minimo": 11,
                    "tempo_maximo": 15,
                })
                self.assertNotIn(b"PRIVAD", result.stdout)
                self.assertNotIn(b"google", result.stdout)

    def test_sem_opcoes_aceitas(self):
        data = self.fixture()
        data["teto_reais"] = 0
        result = self.invoke(data, "--resumo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "total_opcoes": 5, "dentro_do_limite": 0, "fora_do_limite": 5,
            "custo_minimo": None, "custo_maximo": None,
            "tempo_minimo": None, "tempo_maximo": None,
        })

    def test_valida_registro_mesmo_fora_do_limite(self):
        data = self.fixture()
        data["opcoes"][4]["nome"] = ""
        result = self.invoke(data, "--resumo")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")

    def test_csv_e_resumo_incompativeis(self):
        result = self.invoke(self.fixture(), "--resumo", "--csv")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
