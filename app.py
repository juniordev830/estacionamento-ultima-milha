'Compare pontos de estacionamento, com links para dirigir até lá e caminhar ao destino.'


from math import isfinite


def texto(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Use texto não vazio.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("O texto contém caractere Unicode incompleto.") from None
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
        raise ValueError("O texto contém caractere de controle.")
    return value.strip()


def numero(value, minimo=0):
    if type(value) not in (int, float) or value < minimo or (
        type(value) is float and not isfinite(value)
    ):
        raise ValueError(f"Use um número finito a partir de {minimo}.")
    return value


from urllib.parse import urlencode


MODOS = {"carro": "driving", "a-pe": "walking", "bicicleta": "bicycling", "onibus": "transit"}


def _url(acao, parametros):
    url = "https://www.google.com/maps/" + acao + "?" + urlencode({"api": 1, **parametros})
    if len(url) > 2048:
        raise ValueError("O endereço gerado ultrapassa o limite do Google Maps.")
    return url


def rota(origem, destino, modo="carro", paradas=(), evitar_pedagios=False):
    if isinstance(paradas, (str, bytes)) or paradas is None:
        raise ValueError("As paradas devem ser uma sequência de endereços.")
    try:
        from itertools import islice
        pontos = [texto(parada) for parada in islice(paradas, 4)]
    except TypeError as exc:
        raise ValueError("As paradas devem ser uma sequência de endereços.") from exc
    if len(pontos) > 3 or any("|" in parada for parada in pontos):
        raise ValueError("Use até 3 paradas por link e evite o caractere |.")
    if modo not in MODOS:
        raise ValueError(f"Modo desconhecido: {modo}")
    params = {"origin": texto(origem), "destination": texto(destino), "travelmode": MODOS[modo]}
    if pontos:
        params["waypoints"] = "|".join(pontos)
    if evitar_pedagios:
        params["avoid"] = "tolls"
    return _url("dir/", params)


def run(data, *, diagnostico=False):
    if not isinstance(data, dict):
        raise ValueError("A entrada deve ser um objeto JSON.")
    pontos = data.get("opcoes")
    if not isinstance(pontos, list) or len(pontos) > 100 or any(
        not isinstance(item, dict) for item in pontos
    ):
        raise ValueError("Informe até 100 opções de estacionamento como objetos.")
    origem, destino = texto(data["origem"]), texto(data["destino"])
    reais = numero(data["teto_reais"])
    caminhada = numero(data["teto_caminhada_min"])
    criterio = data.get("ordenar_por", "tempo")
    if criterio not in ("tempo", "preco", "caminhada"):
        raise ValueError("ordenar_por deve ser tempo, preco ou caminhada.")
    limite_total = numero(data["teto_total_min"]) if "teto_total_min" in data else None
    opcoes = []
    criterios = ("preco", "caminhada", "tempo_total")
    por_criterio = dict.fromkeys(criterios, 0)
    combinacoes = {
        "+".join(c for i, c in enumerate(criterios) if mask & (1 << i)): 0
        for mask in range(1, 8)
    }
    for item in pontos:
        dirigir, andar, custo = (numero(item[campo]) for campo in ("carro", "caminhada", "preco"))
        # Validate every record, even when its values place it outside the
        # requested limits. A stricter filter must not hide malformed input.
        nome, local = texto(item["nome"]), texto(item["local"])
        try:
            total_minutos = dirigir + andar
        except OverflowError as exc:
            raise ValueError("A duração total não pode ser representada.") from exc
        if type(total_minutos) is float and not isfinite(total_minutos):
            raise ValueError("A duração total não pode ser representada.")

        excedidos = tuple(c for c, excedeu in zip(criterios, (
            custo > reais, andar > caminhada,
            limite_total is not None and total_minutos > limite_total,
        )) if excedeu)
        if excedidos:
            if diagnostico:
                for criterio_excedido in excedidos:
                    por_criterio[criterio_excedido] += 1
                combinacoes["+".join(excedidos)] += 1
            continue
        opcoes.append({"minutos_caminhada": andar, "nome": nome, "total_minutos": total_minutos,
                       "custo": custo, "mapa_carro": rota(origem, local),
                       "mapa_caminhada": rota(local, destino, "a-pe")})
    if diagnostico:
        return {
            "total_opcoes": len(pontos),
            "dentro_do_limite": len(opcoes),
            "fora_do_limite": len(pontos) - len(opcoes),
            "limite_total_configurado": limite_total is not None,
            "por_criterio": por_criterio,
            "combinacoes_exclusivas": combinacoes,
        }
    campos = {"tempo": ("total_minutos", "custo"),
              "preco": ("custo", "total_minutos"),
              "caminhada": ("minutos_caminhada", "total_minutos", "custo")}[criterio]
    opcoes.sort(key=lambda item: (*[item[campo] for campo in campos], item["nome"].casefold()))
    if "ordenar_por" not in data:
        for item in opcoes:
            item.pop("minutos_caminhada")
    return {"opcoes": opcoes, "dentro_do_limite": len(opcoes)}


def resumo(relatorio, total_opcoes):
    """Omitir identificação, endereços e URLs, sem alterar os filtros aplicados."""
    aceitas = relatorio["opcoes"]
    custos = [item["custo"] for item in aceitas]
    tempos = [item["total_minutos"] for item in aceitas]
    return {
        "total_opcoes": total_opcoes,
        "dentro_do_limite": len(aceitas),
        "fora_do_limite": total_opcoes - len(aceitas),
        "custo_minimo": min(custos, default=None),
        "custo_maximo": max(custos, default=None),
        "tempo_minimo": min(tempos, default=None),
        "tempo_maximo": max(tempos, default=None),
    }


def alternativas_eficientes(relatorio):
    """Retain every non-dominated option, preserving the requested ordering.

    A dominates B only if A is no worse on all three metrics and strictly
    better on at least one. Identical metrics remain distinct alternatives.
    With at most 100 validated records, the quadratic comparison is bounded.
    """
    aceitas = relatorio["opcoes"]
    campos = ("custo", "total_minutos", "minutos_caminhada")
    medidas = [tuple(item[campo] for campo in campos) for item in aceitas]

    def domina(a, b):
        return all(x <= y for x, y in zip(a, b)) and any(
            x < y for x, y in zip(a, b)
        )

    selecionadas = [
        item for item, medidas_item in zip(aceitas, medidas)
        if not any(domina(outra, medidas_item) for outra in medidas)
    ]
    return {
        "opcoes": selecionadas,
        "dentro_do_limite": len(aceitas),
        "eficientes": len(selecionadas),
        "opcoes_dominadas": len(aceitas) - len(selecionadas),
    }


import argparse
import sys
import os
import stat
from relatorio_csv import escrever_csv
import json
import io
from pathlib import Path

MAX_JSON_BYTES = 1_000_000


def objeto_sem_campos_repetidos(pares):
    objeto = {}
    for chave, valor in pares:
        if chave in objeto:
            raise ValueError("Campo JSON repetido.")
        objeto[chave] = valor
    return objeto


def rejeitar_constante_json(constante):
    raise ValueError(f"Constante numérica inválida em JSON: {constante}.")


def _file_fingerprint(snapshot):
    return (snapshot.st_dev, snapshot.st_ino, snapshot.st_mode,
            snapshot.st_size, snapshot.st_mtime_ns, snapshot.st_ctime_ns)


def read_input(path):
    """Read only a bounded regular file, or explicitly requested stdin."""
    if path == "-":
        return sys.stdin.buffer.read(MAX_JSON_BYTES + 1)
    filename = Path(path)
    try:
        before = filename.lstat()
        if not stat.S_ISREG(before.st_mode):
            raise OSError()
        # POSIX flags also protect against a swapped FIFO or final symlink.
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(filename, flags)
        try:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode) or _file_fingerprint(before) != _file_fingerprint(opened):
                raise OSError()
            with os.fdopen(fd, "rb", closefd=False) as source:
                raw = source.read(MAX_JSON_BYTES + 1)
                # Reject observable changes while reading, including replacement
                # of the pathname. This is not a transactional file snapshot.
                if (_file_fingerprint(os.fstat(fd)) != _file_fingerprint(opened)
                        or _file_fingerprint(filename.lstat()) != _file_fingerprint(opened)
                        or len(raw) != min(opened.st_size, MAX_JSON_BYTES + 1)):
                    raise OSError()
                return raw
        finally:
            os.close(fd)
    except OSError:
        raise ValueError("Entrada indisponível: use um arquivo regular sem link simbólico.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entrada", help="Arquivo JSON com os dados ou - para a entrada padrão")
    formato = parser.add_mutually_exclusive_group()
    formato.add_argument("--csv", action="store_true", help="Exportar as opções de estacionamento e seus percursos em CSV")
    formato.add_argument("--resumo", action="store_true", help="Exportar apenas totais e faixas, sem nomes, endereços ou links")
    formato.add_argument("--eficientes", action="store_true", help="Exibir alternativas não dominadas em custo, tempo total e caminhada")
    formato.add_argument("--diagnostico-limites", action="store_true",
                         help="Contar exclusões por critérios e combinações, sem nomes ou links")
    args = parser.parse_args()

    try:
        raw = read_input(args.entrada)
        if len(raw) > MAX_JSON_BYTES:
            raise ValueError("JSON excede o limite de 1 MB.")
        data = json.loads(
            raw,
            object_pairs_hook=objeto_sem_campos_repetidos,
            parse_constant=rejeitar_constante_json,
        )
        if not isinstance(data, dict):
            raise ValueError("A entrada deve ser um objeto JSON.")
        # Request walking metrics internally without modifying the caller's
        # JSON or changing ordering/default fields in the legacy reports.
        if args.eficientes and "ordenar_por" not in data:
            data = {**data, "ordenar_por": "tempo"}
        result = run(data, diagnostico=args.diagnostico_limites)
        if args.eficientes:
            result = alternativas_eficientes(result)
        # Stage the complete report before writing stdout. In particular,
        # the sum of two representable integers may exceed Python's decimal
        # conversion limit during JSON or CSV serialization.
        if args.resumo:
            result = resumo(result, len(data["opcoes"]))
        if args.csv:
            buffer = io.StringIO(newline="")
            escrever_csv(result, buffer)
            report = buffer.getvalue()
        else:
            report = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    except RecursionError:
        parser.exit(2, "O JSON tem níveis de aninhamento demais.\n")
    except (KeyError, TypeError, ValueError, UnicodeError, OSError) as exc:
        parser.exit(2, f"Erro nos dados ou na execução: {exc}\n")

    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(report)


if __name__ == "__main__":
    main()
