"""Testes das rotas, de ponta a ponta, com o TestClient do FastAPI.

Aqui os valores são em reais, como na API.
"""

import pytest


def cadastrar(cliente, nome):
    return cliente.post("/usuarios", json={"nome": nome}).json()["id"]


def enviar(cliente, usuario_id, lado, quantidade, preco, codigo="PAOQ3"):
    ordem = {
        "usuario_id": usuario_id,
        "codigo": codigo,
        "lado": lado,
        "quantidade": quantidade,
        "preco": preco,
    }
    return cliente.post("/ordens", json=ordem)


def carteira(cliente, usuario_id):
    return cliente.get(f"/usuarios/{usuario_id}").json()


def montar_livro_do_exemplo(cliente):
    """O livro da PAOQ3 do exemplo de docs/como-funciona-a-bolsa.md."""
    nomes = ("Ana", "Bruno", "Carla", "Davi", "Eva", "Fábio", "Gabi")
    ids = {nome: cadastrar(cliente, nome) for nome in nomes}
    enviar(cliente, ids["Carla"], "venda", 4, 12.00)
    enviar(cliente, ids["Bruno"], "venda", 6, 11.90)
    enviar(cliente, ids["Davi"], "venda", 5, 12.00)
    enviar(cliente, ids["Eva"], "venda", 10, 12.80)
    enviar(cliente, ids["Fábio"], "compra", 8, 11.50)
    enviar(cliente, ids["Gabi"], "compra", 5, 11.20)
    return ids


# Empresas e investidores


def test_pagina_inicial(cliente):
    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert "Bolsa Fictícia" in resposta.json()["mensagem"]


def test_lista_as_8_empresas(cliente):
    acoes = cliente.get("/acoes").json()

    assert len(acoes) == 8
    assert acoes[0] == {
        "codigo": "PAOQ3",
        "nome": "Padaria Quântica S.A.",
        "ultimo_preco": 12.5,
    }


def test_cadastro_cria_investidor_com_dinheiro_e_acoes(cliente):
    resposta = cliente.post("/usuarios", json={"nome": "Ana"})

    assert resposta.status_code == 201
    nova = resposta.json()
    assert (nova["saldo"], nova["saldo_reservado"]) == (10000.0, 0.0)
    assert [acao["quantidade"] for acao in nova["acoes"]] == [100] * 8
    assert nova["patrimonio"] == 28193.0
    assert carteira(cliente, nova["id"]) == nova


@pytest.mark.parametrize(
    "corpo", [{}, {"nome": ""}, {"nome": "   "}, {"nome": "x" * 51}]
)
def test_cadastro_com_nome_invalido_da_422(cliente, corpo):
    assert cliente.post("/usuarios", json=corpo).status_code == 422


def test_carteira_de_quem_nao_existe_da_404(cliente):
    assert cliente.get("/usuarios/999").status_code == 404
    assert cliente.get("/usuarios/999/ordens").status_code == 404


def test_id_grande_demais_para_o_banco_da_422(cliente):
    # Antes, um número desses chegava ao SQLite e a API respondia 500.
    grande = 2**70
    assert cliente.get(f"/usuarios/{grande}").status_code == 422
    assert cliente.get(f"/usuarios/{grande}/ordens").status_code == 422
    assert cliente.delete(f"/ordens/{grande}").status_code == 422
    assert enviar(cliente, grande, "compra", 1, 12.50).status_code == 422


# Ordens


def test_ordem_que_casa_devolve_o_negocio_e_atualiza_as_carteiras(cliente):
    ana, bruno = cadastrar(cliente, "Ana"), cadastrar(cliente, "Bruno")

    venda = enviar(cliente, bruno, "venda", 10, 12.00)
    compra = enviar(cliente, ana, "compra", 10, 12.50)

    assert venda.status_code == 201
    assert venda.json()["status"] == "aberta"
    assert compra.status_code == 201
    assert compra.json()["status"] == "executada"
    # Os horários são UTC e saem com o "Z" no fim.
    assert compra.json()["criada_em"].endswith("Z")
    negocios = compra.json()["negocios"]
    assert negocios[0]["executado_em"].endswith("Z")
    assert [(n["preco"], n["quantidade"]) for n in negocios] == [(12.0, 10)]
    assert carteira(cliente, ana)["saldo"] == 9880.0
    assert carteira(cliente, bruno)["saldo"] == 10120.0


def test_ordem_sem_saldo_da_400_com_os_valores(cliente):
    ana = cadastrar(cliente, "Ana")

    resposta = enviar(cliente, ana, "compra", 1000, 12.50)

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == (
        "Saldo insuficiente: a compra precisa de R$ 12.500,00 "
        "e o saldo livre é R$ 10.000,00"
    )


def test_ordem_de_investidor_ou_acao_que_nao_existe_da_404(cliente):
    ana = cadastrar(cliente, "Ana")

    assert enviar(cliente, 999, "compra", 1, 12.50).status_code == 404
    assert enviar(cliente, ana, "compra", 1, 12.50, codigo="XPTO3").status_code == 404


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("quantidade", 0),
        ("quantidade", -1),
        ("quantidade", 1.5),
        ("preco", 0),
        ("preco", 1.999),
        ("preco", 1_000_000.01),
        ("lado", "troca"),
    ],
)
def test_ordem_com_dados_invalidos_da_422(cliente, campo, valor):
    ordem = {
        "usuario_id": cadastrar(cliente, "Ana"),
        "codigo": "PAOQ3",
        "lado": "compra",
        "quantidade": 1,
        "preco": 12.50,
    }
    ordem[campo] = valor

    assert cliente.post("/ordens", json=ordem).status_code == 422


def test_preco_com_centavos_nao_perde_precisao(cliente):
    ana = cadastrar(cliente, "Ana")

    enviar(cliente, ana, "compra", 1, 0.29, codigo="MEME11")

    # Com float, 0,29 viraria 28 centavos.
    assert carteira(cliente, ana)["saldo_reservado"] == 0.29


def test_codigo_da_acao_aceita_minusculas(cliente):
    ana = cadastrar(cliente, "Ana")

    resposta = enviar(cliente, ana, "venda", 1, 13.00, codigo=" paoq3")

    assert resposta.status_code == 201
    assert resposta.json()["codigo"] == "PAOQ3"
    assert cliente.get("/acoes/paoq3/livro").json()["codigo"] == "PAOQ3"


def test_cancelar_ordem(cliente):
    ana = cadastrar(cliente, "Ana")
    ordem = enviar(cliente, ana, "compra", 10, 12.00).json()
    assert [o["id"] for o in cliente.get(f"/usuarios/{ana}/ordens").json()] == [
        ordem["id"]
    ]

    resposta = cliente.delete(f"/ordens/{ordem['id']}")

    assert resposta.status_code == 200
    assert resposta.json()["status"] == "cancelada"
    assert carteira(cliente, ana)["saldo"] == 10000.0
    assert cliente.get(f"/usuarios/{ana}/ordens").json() == []
    assert cliente.delete(f"/ordens/{ordem['id']}").status_code == 400
    assert cliente.delete("/ordens/999").status_code == 404


def test_ordem_que_casaria_com_outra_do_mesmo_investidor_da_400(cliente):
    ana = cadastrar(cliente, "Ana")
    enviar(cliente, ana, "venda", 5, 12.00)

    resposta = enviar(cliente, ana, "compra", 5, 12.50)

    assert resposta.status_code == 400
    assert "Cancele essa ordem" in resposta.json()["detail"]


# Consultas de mercado


def test_livro_de_ofertas_soma_as_quantidades_por_preco(cliente):
    montar_livro_do_exemplo(cliente)

    resposta = cliente.get("/acoes/PAOQ3/livro")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "codigo": "PAOQ3",
        "ultimo_preco": 12.5,
        "compras": [
            {"preco": 11.5, "quantidade": 8, "ordens": 1},
            {"preco": 11.2, "quantidade": 5, "ordens": 1},
        ],
        "vendas": [
            {"preco": 11.9, "quantidade": 6, "ordens": 1},
            {"preco": 12.0, "quantidade": 9, "ordens": 2},
            {"preco": 12.8, "quantidade": 10, "ordens": 1},
        ],
    }


def test_livro_de_acao_que_nao_existe_da_404(cliente):
    resposta = cliente.get("/acoes/XPTO3/livro")

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == "Ação XPTO3 não encontrada"


def test_historico_do_mais_recente_ao_mais_antigo(cliente):
    ids = montar_livro_do_exemplo(cliente)
    compra = enviar(cliente, ids["Ana"], "compra", 10, 12.50).json()

    historico = cliente.get("/acoes/PAOQ3/negocios").json()

    ids_na_ordem_em_que_sairam = [n["id"] for n in compra["negocios"]]
    assert [n["id"] for n in historico] == ids_na_ordem_em_que_sairam[::-1]
    assert [(n["preco"], n["quantidade"]) for n in historico] == [(12.0, 4), (11.9, 6)]
    assert len(cliente.get("/acoes/PAOQ3/negocios?limite=1").json()) == 1


@pytest.mark.parametrize("limite", ["0", "101", "abc"])
def test_historico_com_limite_invalido_da_422(cliente, limite):
    assert cliente.get(f"/acoes/PAOQ3/negocios?limite={limite}").status_code == 422


def test_ranking_do_exemplo_completo(cliente):
    ids = montar_livro_do_exemplo(cliente)
    enviar(cliente, ids["Ana"], "compra", 10, 12.50)

    ranking = cliente.get("/ranking").json()

    # A Ana comprou abaixo do novo preço e o Bruno vendeu abaixo dele.
    # Quem empata divide a colocação.
    assert [(r["colocacao"], r["nome"], r["patrimonio"]) for r in ranking] == [
        (1, "Ana", 28143.6),
        (2, "Carla", 28143.0),
        (2, "Davi", 28143.0),
        (2, "Eva", 28143.0),
        (2, "Fábio", 28143.0),
        (2, "Gabi", 28143.0),
        (7, "Bruno", 28142.4),
    ]
    for linha in ranking:
        assert linha["patrimonio"] == carteira(cliente, linha["id"])["patrimonio"]


def test_ranking_muda_quando_os_precos_mudam(cliente):
    xavier, yara, zeca = (cadastrar(cliente, n) for n in ("Xavier", "Yara", "Zeca"))

    def colocacoes():
        return {r["id"]: r["colocacao"] for r in cliente.get("/ranking").json()}

    # Negócio pelo preço atual: ninguém ganha nem perde, os três empatam.
    enviar(cliente, xavier, "venda", 50, 1.99, codigo="MEME11")
    enviar(cliente, yara, "compra", 50, 1.99, codigo="MEME11")
    assert colocacoes() == {xavier: 1, yara: 1, zeca: 1}

    # A MEME11 sobe para R$ 3,00: a Yara, com 151, passa à frente,
    # e o Xavier, que ficou com 50, cai para o fim.
    enviar(cliente, zeca, "venda", 1, 3.00, codigo="MEME11")
    enviar(cliente, yara, "compra", 1, 3.00, codigo="MEME11")
    assert colocacoes() == {yara: 1, zeca: 2, xavier: 3}
