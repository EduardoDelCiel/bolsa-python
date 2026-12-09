"""Testes do motor de ordens, chamado direto, sem passar pela API.

Os valores são em centavos, como no motor: 1250 é R$ 12,50.
Todo investidor começa com R$ 10.000 (1_000_000) e 100 ações de cada empresa.
"""

import pytest
from sqlalchemy import func, select

from app import motor
from app.modelos import Acao, Ordem, Usuario

SALDO_INICIAL = 1_000_000


def comprar(sessao, usuario_id, quantidade, preco, codigo="PAOQ3"):
    return motor.enviar_ordem(sessao, usuario_id, codigo, "compra", quantidade, preco)


def vender(sessao, usuario_id, quantidade, preco, codigo="PAOQ3"):
    return motor.enviar_ordem(sessao, usuario_id, codigo, "venda", quantidade, preco)


def dinheiro(sessao, usuario_id):
    """(saldo livre, saldo reservado)"""
    usuario = sessao.get(Usuario, usuario_id)
    return usuario.saldo, usuario.saldo_reservado


def acoes(sessao, usuario_id, codigo="PAOQ3"):
    """(ações livres, ações reservadas)"""
    usuario = sessao.get(Usuario, usuario_id)
    posicao = next(p for p in usuario.posicoes if p.acao.codigo == codigo)
    return posicao.quantidade, posicao.quantidade_reservada


def ultimo_preco(sessao, codigo="PAOQ3"):
    return sessao.scalar(select(Acao.ultimo_preco).where(Acao.codigo == codigo))


# Receber ordens e reservar


def test_ordem_sem_contraparte_fica_aberta_no_livro(sessao, investidor):
    ana = investidor("Ana")

    ordem, negocios = comprar(sessao, ana, 10, 1200)

    assert negocios == []
    assert ordem.status == "aberta"
    assert ordem.quantidade_restante == 10


def test_compra_reserva_o_dinheiro(sessao, investidor):
    ana = investidor("Ana")

    comprar(sessao, ana, 10, 1200)

    assert dinheiro(sessao, ana) == (SALDO_INICIAL - 12_000, 12_000)


def test_venda_reserva_as_acoes(sessao, investidor):
    bruno = investidor("Bruno")

    vender(sessao, bruno, 6, 1300)

    assert acoes(sessao, bruno) == (94, 6)


def test_compra_sem_saldo_e_recusada_e_nada_muda(sessao, investidor):
    ana = investidor("Ana")

    with pytest.raises(motor.OperacaoRecusada, match="Saldo insuficiente"):
        comprar(sessao, ana, 1000, 1250)  # R$ 12.500, e ela tem R$ 10.000

    assert dinheiro(sessao, ana) == (SALDO_INICIAL, 0)
    assert sessao.scalar(select(func.count()).select_from(Ordem)) == 0


def test_venda_sem_acoes_suficientes_e_recusada(sessao, investidor):
    bruno = investidor("Bruno")

    with pytest.raises(motor.OperacaoRecusada, match="Ações insuficientes"):
        vender(sessao, bruno, 101, 1250)

    assert acoes(sessao, bruno) == (100, 0)


def test_investidor_ou_acao_que_nao_existe(sessao, investidor):
    ana = investidor("Ana")

    with pytest.raises(motor.NaoEncontrado, match="Investidor"):
        comprar(sessao, 999, 1, 1250)
    with pytest.raises(motor.NaoEncontrado, match="XPTO3"):
        comprar(sessao, ana, 1, 1250, codigo="XPTO3")


# Casamento e prioridade


def test_compra_e_venda_no_mesmo_preco_geram_um_negocio(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 10, 1250)

    ordem, negocios = comprar(sessao, ana, 10, 1250)

    assert [(n.quantidade, n.preco) for n in negocios] == [(10, 1250)]
    assert ordem.status == "executada"


def test_venda_mais_barata_e_atendida_primeiro(sessao, investidor):
    ana, bruno, carla = investidor("Ana"), investidor("Bruno"), investidor("Carla")
    vender(sessao, bruno, 5, 1300)
    barata, _ = vender(sessao, carla, 5, 1250)

    _, negocios = comprar(sessao, ana, 5, 1300)

    assert [n.ordem_venda_id for n in negocios] == [barata.id]


def test_compra_mais_cara_e_atendida_primeiro(sessao, investidor):
    ana, bruno, carla = investidor("Ana"), investidor("Bruno"), investidor("Carla")
    comprar(sessao, ana, 5, 1200)
    cara, _ = comprar(sessao, bruno, 5, 1250)

    _, negocios = vender(sessao, carla, 5, 1200)

    assert [n.ordem_compra_id for n in negocios] == [cara.id]


def test_no_mesmo_preco_a_ordem_mais_antiga_vem_primeiro(sessao, investidor):
    ana, bruno, carla = investidor("Ana"), investidor("Bruno"), investidor("Carla")
    primeira, _ = vender(sessao, bruno, 5, 1250)
    vender(sessao, carla, 5, 1250)

    _, negocios = comprar(sessao, ana, 5, 1250)

    assert [n.ordem_venda_id for n in negocios] == [primeira.id]


def test_negocio_sai_pelo_preco_de_quem_estava_no_livro(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    comprar(sessao, ana, 5, 1250)

    _, negocios = vender(sessao, bruno, 5, 1100)

    # O Bruno aceitava R$ 11,00, mas recebe os R$ 12,50 que a Ana oferecia.
    assert [n.preco for n in negocios] == [1250]
    assert dinheiro(sessao, bruno) == (SALDO_INICIAL + 5 * 1250, 0)


# Execução parcial


def test_ordem_de_10_atendida_por_6_e_4_fica_executada(sessao, investidor):
    ana, bruno, carla = investidor("Ana"), investidor("Bruno"), investidor("Carla")
    seis, _ = vender(sessao, bruno, 6, 1190)
    quatro, _ = vender(sessao, carla, 4, 1200)

    ordem, negocios = comprar(sessao, ana, 10, 1250)

    assert [(n.ordem_venda_id, n.quantidade) for n in negocios] == [
        (seis.id, 6),
        (quatro.id, 4),
    ]
    assert ordem.status == "executada"
    assert ordem.quantidade_restante == 0


def test_o_que_sobra_fica_no_livro_como_parcial(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 6, 1190)

    ordem, _ = comprar(sessao, ana, 10, 1200)

    assert ordem.status == "parcial"
    assert ordem.quantidade_restante == 4
    # Os 4 que faltam continuam com o dinheiro reservado: 4 x R$ 12,00.
    assert dinheiro(sessao, ana)[1] == 4 * 1200


def test_ordem_do_livro_atendida_em_parte_fica_parcial(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    venda, _ = vender(sessao, bruno, 10, 1250)

    comprar(sessao, ana, 3, 1250)

    assert venda.status == "parcial"
    assert venda.quantidade_restante == 7
    assert acoes(sessao, bruno) == (90, 7)


# Liquidação


def test_liquidacao_troca_dinheiro_e_acoes(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 10, 1250)

    comprar(sessao, ana, 10, 1250)

    assert dinheiro(sessao, ana) == (SALDO_INICIAL - 12_500, 0)
    assert dinheiro(sessao, bruno) == (SALDO_INICIAL + 12_500, 0)
    assert acoes(sessao, ana) == (110, 0)
    assert acoes(sessao, bruno) == (90, 0)


def test_comprador_recebe_de_volta_a_diferenca_para_o_limite(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 10, 1190)

    comprar(sessao, ana, 10, 1250)

    # Reservou R$ 125,00, pagou R$ 119,00 e os R$ 6,00 de diferença voltaram.
    assert dinheiro(sessao, ana) == (SALDO_INICIAL - 11_900, 0)


def test_negocio_atualiza_o_ultimo_preco(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 5, 1300)

    comprar(sessao, ana, 5, 1300)

    assert ultimo_preco(sessao) == 1300


def test_exemplo_completo_da_documentacao(sessao, investidor):
    """A seção 7 de docs/como-funciona-a-bolsa.md, com os mesmos números."""
    ana, bruno, carla, davi, eva, fabio, gabi = (
        investidor(nome)
        for nome in ("Ana", "Bruno", "Carla", "Davi", "Eva", "Fábio", "Gabi")
    )
    v2, _ = vender(sessao, carla, 4, 1200)
    v1, _ = vender(sessao, bruno, 6, 1190)
    v3, _ = vender(sessao, davi, 5, 1200)
    v4, _ = vender(sessao, eva, 10, 1280)
    comprar(sessao, fabio, 8, 1150)
    comprar(sessao, gabi, 5, 1120)

    ordem, negocios = comprar(sessao, ana, 10, 1250)

    assert [(n.ordem_venda_id, n.quantidade, n.preco) for n in negocios] == [
        (v1.id, 6, 1190),
        (v2.id, 4, 1200),
    ]
    assert ordem.status == "executada"
    # Pagou R$ 119,40, e os R$ 5,60 que sobraram da reserva voltaram.
    assert dinheiro(sessao, ana) == (SALDO_INICIAL - 11_940, 0)
    assert dinheiro(sessao, bruno) == (SALDO_INICIAL + 7_140, 0)
    assert dinheiro(sessao, carla) == (SALDO_INICIAL + 4_800, 0)
    assert ultimo_preco(sessao) == 1200
    for ordem_que_ficou, restante in ((v3, 5), (v4, 10)):
        assert ordem_que_ficou.status == "aberta"
        assert ordem_que_ficou.quantidade_restante == restante


# Cancelamento


def test_cancelar_compra_devolve_o_dinheiro(sessao, investidor):
    ana = investidor("Ana")
    ordem, _ = comprar(sessao, ana, 10, 1200)

    cancelada = motor.cancelar_ordem(sessao, ordem.id)

    assert cancelada.status == "cancelada"
    assert dinheiro(sessao, ana) == (SALDO_INICIAL, 0)


def test_cancelar_venda_devolve_as_acoes(sessao, investidor):
    bruno = investidor("Bruno")
    ordem, _ = vender(sessao, bruno, 6, 1300)

    motor.cancelar_ordem(sessao, ordem.id)

    assert acoes(sessao, bruno) == (100, 0)


def test_cancelar_ordem_parcial_devolve_so_o_que_falta(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 6, 1190)
    ordem, _ = comprar(sessao, ana, 10, 1200)  # 6 negociadas, 4 no livro

    cancelada = motor.cancelar_ordem(sessao, ordem.id)

    assert cancelada.quantidade_restante == 4  # guarda quanto foi cancelado
    assert dinheiro(sessao, ana) == (SALDO_INICIAL - 6 * 1190, 0)


def test_nao_da_para_cancelar_ordem_executada_ou_ja_cancelada(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, bruno, 5, 1250)
    executada, _ = comprar(sessao, ana, 5, 1250)
    aberta, _ = comprar(sessao, ana, 5, 1200)
    motor.cancelar_ordem(sessao, aberta.id)

    with pytest.raises(motor.OperacaoRecusada, match="executada"):
        motor.cancelar_ordem(sessao, executada.id)
    with pytest.raises(motor.OperacaoRecusada, match="cancelada"):
        motor.cancelar_ordem(sessao, aberta.id)
    with pytest.raises(motor.NaoEncontrado):
        motor.cancelar_ordem(sessao, 999)


# Autonegociação


def test_ordem_que_casaria_com_outra_do_mesmo_investidor_e_recusada(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    propria, _ = vender(sessao, ana, 5, 1200)
    do_bruno, _ = vender(sessao, bruno, 6, 1190)

    # Depois das 6 do Bruno, a compra chegaria na venda da própria Ana.
    with pytest.raises(motor.OperacaoRecusada, match=f"sua ordem {propria.id}"):
        comprar(sessao, ana, 10, 1250)

    # Nada mudou: nem reserva, nem negócio com o Bruno.
    assert do_bruno.quantidade_restante == 6
    assert dinheiro(sessao, ana) == (SALDO_INICIAL, 0)


def test_autonegociacao_nao_impede_se_os_outros_atendem_antes(sessao, investidor):
    ana, bruno = investidor("Ana"), investidor("Bruno")
    vender(sessao, ana, 5, 1200)
    vender(sessao, bruno, 6, 1190)

    ordem, negocios = comprar(sessao, ana, 6, 1250)

    assert ordem.status == "executada"
    assert len(negocios) == 1
