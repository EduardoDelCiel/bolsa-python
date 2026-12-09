"""Regra de ouro: o sistema nunca cria nem destrói dinheiro ou ações.

Investidores mandam centenas de ordens ao acaso, e no final o total de dinheiro
e de ações tem que ser o mesmo do começo.
"""

import random
from collections import Counter
from contextlib import suppress

import pytest
from sqlalchemy import func, select

from app import motor
from app.modelos import Acao, Negocio, Ordem, Posicao, Usuario

CODIGOS = ("PAOQ3", "CAFE4", "MEME11")


def totais(sessao):
    """Todo o dinheiro e todas as ações de cada empresa, livres e reservados."""
    dinheiro = sessao.scalar(select(func.sum(Usuario.saldo + Usuario.saldo_reservado)))
    acoes = sessao.execute(
        select(
            Posicao.acao_id,
            func.sum(Posicao.quantidade + Posicao.quantidade_reservada),
        ).group_by(Posicao.acao_id)
    )
    return dinheiro, dict(acoes.all())


def negociar_ao_acaso(sessao, investidores, sorteio, quantas_ordens):
    precos = dict(sessao.execute(select(Acao.codigo, Acao.ultimo_preco)).all())
    for _ in range(quantas_ordens):
        codigo = sorteio.choice(CODIGOS)
        # Preços até 10% acima ou abaixo do inicial, para sair bastante negócio.
        preco = sorteio.randint(precos[codigo] * 9 // 10, precos[codigo] * 11 // 10)
        # Ordem recusada (sem saldo, sem ações ou autonegociação) faz parte.
        with suppress(motor.OperacaoRecusada):
            motor.enviar_ordem(
                sessao,
                sorteio.choice(investidores),
                codigo,
                sorteio.choice(("compra", "venda")),
                sorteio.randint(1, 30),
                preco,
            )

        # De vez em quando, alguém cancela uma ordem que está no livro.
        if sorteio.random() < 0.2:
            no_livro = sessao.scalars(
                select(Ordem.id).where(Ordem.status.in_(motor.NO_LIVRO))
            ).all()
            if no_livro:
                motor.cancelar_ordem(sessao, sorteio.choice(no_livro))


def conferir_reservas(sessao):
    """O reservado de cada um é o que suas ordens no livro ainda podem gastar
    (compras) ou entregar (vendas)."""
    dinheiro_nas_ordens = Counter()
    acoes_nas_ordens = Counter()
    no_livro = select(Ordem).where(Ordem.status.in_(motor.NO_LIVRO))
    for ordem in sessao.scalars(no_livro):
        restante = ordem.quantidade_restante
        if ordem.lado == "compra":
            dinheiro_nas_ordens[ordem.usuario_id] += restante * ordem.preco
        else:
            acoes_nas_ordens[ordem.usuario_id, ordem.acao_id] += restante

    for usuario in sessao.scalars(select(Usuario)):
        assert usuario.saldo_reservado == dinheiro_nas_ordens[usuario.id]
        for posicao in usuario.posicoes:
            reservadas = acoes_nas_ordens[usuario.id, posicao.acao_id]
            assert posicao.quantidade_reservada == reservadas


def conferir_livro_sem_cruzar(sessao):
    """A compra mais cara do livro é menor que a venda mais barata. Se não
    fosse, as duas já teriam virado negócio."""
    for acao_id in sessao.scalars(select(Acao.id)):
        no_livro = select(Ordem).where(
            Ordem.acao_id == acao_id, Ordem.status.in_(motor.NO_LIVRO)
        )
        ordens = sessao.scalars(no_livro).all()
        compras = [ordem.preco for ordem in ordens if ordem.lado == "compra"]
        vendas = [ordem.preco for ordem in ordens if ordem.lado == "venda"]
        if compras and vendas:
            assert max(compras) < min(vendas)


@pytest.mark.parametrize("semente", [1, 2, 3])
def test_regra_de_ouro_com_500_ordens_ao_acaso(sessao, investidor, semente):
    # Com a mesma semente, saem as mesmas ordens: uma falha pode ser repetida.
    sorteio = random.Random(semente)
    investidores = [investidor(f"Robô {i}", eh_bot=True) for i in range(10)]
    antes = totais(sessao)

    negociar_ao_acaso(sessao, investidores, sorteio, quantas_ordens=500)

    assert totais(sessao) == antes
    # O teste só vale se saíram negócios de verdade.
    assert sessao.scalar(select(func.count()).select_from(Negocio)) > 100
    conferir_reservas(sessao)
    conferir_livro_sem_cruzar(sessao)
