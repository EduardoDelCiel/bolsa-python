"""Chamadas à API da bolsa, do jeito que os robôs usam.

Os robôs falam com a API pela rede, como qualquer outro cliente. Aqui os preços
são em centavos, como no resto do projeto: a conversão para reais acontece só na
hora de enviar e de receber.
"""

import httpx2


def centavos(reais: float) -> int:
    # round, e não int: 0.29 * 100 dá 28.999999999999996.
    return round(reais * 100)


def reais(centavos: int) -> float:
    return centavos / 100


class Api:
    """Recebe um cliente HTTP já apontado para a API: um httpx2.Client com o
    endereço do servidor ou, nos testes, o TestClient do FastAPI."""

    def __init__(self, cliente: httpx2.Client):
        self.cliente = cliente
        # Contadores da simulação.
        self.ordens_aceitas = 0
        self.ordens_recusadas = 0
        self.negocios = 0

    def cadastrar_robo(self, nome: str) -> int:
        """Cria o investidor do robô e devolve o id dele."""
        resposta = self.cliente.post("/usuarios", json={"nome": nome, "eh_bot": True})
        resposta.raise_for_status()
        return resposta.json()["id"]

    def ultimos_precos(self) -> dict[str, int]:
        """Último preço de cada ação, pelo código, na ordem da lista de empresas."""
        resposta = self.cliente.get("/acoes")
        resposta.raise_for_status()
        acoes = resposta.json()
        return {acao["codigo"]: centavos(acao["ultimo_preco"]) for acao in acoes}

    def carteira(self, usuario_id: int) -> dict:
        resposta = self.cliente.get(f"/usuarios/{usuario_id}")
        resposta.raise_for_status()
        return resposta.json()

    def ordens_no_livro(self, usuario_id: int) -> list[dict]:
        """Ordens do investidor que ainda estão esperando (abertas ou parciais)."""
        resposta = self.cliente.get(f"/usuarios/{usuario_id}/ordens")
        resposta.raise_for_status()
        return resposta.json()

    def precos_dos_negocios(self, codigo: str, quantos: int) -> list[int]:
        """Preços dos últimos negócios da ação, do mais antigo ao mais recente."""
        resposta = self.cliente.get(
            f"/acoes/{codigo}/negocios", params={"limite": quantos}
        )
        resposta.raise_for_status()
        # A API devolve do mais recente ao mais antigo.
        return [centavos(negocio["preco"]) for negocio in reversed(resposta.json())]

    def enviar_ordem(
        self, usuario_id: int, codigo: str, lado: str, quantidade: int, preco: int
    ) -> dict | None:
        """Envia a ordem e devolve a resposta da API, com os negócios que saíram.

        Ordem recusada (erro 400) devolve None. Para um robô isso é normal: o
        dinheiro ou as ações podem ter acabado, ou a ordem casaria com outra dele.
        """
        resposta = self.cliente.post(
            "/ordens",
            json={
                "usuario_id": usuario_id,
                "codigo": codigo,
                "lado": lado,
                "quantidade": quantidade,
                "preco": reais(preco),
            },
        )
        if resposta.status_code == 400:
            self.ordens_recusadas += 1
            return None
        resposta.raise_for_status()
        ordem = resposta.json()
        self.ordens_aceitas += 1
        self.negocios += len(ordem["negocios"])
        return ordem

    def cancelar_ordem(self, ordem_id: int) -> None:
        resposta = self.cliente.delete(f"/ordens/{ordem_id}")
        # 400: a ordem já foi executada ou cancelada, então não há o que cancelar.
        if resposta.status_code != 400:
            resposta.raise_for_status()

    def ranking(self) -> list[dict]:
        """Todos os investidores do banco, do maior para o menor patrimônio."""
        resposta = self.cliente.get("/ranking")
        resposta.raise_for_status()
        return resposta.json()
