"""Rotas da API. Para rodar: uvicorn app.main:app --reload"""

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import carteira
from app.banco import SessaoLocal, criar_tabelas, obter_sessao
from app.modelos import Acao, Usuario
from app.schemas import AcaoSaida, CarteiraSaida, PosicaoSaida, UsuarioEntrada, em_reais
from app.seed import cadastrar_empresas


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    # Quando o servidor sobe: cria as tabelas que faltam e cadastra as empresas.
    criar_tabelas()
    with SessaoLocal() as sessao:
        cadastrar_empresas(sessao)
    yield


app = FastAPI(
    title="Bolsa Fictícia",
    description="Simulador de bolsa com empresas inventadas. Valores em reais.",
    lifespan=ciclo_de_vida,
)

Sessao = Annotated[Session, Depends(obter_sessao)]


@app.get("/")
def inicio():
    return {"mensagem": "Bem-vindo à Bolsa Fictícia! A documentação está em /docs."}


@app.get("/acoes")
def listar_acoes(sessao: Sessao) -> list[AcaoSaida]:
    """Lista as empresas da bolsa com o último preço negociado."""
    acoes = sessao.scalars(select(Acao).order_by(Acao.id))
    return [
        AcaoSaida(
            codigo=acao.codigo,
            nome=acao.nome,
            ultimo_preco=em_reais(acao.ultimo_preco),
        )
        for acao in acoes
    ]


@app.post("/usuarios", status_code=201)
def cadastrar_usuario(dados: UsuarioEntrada, sessao: Sessao) -> CarteiraSaida:
    """Cria um investidor com R$ 10.000 e 100 ações de cada empresa.

    Devolve a carteira do investidor novo.
    """
    usuario = carteira.cadastrar_investidor(sessao, dados.nome, dados.eh_bot)
    return montar_carteira(usuario)


@app.get(
    "/usuarios/{usuario_id}",
    responses={404: {"description": "Investidor não encontrado"}},
)
def ver_carteira(usuario_id: int, sessao: Sessao) -> CarteiraSaida:
    """Mostra o dinheiro, as ações e o patrimônio do investidor."""
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Investidor não encontrado")
    return montar_carteira(usuario)


def montar_carteira(usuario: Usuario) -> CarteiraSaida:
    # Uma posição zerada continua no banco, mas não aparece na carteira.
    acoes = [
        PosicaoSaida(
            codigo=posicao.acao.codigo,
            nome=posicao.acao.nome,
            quantidade=posicao.quantidade,
            quantidade_reservada=posicao.quantidade_reservada,
            ultimo_preco=em_reais(posicao.acao.ultimo_preco),
            valor=em_reais(carteira.valor_da_posicao(posicao)),
        )
        for posicao in usuario.posicoes
        if posicao.quantidade + posicao.quantidade_reservada > 0
    ]
    return CarteiraSaida(
        id=usuario.id,
        nome=usuario.nome,
        eh_bot=usuario.eh_bot,
        saldo=em_reais(usuario.saldo),
        saldo_reservado=em_reais(usuario.saldo_reservado),
        acoes=acoes,
        valor_em_acoes=em_reais(carteira.valor_em_acoes(usuario)),
        patrimonio=em_reais(carteira.patrimonio(usuario)),
    )
