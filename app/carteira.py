"""Regras da carteira: cadastro de investidores e cálculo do patrimônio.

Tudo em centavos. A conversão para reais fica para a hora de montar a resposta da API.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos import Acao, Posicao, Usuario

SALDO_INICIAL = 1_000_000  # R$ 10.000,00
ACOES_INICIAIS = 100  # de cada empresa


def cadastrar_investidor(sessao: Session, nome: str, eh_bot: bool = False) -> Usuario:
    """Cria o investidor com o saldo inicial e ACOES_INICIAIS ações de cada empresa."""
    usuario = Usuario(nome=nome, eh_bot=eh_bot, saldo=SALDO_INICIAL)
    for acao in sessao.scalars(select(Acao).order_by(Acao.id)):
        usuario.posicoes.append(Posicao(acao=acao, quantidade=ACOES_INICIAIS))
    sessao.add(usuario)
    sessao.commit()
    return usuario


def valor_da_posicao(posicao: Posicao) -> int:
    """Ações livres e reservadas vezes o último preço."""
    quantidade = posicao.quantidade + posicao.quantidade_reservada
    return quantidade * posicao.acao.ultimo_preco


def valor_em_acoes(usuario: Usuario) -> int:
    return sum(valor_da_posicao(posicao) for posicao in usuario.posicoes)


def patrimonio(usuario: Usuario) -> int:
    """Dinheiro livre e reservado mais o valor das ações.

    O reservado entra na conta porque continua sendo do investidor. Sem ele,
    o patrimônio cairia toda vez que alguém enviasse uma ordem.
    """
    return usuario.saldo + usuario.saldo_reservado + valor_em_acoes(usuario)
