"""As cinco tabelas do banco. Cada campo está explicado em docs/modelo-de-dados.md.

Dinheiro sempre em centavos, como inteiro (R$ 12,50 = 1250).
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("saldo >= 0", name="saldo_nao_negativo"),
        CheckConstraint("saldo_reservado >= 0", name="saldo_reservado_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(50))
    saldo: Mapped[int] = mapped_column(default=0)  # livre
    saldo_reservado: Mapped[int] = mapped_column(default=0)  # em ordens de compra
    eh_bot: Mapped[bool] = mapped_column(default=False)

    # selectin: as posições (e as ações delas) vêm junto com o usuário,
    # em uma consulta a mais, e não em uma consulta por ação.
    posicoes: Mapped[list["Posicao"]] = relationship(
        back_populates="usuario", order_by="Posicao.acao_id", lazy="selectin"
    )


class Acao(Base):
    __tablename__ = "acoes"
    __table_args__ = (
        CheckConstraint("ultimo_preco > 0", name="ultimo_preco_positivo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    nome: Mapped[str] = mapped_column(String(100))
    ultimo_preco: Mapped[int]


class Posicao(Base):
    __tablename__ = "posicoes"
    __table_args__ = (
        UniqueConstraint("usuario_id", "acao_id", name="uma_posicao_por_acao"),
        CheckConstraint("quantidade >= 0", name="quantidade_nao_negativa"),
        CheckConstraint(
            "quantidade_reservada >= 0", name="quantidade_reservada_nao_negativa"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao_id: Mapped[int] = mapped_column(ForeignKey("acoes.id"))
    quantidade: Mapped[int] = mapped_column(default=0)  # livre
    quantidade_reservada: Mapped[int] = mapped_column(default=0)  # em ordens de venda

    usuario: Mapped[Usuario] = relationship(back_populates="posicoes")
    acao: Mapped[Acao] = relationship(lazy="selectin")


class Ordem(Base):
    __tablename__ = "ordens"
    __table_args__ = (
        CheckConstraint("lado IN ('compra', 'venda')", name="lado_valido"),
        CheckConstraint(
            "status IN ('aberta', 'parcial', 'executada', 'cancelada')",
            name="status_valido",
        ),
        CheckConstraint("preco > 0", name="preco_positivo"),
        CheckConstraint("quantidade > 0", name="quantidade_positiva"),
        CheckConstraint(
            "quantidade_restante >= 0 AND quantidade_restante <= quantidade",
            name="restante_entre_zero_e_quantidade",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao_id: Mapped[int] = mapped_column(ForeignKey("acoes.id"))
    lado: Mapped[str] = mapped_column(String(6))
    preco: Mapped[int]  # preço limite
    quantidade: Mapped[int]
    quantidade_restante: Mapped[int]
    status: Mapped[str] = mapped_column(String(10), default="aberta")
    criada_em: Mapped[datetime] = mapped_column(server_default=func.now())

    usuario: Mapped[Usuario] = relationship()
    acao: Mapped[Acao] = relationship(lazy="selectin")


class Negocio(Base):
    __tablename__ = "negocios"
    __table_args__ = (
        CheckConstraint("preco > 0", name="preco_positivo"),
        CheckConstraint("quantidade > 0", name="quantidade_positiva"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    acao_id: Mapped[int] = mapped_column(ForeignKey("acoes.id"))
    ordem_compra_id: Mapped[int] = mapped_column(ForeignKey("ordens.id"))
    ordem_venda_id: Mapped[int] = mapped_column(ForeignKey("ordens.id"))
    preco: Mapped[int]
    quantidade: Mapped[int]
    executado_em: Mapped[datetime] = mapped_column(server_default=func.now())
