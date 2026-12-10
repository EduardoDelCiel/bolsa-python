"""Testes dos robôs e da simulação.

Os robôs falam com o TestClient no lugar do servidor: as chamadas passam pela API
de verdade, com o banco temporário dos testes. Os preços são em centavos.
"""

import random
import socket

import pytest

from bots import simulacao
from bots.api import Api, centavos
from bots.robos import (
    Aleatorio,
    CacadorDePechinchas,
    FormadorDeMercado,
    SeguidorDeTendencia,
)

CODIGOS = ["PAOQ3", "CAFE4", "DRAG3", "MEME11", "ROBO3", "CAPI3", "FOGU3", "COFR4"]

# Dez negócios da PAOQ3: nove a R$ 12,50 e o último bem acima ou bem abaixo.
SUBIDA = [1250] * 9 + [1290]
QUEDA = [1250] * 9 + [1210]


@pytest.fixture
def api(cliente):
    return Api(cliente)


def cadastrar(cliente, nome):
    return cliente.post("/usuarios", json={"nome": nome}).json()["id"]


def negociar(api, cliente, precos, codigo="PAOQ3"):
    """Dois investidores fecham um negócio de 1 ação em cada preço da lista."""
    vendedor = cadastrar(cliente, "Vendedor")
    comprador = cadastrar(cliente, "Comprador")
    for preco in precos:
        api.enviar_ordem(vendedor, codigo, "venda", 1, preco)
        ordem = api.enviar_ordem(comprador, codigo, "compra", 1, preco)
        assert len(ordem["negocios"]) == 1


def ofertas_do_topo(cliente, codigo):
    """(melhor compra, melhor venda) do livro, em centavos."""
    livro = cliente.get(f"/acoes/{codigo}/livro").json()
    return centavos(livro["compras"][0]["preco"]), centavos(livro["vendas"][0]["preco"])


# Todos os robôs


def test_robo_cria_o_proprio_investidor(api):
    robo = Aleatorio(api, "Aleatório 1", random.Random(1))

    carteira = api.carteira(robo.id)
    assert carteira["nome"] == "Aleatório 1"
    assert carteira["eh_bot"] is True
    assert carteira["saldo"] == 10_000
    assert robo.codigos == CODIGOS


# Robô aleatório


def test_aleatorio_manda_uma_ordem_por_rodada_perto_do_ultimo_preco(api):
    robo = Aleatorio(api, "Aleatório 1", random.Random(1))
    precos = api.ultimos_precos()

    for _ in range(30):
        [ordem] = robo.jogar()
        ultimo = precos[ordem["codigo"]]
        # Até 3% acima ou abaixo, com 1 centavo de folga pelo arredondamento.
        assert ultimo * 0.97 - 1 <= centavos(ordem["preco"]) <= ultimo * 1.03 + 1
        assert 1 <= ordem["quantidade"] <= 10

    # Antes de uma ordem nova, a antiga da mesma ação é cancelada: nunca há duas
    # ordens dele na mesma ação, e nenhuma foi recusada por autonegociação.
    codigos = [ordem["codigo"] for ordem in api.ordens_no_livro(robo.id)]
    assert len(codigos) == len(set(codigos))
    assert api.ordens_recusadas == 0


def test_robos_aleatorios_negociam_e_os_precos_mudam(api):
    sorteio = random.Random(1)
    robos = [Aleatorio(api, f"Aleatório {numero}", sorteio) for numero in range(1, 5)]
    precos_iniciais = api.ultimos_precos()

    for _ in range(10):
        for robo in robos:
            robo.jogar()

    assert api.negocios > 0
    assert api.ultimos_precos() != precos_iniciais


# Formador de mercado


def test_formador_deixa_compra_e_venda_em_todas_as_acoes(api, cliente):
    formador = FormadorDeMercado(api, "Formador de mercado 1", random.Random(1))

    ordens = formador.jogar()

    assert len(ordens) == 16
    # PAOQ3 a R$ 12,50: compra 1% abaixo e venda 1% acima.
    assert ofertas_do_topo(cliente, "PAOQ3") == (1237, 1263)
    # MEME11 a R$ 1,99: mesmo com preço baixo, a compra fica abaixo e a venda acima.
    assert ofertas_do_topo(cliente, "MEME11") == (197, 201)
    for codigo, ultimo in api.ultimos_precos().items():
        compra, venda = ofertas_do_topo(cliente, codigo)
        assert compra < ultimo < venda


def test_formador_so_refaz_as_ofertas_da_acao_em_que_negociou(api, cliente):
    formador = FormadorDeMercado(api, "Formador de mercado 1", random.Random(1))
    formador.jogar()
    # Sem negócios, as ofertas ficam como estão.
    assert formador.jogar() == []

    # Ana compra 5 PAOQ3 do formador a R$ 12,63, e o último preço vai para lá.
    api.enviar_ordem(cadastrar(cliente, "Ana"), "PAOQ3", "compra", 5, 1263)
    ordens = formador.jogar()

    refeitas = [(o["codigo"], o["lado"], centavos(o["preco"])) for o in ordens]
    assert refeitas == [("PAOQ3", "compra", 1250), ("PAOQ3", "venda", 1276)]
    assert ofertas_do_topo(cliente, "PAOQ3") == (1250, 1276)


def test_formador_sem_acoes_deixa_so_a_compra_e_nao_refaz_a_toa(api, cliente):
    formador = FormadorDeMercado(api, "Formador de mercado 1", random.Random(1))
    # Antes de jogar, o formador vende as 100 PAOQ3 dele para a Ana.
    ana = cadastrar(cliente, "Ana")
    api.enviar_ordem(ana, "PAOQ3", "compra", 100, 1250)
    api.enviar_ordem(formador.id, "PAOQ3", "venda", 100, 1250)

    ordens = formador.jogar()

    lados = [o["lado"] for o in ordens if o["codigo"] == "PAOQ3"]
    assert lados == ["compra"]
    assert len(ordens) == 15
    # A compra sozinha continua no livro: ele não cancela e manda de novo.
    assert formador.jogar() == []


def test_com_formador_o_livro_sempre_tem_ofertas_dos_dois_lados(api, cliente):
    sorteio = random.Random(1)
    robos = [FormadorDeMercado(api, "Formador de mercado 1", sorteio)]
    robos += [Aleatorio(api, f"Aleatório {numero}", sorteio) for numero in range(1, 5)]

    for _ in range(10):
        for robo in robos:
            robo.jogar()
        for codigo in CODIGOS:
            livro = cliente.get(f"/acoes/{codigo}/livro").json()
            assert livro["compras"] and livro["vendas"]

    assert api.negocios > 0


# Seguidor de tendência e caçador de pechinchas


@pytest.mark.parametrize(
    ("precos", "lado", "preco"),
    [(SUBIDA, "compra", 1316), (QUEDA, "venda", 1186)],
)
def test_seguidor_de_tendencia_vai_na_direcao_do_preco(
    api, cliente, precos, lado, preco
):
    negociar(api, cliente, precos)
    seguidor = SeguidorDeTendencia(api, "Seguidor de tendência 1", random.Random(1))

    [ordem] = seguidor.jogar()

    # Ele quer o negócio na hora: aceita até 2% acima (ou abaixo) do último preço.
    assert (ordem["codigo"], ordem["lado"]) == ("PAOQ3", lado)
    assert centavos(ordem["preco"]) == preco


@pytest.mark.parametrize(("precos", "lado"), [(SUBIDA, "venda"), (QUEDA, "compra")])
def test_cacador_de_pechinchas_vai_contra_a_direcao_do_preco(
    api, cliente, precos, lado
):
    negociar(api, cliente, precos)
    cacador = CacadorDePechinchas(api, "Caçador de pechinchas 1", random.Random(1))

    [ordem] = cacador.jogar()

    assert (ordem["codigo"], ordem["lado"]) == ("PAOQ3", lado)


def test_variacao_pequena_move_o_seguidor_mas_nao_o_cacador(api, cliente):
    # O último negócio fica só 0,4% acima da média: não é pechincha.
    negociar(api, cliente, [1250] * 9 + [1255])
    seguidor = SeguidorDeTendencia(api, "Seguidor de tendência 1", random.Random(1))
    cacador = CacadorDePechinchas(api, "Caçador de pechinchas 1", random.Random(1))

    assert [ordem["lado"] for ordem in seguidor.jogar()] == ["compra"]
    assert cacador.jogar() == []


@pytest.mark.parametrize(
    "precos",
    [[1250] * 9, [1250] * 10],
    ids=["menos de 10 negocios", "preco parado"],
)
def test_sem_sinal_seguidor_e_cacador_nao_negociam(api, cliente, precos):
    negociar(api, cliente, precos)

    for classe in (SeguidorDeTendencia, CacadorDePechinchas):
        robo = classe(api, f"{classe.estrategia.capitalize()} 1", random.Random(1))
        assert robo.jogar() == []


# Simulação


def test_simulacao_termina_mostrando_quem_ganhou(api, cliente, capsys):
    ana = cadastrar(cliente, "Ana")  # cadastrada antes: fica fora do ranking dela
    quantidades = {
        Aleatorio: 3,
        FormadorDeMercado: 1,
        SeguidorDeTendencia: 1,
        CacadorDePechinchas: 1,
    }

    ranking = simulacao.simular(api, 10, quantidades, random.Random(1))

    saida = capsys.readouterr().out
    assert "Rodada 10 de 10" in saida
    assert f"Quem ganhou: {ranking[0].robo.nome}, com " in saida
    assert "Resultado médio por estratégia:" in saida
    assert sorted(linha.robo.nome for linha in ranking) == [
        "Aleatório 1",
        "Aleatório 2",
        "Aleatório 3",
        "Caçador de pechinchas 1",
        "Formador de mercado 1",
        "Seguidor de tendência 1",
    ]
    assert ana not in [linha.robo.id for linha in ranking]
    patrimonios = [linha.patrimonio for linha in ranking]
    assert patrimonios == sorted(patrimonios, reverse=True)
    assert ranking[0].colocacao == 1
    assert api.negocios > 0

    # No fim, nenhuma ordem dos robôs fica no livro, e o dinheiro e as ações dos
    # robôs só trocaram de mão.
    carteiras = [api.carteira(linha.robo.id) for linha in ranking]
    assert all(api.ordens_no_livro(linha.robo.id) == [] for linha in ranking)
    assert sum(centavos(carteira["saldo"]) for carteira in carteiras) == 6 * 1_000_000
    for codigo in CODIGOS:
        acoes = sum(
            posicao["quantidade"]
            for carteira in carteiras
            for posicao in carteira["acoes"]
            if posicao["codigo"] == codigo
        )
        assert acoes == 6 * 100


def test_simulacao_com_empate_divide_o_primeiro_lugar(api, capsys):
    # Dois formadores sozinhos oferecem os mesmos preços e nunca negociam.
    ranking = simulacao.simular(api, 2, {FormadorDeMercado: 2}, random.Random(1))

    assert [linha.colocacao for linha in ranking] == [1, 1]
    saida = capsys.readouterr().out
    assert (
        "Empate no primeiro lugar: Formador de mercado 1 e Formador de mercado 2, "
        "com R$ 28.193,00 cada (+R$ 0,00)." in saida
    )


def test_valores_no_formato_brasileiro():
    assert simulacao.dinheiro(2_819_300) == "R$ 28.193,00"
    assert simulacao.dinheiro(123_456_789) == "R$ 1.234.567,89"
    assert simulacao.dinheiro(5) == "R$ 0,05"
    assert simulacao.dinheiro(-5_000) == "-R$ 50,00"
    assert simulacao.com_sinal(31_930) == "+R$ 319,30"
    assert simulacao.com_sinal(-5_000) == "-R$ 50,00"
    assert simulacao.porcentagem(24_389, 2_819_300) == "+0,87%"


@pytest.mark.parametrize(
    ("argumentos", "mensagem"),
    [
        ("--rodadas 0", "precisa ser 1 ou mais"),
        ("--aleatorios -1", "precisa ser 0 ou mais"),
        ("--rodadas dez", "esperava um número inteiro"),
        ("--pausa -1", "a pausa não pode ser negativa"),
        ("--pausa nan", "a pausa precisa ser um número de segundos"),
        ("--pausa inf", "a pausa precisa ser um número de segundos"),
        (
            "--aleatorios 0 --formadores 0 --seguidores 0 --cacadores 0",
            "pelo menos um robô",
        ),
    ],
)
def test_opcoes_invalidas_param_a_simulacao(argumentos, mensagem, capsys):
    with pytest.raises(SystemExit) as saida:
        simulacao.main(argumentos.split())

    assert saida.value.code == 2
    assert mensagem in capsys.readouterr().err


def test_sem_a_api_rodando_a_simulacao_avisa_e_para(capsys):
    # Uma porta livre, onde não há servidor nenhum.
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        porta = soquete.getsockname()[1]

    codigo = simulacao.main(["--url", f"http://127.0.0.1:{porta}", "--rodadas", "1"])

    assert codigo == 1
    erro = capsys.readouterr().err
    assert "Não foi possível falar com a API" in erro
    assert "uvicorn app.main:app" in erro
