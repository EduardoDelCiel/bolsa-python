"""Motor de ordens: reserva, casamento, liquidação e cancelamento.

O motor não sabe nada de HTTP. Quando uma regra impede a operação, ele levanta
OperacaoRecusada ou NaoEncontrado antes de mudar qualquer coisa, e a API
transforma isso em erro 400 ou 404. Todos os valores são em centavos.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modelos import Acao, Negocio, Ordem, Posicao, Usuario

NO_LIVRO = ("aberta", "parcial")  # status das ordens que esperam no livro


class NaoEncontrado(Exception):
    """O investidor, a ação ou a ordem não existe."""


class OperacaoRecusada(Exception):
    """A operação esbarra numa regra de negócio."""


def enviar_ordem(
    sessao: Session,
    usuario_id: int,
    codigo: str,
    lado: str,
    quantidade: int,
    preco: int,
) -> tuple[Ordem, list[Negocio]]:
    """Recebe uma ordem limitada, reserva o que ela pode gastar e casa com o livro.

    Devolve a ordem e os negócios que ela fechou. O que sobrar fica no livro.
    """
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise NaoEncontrado("Investidor não encontrado")
    acao = sessao.scalar(select(Acao).where(Acao.codigo == codigo))
    if acao is None:
        raise NaoEncontrado(f"Ação {codigo} não encontrada")

    # 1. Confere tudo antes de mexer em qualquer coisa.
    valor = quantidade * preco
    posicao = posicao_de(usuario, acao.id)
    livres = posicao.quantidade if posicao else 0
    if lado == "compra" and usuario.saldo < valor:
        raise OperacaoRecusada(
            f"Saldo insuficiente: a compra precisa de {reais(valor)} "
            f"e o saldo livre é {reais(usuario.saldo)}"
        )
    if lado == "venda" and livres < quantidade:
        raise OperacaoRecusada(
            f"Ações insuficientes: a venda precisa de {quantidade} {acao.codigo} "
            f"e há {livres} livres"
        )
    contrapartes = buscar_contrapartes(sessao, acao.id, lado, preco)
    conferir_autonegociacao(usuario.id, contrapartes, quantidade)

    # 2. Reserva: o dinheiro ou as ações passam do livre para o reservado.
    if lado == "compra":
        usuario.saldo -= valor
        usuario.saldo_reservado += valor
    else:
        posicao.quantidade -= quantidade
        posicao.quantidade_reservada += quantidade

    ordem = Ordem(
        usuario=usuario,
        acao=acao,
        lado=lado,
        preco=preco,
        quantidade=quantidade,
        quantidade_restante=quantidade,
    )
    sessao.add(ordem)
    sessao.flush()  # a ordem ganha o id, que vai nos negócios

    # 3. Casa com o livro. Tudo vai para o banco junto, num único commit.
    negocios = casar(sessao, ordem, contrapartes)
    sessao.commit()
    return ordem, negocios


def buscar_contrapartes(
    sessao: Session, acao_id: int, lado: str, preco: int
) -> list[Ordem]:
    """Ordens do outro lado que aceitam o preço, na ordem em que serão atendidas.

    Prioridade preço-tempo: primeiro o melhor preço (a venda mais barata ou a
    compra mais cara) e, no empate, a ordem mais antiga, que tem o menor id.
    """
    consulta = select(Ordem).where(Ordem.acao_id == acao_id, Ordem.status.in_(NO_LIVRO))
    if lado == "compra":
        consulta = consulta.where(Ordem.lado == "venda", Ordem.preco <= preco)
        consulta = consulta.order_by(Ordem.preco, Ordem.id)
    else:
        consulta = consulta.where(Ordem.lado == "compra", Ordem.preco >= preco)
        consulta = consulta.order_by(Ordem.preco.desc(), Ordem.id)
    return list(sessao.scalars(consulta))


def conferir_autonegociacao(
    usuario_id: int, contrapartes: list[Ordem], quantidade: int
) -> None:
    """Recusa a ordem se, seguindo a prioridade, ela chegaria numa ordem do
    próprio investidor. Se as ordens dos outros atendem tudo antes, ela passa."""
    falta = quantidade
    for outra in contrapartes:
        if falta <= 0:
            return
        if outra.usuario_id == usuario_id:
            raise OperacaoRecusada(
                f"A ordem casaria com a sua ordem {outra.id}. "
                "Cancele essa ordem antes de enviar esta."
            )
        falta -= outra.quantidade_restante


def casar(sessao: Session, ordem: Ordem, contrapartes: list[Ordem]) -> list[Negocio]:
    """Fecha negócios com as contrapartes, na ordem de prioridade, até a ordem
    acabar ou as contrapartes acabarem."""
    negocios = []
    for outra in contrapartes:
        if ordem.quantidade_restante == 0:
            break
        quantidade = min(ordem.quantidade_restante, outra.quantidade_restante)
        preco = outra.preco  # vale o preço de quem já estava esperando no livro
        compra, venda = (ordem, outra) if ordem.lado == "compra" else (outra, ordem)

        liquidar(compra, venda, quantidade, preco)
        for parte in (compra, venda):
            parte.quantidade_restante -= quantidade
            parte.status = "executada" if parte.quantidade_restante == 0 else "parcial"
        ordem.acao.ultimo_preco = preco

        negocio = Negocio(
            acao_id=ordem.acao_id,
            ordem_compra_id=compra.id,
            ordem_venda_id=venda.id,
            preco=preco,
            quantidade=quantidade,
        )
        sessao.add(negocio)
        negocios.append(negocio)
    return negocios


def liquidar(compra: Ordem, venda: Ordem, quantidade: int, preco: int) -> None:
    """Passa o dinheiro do comprador para o vendedor e as ações no sentido contrário."""
    comprador, vendedor = compra.usuario, venda.usuario

    # O comprador reservou pelo preço limite. A reserva dessas ações é liberada:
    # o preço do negócio vai para o vendedor e a diferença volta para o comprador.
    comprador.saldo_reservado -= quantidade * compra.preco
    comprador.saldo += quantidade * (compra.preco - preco)
    vendedor.saldo += quantidade * preco

    # As ações saem do reservado do vendedor e entram no livre do comprador.
    posicao_de(vendedor, venda.acao_id).quantidade_reservada -= quantidade
    posicao = posicao_de(comprador, compra.acao_id)
    if posicao is None:  # primeira vez que o comprador tem essa ação
        posicao = Posicao(acao_id=compra.acao_id, quantidade=0, quantidade_reservada=0)
        comprador.posicoes.append(posicao)
    posicao.quantidade += quantidade


def cancelar_ordem(sessao: Session, ordem_id: int) -> Ordem:
    """Cancela o que falta da ordem e devolve a reserva dessa parte para o livre.

    O que já foi negociado continua valendo.
    """
    ordem = sessao.get(Ordem, ordem_id)
    if ordem is None:
        raise NaoEncontrado("Ordem não encontrada")
    if ordem.status not in NO_LIVRO:
        raise OperacaoRecusada(
            f"A ordem {ordem.id} já está {ordem.status}: não há nada para cancelar"
        )

    usuario = ordem.usuario
    if ordem.lado == "compra":
        valor = ordem.quantidade_restante * ordem.preco
        usuario.saldo_reservado -= valor
        usuario.saldo += valor
    else:
        posicao = posicao_de(usuario, ordem.acao_id)
        posicao.quantidade_reservada -= ordem.quantidade_restante
        posicao.quantidade += ordem.quantidade_restante
    ordem.status = "cancelada"  # quantidade_restante guarda quanto foi cancelado
    sessao.commit()
    return ordem


def posicao_de(usuario: Usuario, acao_id: int) -> Posicao | None:
    for posicao in usuario.posicoes:
        if posicao.acao_id == acao_id:
            return posicao
    return None


def reais(centavos: int) -> str:
    """Valor para as mensagens de erro, no formato R$ 1.234,56."""
    inteiro = f"{centavos // 100:,}".replace(",", ".")
    return f"R$ {inteiro},{centavos % 100:02d}"
