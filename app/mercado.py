"""Consultas de mercado: livro de ofertas, histórico de negócios e ranking.

Aqui só se lê o banco, nada é alterado. Todos os valores são em centavos.
"""

from typing import NamedTuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.carteira import patrimonio
from app.modelos import Negocio, Ordem, Usuario
from app.motor import NO_LIVRO


class NivelDePreco(NamedTuple):
    preco: int
    quantidade: int  # soma do que falta negociar nas ordens desse preço
    ordens: int  # quantas ordens estão esperando nesse preço


class LinhaDoRanking(NamedTuple):
    colocacao: int
    usuario: Usuario
    patrimonio: int


def livro_de_ofertas(sessao: Session, acao_id: int, lado: str) -> list[NivelDePreco]:
    """Um lado do livro: as ordens abertas ou parciais, somadas por preço.

    Em cima fica quem tem prioridade, como na fila do motor: nas compras, o maior
    preço; nas vendas, o menor.
    """
    ordem_dos_precos = Ordem.preco.desc() if lado == "compra" else Ordem.preco
    consulta = (
        select(Ordem.preco, func.sum(Ordem.quantidade_restante), func.count())
        .where(
            Ordem.acao_id == acao_id,
            Ordem.lado == lado,
            Ordem.status.in_(NO_LIVRO),
        )
        .group_by(Ordem.preco)
        .order_by(ordem_dos_precos)
    )
    return [NivelDePreco(*linha) for linha in sessao.execute(consulta)]


def ultimos_negocios(sessao: Session, acao_id: int, limite: int) -> list[Negocio]:
    """Os negócios mais recentes da ação, do mais novo para o mais antigo.

    A ordem é pelo id, que cresce a cada negócio. O horário não serve para isso,
    porque vários negócios podem sair no mesmo segundo.
    """
    consulta = (
        select(Negocio)
        .where(Negocio.acao_id == acao_id)
        .order_by(Negocio.id.desc())
        .limit(limite)
    )
    return list(sessao.scalars(consulta))


def ranking(sessao: Session) -> list[LinhaDoRanking]:
    """Todos os investidores, pessoas e robôs, do maior para o menor patrimônio.

    O patrimônio é calculado como na carteira, então os dois sempre batem. Quem
    empata fica com a mesma colocação (1, 1, 3...), na ordem de cadastro.
    """
    usuarios = sessao.scalars(select(Usuario)).all()
    em_ordem = sorted(
        ((patrimonio(usuario), usuario) for usuario in usuarios),
        key=lambda par: (-par[0], par[1].id),
    )
    linhas: list[LinhaDoRanking] = []
    for numero, (valor, usuario) in enumerate(em_ordem, start=1):
        if linhas and linhas[-1].patrimonio == valor:
            colocacao = linhas[-1].colocacao
        else:
            colocacao = numero
        linhas.append(LinhaDoRanking(colocacao, usuario, valor))
    return linhas
