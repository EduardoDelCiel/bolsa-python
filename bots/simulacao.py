"""Simulação: robôs negociando por várias rodadas, com o ranking no final.

A API precisa estar rodando em outro terminal (uvicorn app.main:app). Depois:

    python -m bots.simulacao
    python -m bots.simulacao --rodadas 100 --aleatorios 6 --semente 42

Todas as opções: python -m bots.simulacao --help
"""

import argparse
import math
import random
import sys
import time
from collections.abc import Callable
from typing import NamedTuple

import httpx2

from bots.api import Api, centavos
from bots.robos import (
    Aleatorio,
    CacadorDePechinchas,
    FormadorDeMercado,
    Robo,
    SeguidorDeTendencia,
)

URL_PADRAO = "http://127.0.0.1:8000"


class Colocacao(NamedTuple):
    colocacao: int
    robo: Robo
    patrimonio: int


def simular(
    api: Api,
    rodadas: int,
    quantidades: dict[type[Robo], int],
    sorteio: random.Random,
    pausa: float = 0,
    escrever: Callable[[str], None] = print,
) -> list[Colocacao]:
    """Cria os robôs, joga as rodadas, mostra o resultado e devolve o ranking."""
    robos = criar_robos(api, quantidades, sorteio)
    if not robos:
        raise ValueError("A simulação precisa de pelo menos um robô.")
    precos_iniciais = api.ultimos_precos()
    # Todos os robôs começam com o mesmo dinheiro e as mesmas ações.
    inicial = centavos(api.carteira(robos[0].id)["patrimonio"])
    escrever(f"Simulação com {len(robos)} robôs e {rodadas} rodadas.")
    escrever(f"Cada robô começa com patrimônio de {dinheiro(inicial)}.")
    escrever("")

    # Contadores do começo, para o resumo do fim.
    aceitas, recusadas = api.ordens_aceitas, api.ordens_recusadas
    negocios = api.negocios
    ordem_de_jogo = list(robos)
    try:
        for rodada in range(1, rodadas + 1):
            aceitas_antes, negocios_antes = api.ordens_aceitas, api.negocios
            # A cada rodada, os robôs jogam numa ordem diferente.
            sorteio.shuffle(ordem_de_jogo)
            for robo in ordem_de_jogo:
                robo.jogar()
            escrever(
                f"Rodada {rodada} de {rodadas}: "
                f"{api.ordens_aceitas - aceitas_antes} ordens, "
                f"{api.negocios - negocios_antes} negócios"
            )
            if pausa:
                time.sleep(pausa)
    except KeyboardInterrupt:
        escrever("Simulação interrompida.")

    # As ordens que sobraram saem do livro, para não ficarem ofertas de robôs parados.
    for robo in robos:
        robo.cancelar_ordens()

    ranking = ranking_da_simulacao(api, robos)
    mostrar_precos(precos_iniciais, api.ultimos_precos(), escrever)
    mostrar_ranking(ranking, inicial, escrever)
    escrever("")
    escrever(
        f"Ao todo: {api.ordens_aceitas - aceitas} ordens aceitas, "
        f"{api.ordens_recusadas - recusadas} recusadas e "
        f"{api.negocios - negocios} negócios."
    )
    return ranking


def criar_robos(
    api: Api, quantidades: dict[type[Robo], int], sorteio: random.Random
) -> list[Robo]:
    """Cria os robôs de cada estratégia: Aleatório 1, Aleatório 2..."""
    robos = []
    for classe, quantidade in quantidades.items():
        for numero in range(1, quantidade + 1):
            nome = f"{classe.estrategia.capitalize()} {numero}"
            robos.append(classe(api, nome, sorteio))
    return robos


def ranking_da_simulacao(api: Api, robos: list[Robo]) -> list[Colocacao]:
    """Ranking só com os robôs desta simulação.

    O GET /ranking traz todos os investidores do banco, inclusive pessoas e robôs
    de simulações anteriores. Aqui a colocação é contada só entre os robôs desta,
    e quem empata divide a colocação, como na API.
    """
    por_id = {robo.id: robo for robo in robos}
    ranking = []
    for linha in api.ranking():  # já vem do maior para o menor patrimônio
        robo = por_id.get(linha["id"])
        if robo is None:
            continue
        patrimonio = centavos(linha["patrimonio"])
        if ranking and ranking[-1].patrimonio == patrimonio:
            colocacao = ranking[-1].colocacao
        else:
            colocacao = len(ranking) + 1
        ranking.append(Colocacao(colocacao, robo, patrimonio))
    return ranking


def mostrar_precos(
    iniciais: dict[str, int], finais: dict[str, int], escrever: Callable[[str], None]
) -> None:
    escrever("")
    escrever("Preços, do começo ao fim:")
    for codigo, inicial in iniciais.items():
        final = finais[codigo]
        escrever(
            f"  {codigo:<6}  {dinheiro(inicial):>9} -> {dinheiro(final):>9}"
            f"  ({porcentagem(final - inicial, inicial)})"
        )


def mostrar_ranking(
    ranking: list[Colocacao], inicial: int, escrever: Callable[[str], None]
) -> None:
    largura = max(len(linha.robo.nome) for linha in ranking)
    escrever("")
    escrever("Ranking dos robôs:")
    for linha in ranking:
        resultado = linha.patrimonio - inicial
        escrever(
            f"  {linha.colocacao:>2}. {linha.robo.nome:<{largura}}"
            f"  {dinheiro(linha.patrimonio):>12}"
            f"  {com_sinal(resultado):>11} ({porcentagem(resultado, inicial)})"
        )

    escrever("")
    primeiros = [linha for linha in ranking if linha.colocacao == 1]
    resultado = com_sinal(primeiros[0].patrimonio - inicial)
    if len(primeiros) == 1:
        escrever(
            f"Quem ganhou: {primeiros[0].robo.nome}, com "
            f"{dinheiro(primeiros[0].patrimonio)} ({resultado})."
        )
    else:
        nomes = ", ".join(linha.robo.nome for linha in primeiros[:-1])
        escrever(
            f"Empate no primeiro lugar: {nomes} e {primeiros[-1].robo.nome}, "
            f"com {dinheiro(primeiros[0].patrimonio)} cada ({resultado})."
        )

    # Média do resultado (ganho ou perda) dos robôs de cada estratégia.
    resultados = {}
    for linha in ranking:
        resultados.setdefault(linha.robo.estrategia, []).append(
            linha.patrimonio - inicial
        )
    medias = {
        estrategia: round(sum(valores) / len(valores))
        for estrategia, valores in resultados.items()
    }
    escrever("")
    escrever("Resultado médio por estratégia:")
    largura = max(len(estrategia) for estrategia in medias)
    for estrategia, media in sorted(medias.items(), key=lambda item: -item[1]):
        escrever(f"  {estrategia:<{largura}}  {com_sinal(media):>11}")


def dinheiro(centavos: int) -> str:
    """Valor no formato R$ 28.193,00."""
    sinal = "-" if centavos < 0 else ""
    inteiro, resto = divmod(abs(centavos), 100)
    return f"{sinal}R$ {inteiro:,}".replace(",", ".") + f",{resto:02d}"


def com_sinal(centavos: int) -> str:
    """Ganho ou perda: +R$ 319,30 ou -R$ 50,00."""
    return dinheiro(centavos) if centavos < 0 else "+" + dinheiro(centavos)


def porcentagem(parte: int, total: int) -> str:
    return f"{parte / total * 100:+.2f}%".replace(".", ",")


def inteiro_a_partir_de(minimo: int) -> Callable[[str], int]:
    """Para o argparse: converte o texto em número inteiro e confere o mínimo."""

    def converter(texto: str) -> int:
        try:
            numero = int(texto)
        except ValueError:
            raise argparse.ArgumentTypeError(
                f"esperava um número inteiro, veio {texto!r}"
            ) from None
        if numero < minimo:
            raise argparse.ArgumentTypeError(f"precisa ser {minimo} ou mais")
        return numero

    return converter


def ler_opcoes(argumentos: list[str] | None = None) -> argparse.Namespace:
    leitor = argparse.ArgumentParser(
        prog="python -m bots.simulacao",
        description="Coloca robôs para negociar na Bolsa Fictícia e mostra o ranking "
        "no final. A API precisa estar rodando.",
        add_help=False,
    )
    leitor.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    leitor.add_argument(
        "--rodadas",
        type=inteiro_a_partir_de(1),
        metavar="N",
        default=50,
        help="quantas rodadas; em cada uma, todos os robôs jogam uma vez "
        "(padrão: %(default)s)",
    )
    quantidade = inteiro_a_partir_de(0)
    leitor.add_argument(
        "--aleatorios",
        type=quantidade,
        metavar="N",
        default=6,
        help="quantos robôs aleatórios (padrão: %(default)s)",
    )
    leitor.add_argument(
        "--formadores",
        type=quantidade,
        metavar="N",
        default=2,
        help="quantos formadores de mercado (padrão: %(default)s)",
    )
    leitor.add_argument(
        "--seguidores",
        type=quantidade,
        metavar="N",
        default=2,
        help="quantos seguidores de tendência (padrão: %(default)s)",
    )
    leitor.add_argument(
        "--cacadores",
        type=quantidade,
        metavar="N",
        default=2,
        help="quantos caçadores de pechinchas (padrão: %(default)s)",
    )
    leitor.add_argument(
        "--semente",
        type=int,
        metavar="N",
        help="número que fixa o sorteio: num banco novo, a mesma semente repete "
        "a mesma simulação",
    )
    leitor.add_argument(
        "--pausa",
        type=float,
        metavar="SEGUNDOS",
        default=0,
        help="segundos de espera entre as rodadas, para acompanhar o mercado "
        "pelo /docs (padrão: %(default)s)",
    )
    leitor.add_argument(
        "--url", default=URL_PADRAO, help="endereço da API (padrão: %(default)s)"
    )
    opcoes = leitor.parse_args(argumentos)
    if not math.isfinite(opcoes.pausa):
        leitor.error("a pausa precisa ser um número de segundos")
    if opcoes.pausa < 0:
        leitor.error("a pausa não pode ser negativa")
    total = opcoes.aleatorios + opcoes.formadores + opcoes.seguidores + opcoes.cacadores
    if total == 0:
        leitor.error("a simulação precisa de pelo menos um robô")
    return opcoes


def main(argumentos: list[str] | None = None) -> int:
    opcoes = ler_opcoes(argumentos)
    quantidades = {
        Aleatorio: opcoes.aleatorios,
        FormadorDeMercado: opcoes.formadores,
        SeguidorDeTendencia: opcoes.seguidores,
        CacadorDePechinchas: opcoes.cacadores,
    }
    sorteio = random.Random(opcoes.semente)
    try:
        with httpx2.Client(base_url=opcoes.url, timeout=10) as cliente:
            simular(Api(cliente), opcoes.rodadas, quantidades, sorteio, opcoes.pausa)
    except KeyboardInterrupt:
        # Ctrl+C fora das rodadas: na criação dos robôs ou na limpeza do fim.
        print("Simulação interrompida antes do fim.", file=sys.stderr)
        return 1
    except httpx2.RequestError:
        print(f"Não foi possível falar com a API em {opcoes.url}.", file=sys.stderr)
        print(
            "Ela está rodando? Suba o servidor em outro terminal com: "
            "uvicorn app.main:app",
            file=sys.stderr,
        )
        return 1
    except httpx2.HTTPStatusError as erro:
        pedido = erro.request
        print(
            f"A API respondeu com erro {erro.response.status_code} em "
            f"{pedido.method} {pedido.url.path}: {erro.response.text}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
