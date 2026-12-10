"""Preparação dos testes: banco temporário e fixtures.

Os testes nunca usam o bolsa.db. Antes de importar o app, a DATABASE_URL passa a
apontar para um arquivo numa pasta temporária, que é apagada no final.
"""

import os
import shutil
import tempfile
from pathlib import Path

PASTA_DO_BANCO = Path(tempfile.mkdtemp(prefix="bolsa-testes-"))
ARQUIVO_DO_BANCO = (PASTA_DO_BANCO / "teste.db").as_posix()
os.environ["DATABASE_URL"] = f"sqlite:///{ARQUIVO_DO_BANCO}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.banco import SessaoLocal, criar_tabelas, engine  # noqa: E402
from app.carteira import cadastrar_investidor  # noqa: E402
from app.main import app  # noqa: E402
from app.modelos import Base  # noqa: E402
from app.seed import cadastrar_empresas  # noqa: E402


@event.listens_for(engine, "connect")
def banco_rapido_para_testes(conexao, registro):
    # O banco dos testes é jogado fora no final, então não precisa ser à prova de
    # queda de energia. Sem o journal em arquivo e sem esperar o disco a cada
    # commit, os testes rodam bem mais rápido, principalmente no Windows.
    cursor = conexao.cursor()
    cursor.execute("PRAGMA journal_mode = MEMORY")
    cursor.execute("PRAGMA synchronous = OFF")
    cursor.close()


@pytest.fixture
def sessao():
    """Banco zerado, só com as 8 empresas. Cada teste começa assim."""
    # Garantia de que só o banco temporário é apagado.
    assert engine.url.database == ARQUIVO_DO_BANCO
    Base.metadata.drop_all(engine)
    criar_tabelas()
    with SessaoLocal() as sessao:
        cadastrar_empresas(sessao)
        yield sessao


@pytest.fixture
def investidor(sessao):
    """Cadastra investidores direto no banco: investidor("Ana") devolve o id."""

    def cadastrar(nome="Investidor", eh_bot=False):
        return cadastrar_investidor(sessao, nome, eh_bot).id

    return cadastrar


@pytest.fixture
def cliente(sessao):
    """Chama a API sem subir o servidor, usando o mesmo banco temporário."""
    with TestClient(app) as cliente:
        yield cliente


def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    shutil.rmtree(PASTA_DO_BANCO, ignore_errors=True)
