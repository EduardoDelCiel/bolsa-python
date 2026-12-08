"""Formato dos dados que entram e saem da API. Aqui o dinheiro é em reais."""

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

# Valor em reais. O Pydantic devolve Decimal como texto ("12.5");
# com o serializer, ele sai no JSON como número (12.5).
Reais = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


def em_reais(centavos: int) -> Decimal:
    return Decimal(centavos) / 100


class UsuarioEntrada(BaseModel):
    # tira os espaços das pontas antes de conferir o tamanho
    model_config = ConfigDict(str_strip_whitespace=True)

    nome: str = Field(min_length=1, max_length=50)
    eh_bot: bool = False


class AcaoSaida(BaseModel):
    codigo: str
    nome: str
    ultimo_preco: Reais


class PosicaoSaida(BaseModel):
    codigo: str
    nome: str
    quantidade: int
    quantidade_reservada: int
    ultimo_preco: Reais
    valor: Reais  # (quantidade + quantidade_reservada) x último preço


class CarteiraSaida(BaseModel):
    id: int
    nome: str
    eh_bot: bool
    saldo: Reais
    saldo_reservado: Reais
    acoes: list[PosicaoSaida]
    valor_em_acoes: Reais
    patrimonio: Reais
