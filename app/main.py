"""Rotas da API. Para rodar: uvicorn app.main:app --reload"""

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import carteira, motor
from app.banco import SessaoLocal, criar_tabelas, obter_sessao
from app.modelos import Acao, Negocio, Ordem, Usuario
from app.schemas import (
    AcaoSaida,
    CarteiraSaida,
    NegocioSaida,
    OrdemEntrada,
    OrdemEnviada,
    OrdemSaida,
    PosicaoSaida,
    UsuarioEntrada,
    em_centavos,
    em_reais,
)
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


# O motor não conhece HTTP: as recusas dele viram 400 e o que não existe, 404.
@app.exception_handler(motor.OperacaoRecusada)
async def tratar_recusa(request: Request, erro: motor.OperacaoRecusada):
    return JSONResponse(status_code=400, content={"detail": str(erro)})


@app.exception_handler(motor.NaoEncontrado)
async def tratar_nao_encontrado(request: Request, erro: motor.NaoEncontrado):
    return JSONResponse(status_code=404, content={"detail": str(erro)})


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


@app.get(
    "/usuarios/{usuario_id}/ordens",
    responses={404: {"description": "Investidor não encontrado"}},
)
def listar_ordens(usuario_id: int, sessao: Sessao) -> list[OrdemSaida]:
    """Lista as ordens do investidor que ainda estão no livro (abertas ou parciais)."""
    if sessao.get(Usuario, usuario_id) is None:
        raise HTTPException(status_code=404, detail="Investidor não encontrado")
    ordens = sessao.scalars(
        select(Ordem)
        .where(Ordem.usuario_id == usuario_id, Ordem.status.in_(motor.NO_LIVRO))
        .order_by(Ordem.id)
    )
    return [OrdemSaida(**dados_da_ordem(ordem)) for ordem in ordens]


@app.post(
    "/ordens",
    status_code=201,
    responses={
        400: {
            "description": "Saldo ou ações insuficientes, ou a ordem casaria "
            "com outra do mesmo investidor"
        },
        404: {"description": "Investidor ou ação não encontrado"},
    },
)
def enviar_ordem(dados: OrdemEntrada, sessao: Sessao) -> OrdemEnviada:
    """Envia uma ordem limitada de compra ou venda.

    A ordem já tenta casar com o livro, e o que sobrar fica esperando.
    A resposta traz os negócios fechados na hora.
    """
    ordem, negocios = motor.enviar_ordem(
        sessao,
        dados.usuario_id,
        dados.codigo,
        dados.lado,
        dados.quantidade,
        em_centavos(dados.preco),
    )
    return OrdemEnviada(
        **dados_da_ordem(ordem),
        negocios=[montar_negocio(negocio) for negocio in negocios],
    )


@app.delete(
    "/ordens/{ordem_id}",
    responses={
        400: {"description": "A ordem já foi executada ou cancelada"},
        404: {"description": "Ordem não encontrada"},
    },
)
def cancelar_ordem(ordem_id: int, sessao: Sessao) -> OrdemSaida:
    """Cancela o que falta da ordem e devolve o dinheiro ou as ações reservados."""
    ordem = motor.cancelar_ordem(sessao, ordem_id)
    return OrdemSaida(**dados_da_ordem(ordem))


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


def dados_da_ordem(ordem: Ordem) -> dict:
    return {
        "id": ordem.id,
        "usuario_id": ordem.usuario_id,
        "codigo": ordem.acao.codigo,
        "lado": ordem.lado,
        "preco": em_reais(ordem.preco),
        "quantidade": ordem.quantidade,
        "quantidade_restante": ordem.quantidade_restante,
        "status": ordem.status,
        "criada_em": ordem.criada_em,
    }


def montar_negocio(negocio: Negocio) -> NegocioSaida:
    return NegocioSaida(
        id=negocio.id,
        ordem_compra_id=negocio.ordem_compra_id,
        ordem_venda_id=negocio.ordem_venda_id,
        preco=em_reais(negocio.preco),
        quantidade=negocio.quantidade,
        executado_em=negocio.executado_em,
    )
