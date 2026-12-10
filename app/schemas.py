"""Formato dos dados que entram e saem da API. Aqui o dinheiro é em reais."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)

# Valor em reais. O Pydantic devolve Decimal como texto ("12.5");
# com o serializer, ele sai no JSON como número (12.5).
Reais = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

# Código da ação, no corpo ou na URL. Aceita minúsculas e espaços nas pontas:
# " paoq3" vira "PAOQ3".
Codigo = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True)]

# Maior número que cabe num id do banco. Acima disso o SQLite dá erro, então a
# API recusa antes.
MAIOR_ID = 2**63 - 1


def em_utc(horario: datetime) -> datetime:
    # O SQLite devolve o horário sem fuso, mas ele é UTC. Com o fuso marcado,
    # o JSON sai com "Z" no fim e ninguém confunde com a hora local.
    return horario.replace(tzinfo=UTC) if horario.tzinfo is None else horario


Horario = Annotated[datetime, AfterValidator(em_utc)]


def em_reais(centavos: int) -> Decimal:
    return Decimal(centavos) / 100


def em_centavos(reais: Decimal) -> int:
    # Conta feita com Decimal, que é exato. Com float, int(0.29 * 100) daria 28.
    return int(reais * 100)


class UsuarioEntrada(BaseModel):
    # Tira os espaços das pontas antes de conferir o tamanho. O exemplo
    # aparece já preenchido no /docs.
    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={"examples": [{"nome": "Ana", "eh_bot": False}]},
    )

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


class OrdemEntrada(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "usuario_id": 1,
                    "codigo": "PAOQ3",
                    "lado": "compra",
                    "quantidade": 10,
                    "preco": 12.50,
                }
            ]
        }
    )

    usuario_id: int = Field(le=MAIOR_ID)  # até o login da Etapa 8, vem na ordem
    codigo: Codigo
    lado: Literal["compra", "venda"]
    quantidade: int = Field(gt=0)
    # Preço limite, com no máximo duas casas decimais. O teto de R$ 1 milhão
    # evita números grandes demais para o banco.
    preco: Decimal = Field(gt=0, le=1_000_000, decimal_places=2)


class NegocioSaida(BaseModel):
    id: int
    ordem_compra_id: int
    ordem_venda_id: int
    preco: Reais
    quantidade: int
    executado_em: Horario


class OrdemSaida(BaseModel):
    id: int
    usuario_id: int
    codigo: str
    lado: str
    preco: Reais
    quantidade: int
    quantidade_restante: int
    status: str
    criada_em: Horario


class OrdemEnviada(OrdemSaida):
    negocios: list[NegocioSaida]  # os que saíram assim que a ordem chegou


class NivelDePrecoSaida(BaseModel):
    preco: Reais
    quantidade: int  # soma do que falta negociar nas ordens desse preço
    ordens: int  # quantas ordens estão esperando nesse preço


class LivroSaida(BaseModel):
    codigo: str
    ultimo_preco: Reais
    compras: list[NivelDePrecoSaida]  # do maior preço para o menor
    vendas: list[NivelDePrecoSaida]  # do menor preço para o maior


class ColocacaoSaida(BaseModel):
    colocacao: int  # quem empata divide a colocação
    id: int
    nome: str
    eh_bot: bool
    patrimonio: Reais
