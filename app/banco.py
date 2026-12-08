"""Conexão com o banco de dados."""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.modelos import Base

# Sem a variável DATABASE_URL, o banco é o arquivo bolsa.db na pasta
# onde o servidor foi iniciado.
URL_BANCO = os.getenv("DATABASE_URL", "sqlite:///./bolsa.db")

engine = create_engine(URL_BANCO)
SessaoLocal = sessionmaker(bind=engine)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def ligar_chaves_estrangeiras(conexao, registro):
        # O SQLite só confere as chaves estrangeiras com isso ligado, e é preciso
        # ligar em cada conexão nova.
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


def criar_tabelas():
    """Cria as tabelas que ainda não existem. Tabela que já existe não é alterada."""
    Base.metadata.create_all(engine)


def obter_sessao():
    """Uma sessão por requisição, fechada no final. Usada nas rotas com Depends."""
    with SessaoLocal() as sessao:
        yield sessao
