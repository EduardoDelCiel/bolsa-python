"""Cadastro das empresas da bolsa.

O servidor já faz isso ao iniciar. Para rodar sozinho: python -m app.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos import Acao

# código, nome e preço inicial em centavos (a mesma lista do README)
EMPRESAS = [
    ("PAOQ3", "Padaria Quântica S.A.", 1250),
    ("CAFE4", "Café Infinito S.A.", 830),
    ("DRAG3", "Dragões Logística S.A.", 4210),
    ("MEME11", "Memes & Cia S.A.", 199),
    ("ROBO3", "Robôs do Bairro S.A.", 2675),
    ("CAPI3", "Capivara Turismo S.A.", 1540),
    ("FOGU3", "Foguete de Garagem S.A.", 6490),
    ("COFR4", "Banco Cofrinho S.A.", 999),
]


def cadastrar_empresas(sessao: Session) -> int:
    """Insere as empresas que ainda não estão no banco e devolve quantas entraram.

    Empresa que já existe não é alterada, então o último preço negociado não volta
    para o preço inicial.
    """
    existentes = set(sessao.scalars(select(Acao.codigo)))
    novas = [
        Acao(codigo=codigo, nome=nome, ultimo_preco=preco)
        for codigo, nome, preco in EMPRESAS
        if codigo not in existentes
    ]
    sessao.add_all(novas)
    sessao.commit()
    return len(novas)


if __name__ == "__main__":
    from app.banco import SessaoLocal, criar_tabelas

    criar_tabelas()
    with SessaoLocal() as sessao:
        print(f"Empresas novas cadastradas: {cadastrar_empresas(sessao)}")
