"""Os robôs investidores e suas estratégias.

Cada robô cria o próprio investidor na API, com R$ 10.000 e 100 ações de cada
empresa, como qualquer pessoa. A cada rodada da simulação ele joga uma vez: olha
o mercado e manda as ordens da sua estratégia. Os preços são em centavos.
"""

import math
import random

from bots.api import Api, centavos


class Robo:
    """O que todo robô tem em comum. Cada estratégia escreve o próprio jogar()."""

    estrategia = "robô"

    def __init__(
        self,
        api: Api,
        nome: str,
        sorteio: random.Random,
        codigos: list[str] | None = None,
    ):
        self.api = api
        self.nome = nome
        self.sorteio = sorteio
        self.id = api.cadastrar_robo(nome)
        # Ações em que o robô negocia. Sem a lista, são todas as da bolsa.
        self.codigos = list(codigos or api.ultimos_precos())

    def jogar(self) -> list[dict]:
        """Faz a jogada da rodada e devolve as ordens que a API aceitou."""
        raise NotImplementedError

    def enviar(self, codigo: str, lado: str, quantidade: int, preco: int) -> list[dict]:
        ordem = self.api.enviar_ordem(self.id, codigo, lado, quantidade, preco)
        return [ordem] if ordem else []

    def cancelar_ordens(self, codigo: str | None = None) -> None:
        """Cancela as ordens do robô que estão no livro: todas, ou só as da ação."""
        for ordem in self.api.ordens_no_livro(self.id):
            if codigo is None or ordem["codigo"] == codigo:
                self.api.cancelar_ordem(ordem["id"])


def arredondar(preco: float) -> int:
    """Arredonda para centavos, sem deixar o preço chegar a zero."""
    return max(1, round(preco))


class Aleatorio(Robo):
    """Compra ou vende ao acaso, um pouco acima ou abaixo do último preço."""

    estrategia = "aleatório"
    VARIACAO = 0.03  # até 3% acima ou abaixo do último preço
    QUANTIDADE_MAXIMA = 10

    def jogar(self) -> list[dict]:
        codigo = self.sorteio.choice(self.codigos)
        lado = self.sorteio.choice(["compra", "venda"])
        quantidade = self.sorteio.randint(1, self.QUANTIDADE_MAXIMA)
        variacao = self.sorteio.uniform(-self.VARIACAO, self.VARIACAO)
        preco = arredondar(self.api.ultimos_precos()[codigo] * (1 + variacao))
        # A ordem antiga do robô nessa ação sai antes, para a nova não casar com ela.
        self.cancelar_ordens(codigo)
        return self.enviar(codigo, lado, quantidade, preco)


class FormadorDeMercado(Robo):
    """Deixa no livro, em todas as ações, uma compra um pouco abaixo e uma venda
    um pouco acima do último preço, e ganha com a diferença (o spread).

    Enquanto ninguém negocia com ele numa ação, as ofertas ficam como estão.
    Quando uma delas é executada, no todo ou em parte, ele refaz as duas em volta
    do novo último preço. Sem dinheiro ou sem ações, ele manda só a oferta que dá.
    """

    estrategia = "formador de mercado"
    MARGEM = 0.01  # compra 1% abaixo e vende 1% acima do último preço
    QUANTIDADE = 20

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mandadas = {}  # quantas ofertas ele deixou no livro em cada ação

    def jogar(self) -> list[dict]:
        ofertas = {codigo: [] for codigo in self.codigos}
        for ordem in self.api.ordens_no_livro(self.id):
            ofertas[ordem["codigo"]].append(ordem)

        refazer = []
        for codigo, ordens in ofertas.items():
            # Intactas: as ofertas que ele mandou continuam no livro, sem negócio.
            mandadas = self.mandadas.get(codigo, 0)
            abertas = all(ordem["status"] == "aberta" for ordem in ordens)
            if not (mandadas and len(ordens) == mandadas and abertas):
                for ordem in ordens:
                    self.api.cancelar_ordem(ordem["id"])
                refazer.append(codigo)
        if not refazer:
            return []

        # A quantidade de cada oferta respeita o que o robô tem livre.
        precos = self.api.ultimos_precos()
        carteira = self.api.carteira(self.id)
        saldo = centavos(carteira["saldo"])
        acoes = {
            posicao["codigo"]: posicao["quantidade"] for posicao in carteira["acoes"]
        }
        enviadas = []
        for codigo in refazer:
            ultimo = precos[codigo]
            # Com preço baixo, 1% dá menos de um centavo. Mesmo assim, a compra fica
            # pelo menos 1 centavo abaixo do último preço e a venda 1 acima.
            compra = min(math.floor(ultimo * (1 - self.MARGEM)), ultimo - 1)
            venda = max(math.ceil(ultimo * (1 + self.MARGEM)), ultimo + 1)
            novas = []
            quantidade = min(self.QUANTIDADE, saldo // compra) if compra > 0 else 0
            if quantidade > 0:
                saldo -= quantidade * compra
                novas += self.enviar(codigo, "compra", quantidade, compra)
            quantidade = min(self.QUANTIDADE, acoes.get(codigo, 0))
            if quantidade > 0:
                novas += self.enviar(codigo, "venda", quantidade, venda)
            self.mandadas[codigo] = len(novas)
            enviadas += novas
        return enviadas


class RoboQueOlhaOsNegocios(Robo):
    """Base do seguidor de tendência e do caçador de pechinchas.

    A cada rodada, ele olha os últimos negócios de cada ação e fica com a que dá o
    sinal mais forte para a sua estratégia. Quando decide, quer o negócio na hora:
    aceita pagar até FOLGA acima do último preço, ou vender até FOLGA abaixo. O
    negócio sai pelo preço de quem estava no livro.
    """

    NEGOCIOS = 10  # quantos negócios ele olha em cada ação
    QUANTIDADE = 10
    FOLGA = 0.02

    def jogar(self) -> list[dict]:
        # O que não saiu na rodada anterior já não vale: o mercado pode ter mudado.
        self.cancelar_ordens()
        escolha = None  # (força do sinal, código, lado, último preço)
        for codigo in self.codigos:
            precos = self.api.precos_dos_negocios(codigo, self.NEGOCIOS)
            if len(precos) < self.NEGOCIOS:
                continue  # ainda não há negócios suficientes para decidir
            lado, forca = self.avaliar(precos)
            if lado and (escolha is None or forca > escolha[0]):
                escolha = (forca, codigo, lado, precos[-1])
        if escolha is None:
            return []
        _, codigo, lado, ultimo = escolha
        if lado == "compra":
            preco = arredondar(ultimo * (1 + self.FOLGA))
        else:
            preco = arredondar(ultimo * (1 - self.FOLGA))
        return self.enviar(codigo, lado, self.QUANTIDADE, preco)

    def avaliar(self, precos: list[int]) -> tuple[str | None, float]:
        """Devolve o lado ("compra", "venda" ou None) e a força do sinal.

        Os preços vêm do negócio mais antigo ao mais recente.
        """
        raise NotImplementedError


class SeguidorDeTendencia(RoboQueOlhaOsNegocios):
    """Se o preço vem subindo, compra; se vem caindo, vende."""

    estrategia = "seguidor de tendência"

    def avaliar(self, precos: list[int]) -> tuple[str | None, float]:
        # Compara a média da metade mais recente dos negócios com a da mais antiga.
        meio = len(precos) // 2
        media_antiga = sum(precos[:meio]) / meio
        media_recente = sum(precos[meio:]) / (len(precos) - meio)
        variacao = (media_recente - media_antiga) / media_antiga
        if variacao > 0:
            return "compra", variacao
        if variacao < 0:
            return "venda", -variacao
        return None, 0


class CacadorDePechinchas(RoboQueOlhaOsNegocios):
    """Faz o contrário do seguidor de tendência: compra quando o preço cai bem
    abaixo da média dos últimos negócios, apostando que ele volta, e vende quando
    sobe bem acima."""

    estrategia = "caçador de pechinchas"
    DISTANCIA = 0.01  # "bem abaixo" ou "bem acima": 1% ou mais longe da média

    def avaliar(self, precos: list[int]) -> tuple[str | None, float]:
        media = sum(precos) / len(precos)
        distancia = (precos[-1] - media) / media
        if distancia <= -self.DISTANCIA:
            return "compra", -distancia
        if distancia >= self.DISTANCIA:
            return "venda", distancia
        return None, 0
