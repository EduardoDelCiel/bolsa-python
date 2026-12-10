# Bolsa Fictícia

Simulador de bolsa de valores com empresas inventadas, feito em Python com FastAPI.

Pessoas e robôs começam com dinheiro fictício e mandam ordens de compra e venda. O sistema casa as ordens como uma bolsa de verdade: o preço sobe e desce conforme a oferta e a procura, e um ranking mostra quem está ganhando.

Fiz este projeto para praticar back-end: API REST, banco de dados, regras de negócio, transações e testes automatizados.

> Em desenvolvimento. As Etapas 1 a 7 do [plano](#progresso) estão prontas, e a próxima é a Etapa 8 (PostgreSQL, Docker e login).

## O que já funciona

- Cadastro de investidores, que começam com R$ 10.000 e 100 ações de cada empresa
- Ordens de compra e venda com preço limite, casadas na hora por prioridade de preço e de chegada
- Execução parcial, cancelamento e reserva do dinheiro ou das ações enquanto a ordem espera
- Carteira, livro de ofertas, histórico de negócios e ranking
- Robôs com quatro estratégias, negociando entre si numa simulação
- Testes automáticos, que rodam no GitHub a cada push

Ainda falta: login com JWT, PostgreSQL com Docker, preços em tempo real, gráfico de candles, notícias que mexem nos preços e deploy.

## Como a bolsa funciona

- Toda ordem é limitada: quem compra diz o máximo que paga, e quem vende, o mínimo que aceita.
- Sai negócio quando o preço da compra é maior ou igual ao da venda. Vale o preço de quem já estava esperando no livro.
- O melhor preço é atendido primeiro e, no empate, quem chegou antes.
- Uma ordem pode ser atendida aos poucos, por várias outras.
- Enquanto a ordem espera, o dinheiro ou as ações dela ficam reservados.
- Ninguém negocia consigo mesmo: a ordem que casaria com outra do mesmo investidor é recusada.

E a regra principal: o sistema nunca cria nem destrói dinheiro ou ações. Tem um teste só para isso.

Expliquei tudo com exemplos em [docs/como-funciona-a-bolsa.md](docs/como-funciona-a-bolsa.md).

## Empresas da bolsa

| Código | Empresa | Preço inicial |
|---|---|---:|
| PAOQ3 | Padaria Quântica S.A. | R$ 12,50 |
| CAFE4 | Café Infinito S.A. | R$ 8,30 |
| DRAG3 | Dragões Logística S.A. | R$ 42,10 |
| MEME11 | Memes & Cia S.A. | R$ 1,99 |
| ROBO3 | Robôs do Bairro S.A. | R$ 26,75 |
| CAPI3 | Capivara Turismo S.A. | R$ 15,40 |
| FOGU3 | Foguete de Garagem S.A. | R$ 64,90 |
| COFR4 | Banco Cofrinho S.A. | R$ 9,99 |

Os códigos seguem o padrão da B3: quatro letras e um número que indica o tipo da ação (3 = ordinária, 4 = preferencial, 11 = unit).

## Modelo de dados

São cinco tabelas: `usuarios`, `acoes`, `posicoes` (quantas ações cada um tem), `ordens` e `negocios`. O dinheiro fica em centavos, como número inteiro (R$ 12,50 = 1250), para não ter erro de arredondamento. O diagrama e os campos estão em [docs/modelo-de-dados.md](docs/modelo-de-dados.md).

## Rotas da API

| Método | Rota | O que faz |
|---|---|---|
| GET | `/acoes` | Lista as empresas com o último preço |
| POST | `/usuarios` | Cadastra um investidor |
| GET | `/usuarios/{id}` | Carteira: dinheiro, ações e patrimônio |
| GET | `/usuarios/{id}/ordens` | Ordens do investidor que ainda estão no livro |
| POST | `/ordens` | Envia uma ordem de compra ou venda |
| DELETE | `/ordens/{id}` | Cancela uma ordem e libera o que estava reservado |
| GET | `/acoes/{codigo}/livro` | Livro de ofertas, somado por preço |
| GET | `/acoes/{codigo}/negocios` | Últimos negócios da ação (20, ou até 100 com `?limite=`) |
| GET | `/ranking` | Investidores do maior para o menor patrimônio |

Na API, o dinheiro é em reais. Nas respostas ele vem como número (R$ 12,50 aparece como `12.5`), e o preço das ordens aceita até duas casas decimais. Os horários são UTC.

Para enviar uma ordem:

```json
{ "usuario_id": 1, "codigo": "PAOQ3", "lado": "compra", "quantidade": 10, "preco": 12.50 }
```

`lado` é `"compra"` ou `"venda"`, e `preco` é o preço limite. Enquanto não tem login (Etapa 8), a ordem diz quem é o dono pelo `usuario_id`.

Carteira de quem acabou de se cadastrar (`POST /usuarios` com `{ "nome": "Ana" }`, ou `GET /usuarios/1`). A lista `acoes` traz as 8 empresas; aqui aparecem só duas:

```json
{
  "id": 1,
  "nome": "Ana",
  "eh_bot": false,
  "saldo": 10000.0,
  "saldo_reservado": 0.0,
  "acoes": [
    { "codigo": "PAOQ3", "nome": "Padaria Quântica S.A.", "quantidade": 100, "quantidade_reservada": 0, "ultimo_preco": 12.5, "valor": 1250.0 },
    { "codigo": "CAFE4", "nome": "Café Infinito S.A.", "quantidade": 100, "quantidade_reservada": 0, "ultimo_preco": 8.3, "valor": 830.0 }
  ],
  "valor_em_acoes": 18193.0,
  "patrimonio": 28193.0
}
```

Resposta de `POST /ordens` numa compra que foi atendida na hora por duas vendas. É o [exemplo completo](docs/como-funciona-a-bolsa.md#7-exemplo-completo-uma-compra-encontrando-vendas) do documento das regras:

```json
{
  "id": 7,
  "usuario_id": 1,
  "codigo": "PAOQ3",
  "lado": "compra",
  "preco": 12.5,
  "quantidade": 10,
  "quantidade_restante": 0,
  "status": "executada",
  "criada_em": "2026-12-09T11:38:39Z",
  "negocios": [
    { "id": 1, "ordem_compra_id": 7, "ordem_venda_id": 2, "preco": 11.9, "quantidade": 6, "executado_em": "2026-12-09T11:38:39Z" },
    { "id": 2, "ordem_compra_id": 7, "ordem_venda_id": 1, "preco": 12.0, "quantidade": 4, "executado_em": "2026-12-09T11:38:39Z" }
  ]
}
```

Se não tem com quem casar, a ordem fica no livro como `aberta`, com `negocios` vazio; se casou só uma parte, fica `parcial`.

Livro de ofertas do mesmo exemplo, antes da compra (`GET /acoes/PAOQ3/livro`). Em cima de cada lado fica quem tem prioridade, e `ordens` diz quantas ordens estão naquele preço:

```json
{
  "codigo": "PAOQ3",
  "ultimo_preco": 12.5,
  "compras": [
    { "preco": 11.5, "quantidade": 8, "ordens": 1 },
    { "preco": 11.2, "quantidade": 5, "ordens": 1 }
  ],
  "vendas": [
    { "preco": 11.9, "quantidade": 6, "ordens": 1 },
    { "preco": 12.0, "quantidade": 9, "ordens": 2 },
    { "preco": 12.8, "quantidade": 10, "ordens": 1 }
  ]
}
```

Códigos de erro:

| Código | Quando |
|---|---|
| 400 | Regra de negócio: saldo ou ações insuficientes, ordem que casaria com outra do mesmo investidor, ou cancelar uma ordem que já terminou |
| 404 | Investidor, ação ou ordem que não existe |
| 422 | Dado em formato inválido, como quantidade 0 ou preço com três casas decimais |

## Tecnologias

- Python 3.12 ou mais novo
- FastAPI e Uvicorn, com a documentação interativa em `/docs`
- SQLAlchemy com SQLite (o PostgreSQL entra na Etapa 8)
- Pydantic para validar o que chega na API
- pytest e GitHub Actions para os testes
- httpx2 (a continuação do httpx) para os robôs chamarem a API

As versões estão no `requirements.txt`.

## Como preparar o ambiente

Precisa de [Python 3.12+](https://www.python.org/downloads/) e [Git](https://git-scm.com/). Eu uso o [VS Code](https://code.visualstudio.com/) com a extensão Python.

```bash
git clone https://github.com/EduardoDelCiel/bolsa-python.git
cd bolsa-python
```

Depois, crie e ative o ambiente virtual e instale as dependências.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- No Windows, se o `python` não for encontrado, use `py` (ex.: `py -m venv .venv`).
- Se o PowerShell bloquear a ativação, rode uma vez `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.
- Em todo terminal novo, ative o ambiente antes de rodar a API, senão o `uvicorn` não é encontrado.

## Como rodar a API

```bash
uvicorn app.main:app --reload
```

A API sobe em http://127.0.0.1:8000, e em http://127.0.0.1:8000/docs dá para testar todas as rotas pelo navegador. Com o `--reload`, o servidor reinicia sozinho quando um arquivo muda.

- Na primeira vez, o servidor cria o banco `bolsa.db` com as tabelas e as 8 empresas.
- Para começar do zero, pare o servidor e apague o `bolsa.db`. Ainda não tem migração, então isso também é preciso quando uma tabela muda.
- Para usar outro banco, defina a variável `DATABASE_URL`.
- Para ver um negócio acontecer pelo `/docs`: cadastre dois investidores, mande uma venda de um e uma compra do outro pelo mesmo preço, e veja as carteiras, o livro e o ranking.

## Como rodar os robôs

Os robôs ficam em `bots/` e negociam pela API, como qualquer outro cliente. Com a API rodando, abra outro terminal, ative o ambiente e rode:

```bash
python -m bots.simulacao
```

A simulação cria 12 robôs e joga 50 rodadas. Em cada rodada, cada robô joga uma vez, numa ordem sorteada. No fim, ela mostra como os preços mudaram e o ranking.

| Robô | Estratégia |
|---|---|
| Aleatório | Compra ou vende ao acaso, até 3% acima ou abaixo do último preço |
| Formador de mercado | Deixa uma compra 1% abaixo e uma venda 1% acima do último preço em todas as ações, e ganha com a diferença |
| Seguidor de tendência | Compra a ação que vem subindo e vende a que vem caindo, olhando os últimos 10 negócios |
| Caçador de pechinchas | O contrário: compra a ação que caiu bem abaixo da média dos últimos negócios e vende a que subiu bem acima |

Exemplo de saída, num banco novo, com `--semente 42`:

```
Simulação com 12 robôs e 50 rodadas.
Cada robô começa com patrimônio de R$ 28.193,00.

Rodada 1 de 50: 38 ordens, 2 negócios
Rodada 2 de 50: 12 ordens, 2 negócios
...
Rodada 50 de 50: 17 ordens, 7 negócios

Preços, do começo ao fim:
  PAOQ3    R$ 12,50 ->  R$ 12,24  (-2,08%)
  CAFE4     R$ 8,30 ->   R$ 8,19  (-1,33%)
  DRAG3    R$ 42,10 ->  R$ 41,65  (-1,07%)
  MEME11    R$ 1,99 ->   R$ 2,07  (+4,02%)
  ROBO3    R$ 26,75 ->  R$ 28,43  (+6,28%)
  CAPI3    R$ 15,40 ->  R$ 15,56  (+1,04%)
  FOGU3    R$ 64,90 ->  R$ 65,47  (+0,88%)
  COFR4     R$ 9,99 ->  R$ 10,08  (+0,90%)

Ranking dos robôs:
   1. Formador de mercado 1    R$ 28.436,89   +R$ 243,89 (+0,87%)
   2. Formador de mercado 2    R$ 28.399,98   +R$ 206,98 (+0,73%)
   3. Seguidor de tendência 1  R$ 28.380,08   +R$ 187,08 (+0,66%)
   4. Aleatório 4              R$ 28.376,77   +R$ 183,77 (+0,65%)
   5. Aleatório 6              R$ 28.375,85   +R$ 182,85 (+0,65%)
   6. Caçador de pechinchas 2  R$ 28.372,91   +R$ 179,91 (+0,64%)
   7. Aleatório 5              R$ 28.369,42   +R$ 176,42 (+0,63%)
   8. Aleatório 3              R$ 28.355,17   +R$ 162,17 (+0,58%)
   9. Seguidor de tendência 2  R$ 28.350,07   +R$ 157,07 (+0,56%)
  10. Caçador de pechinchas 1  R$ 28.341,25   +R$ 148,25 (+0,53%)
  11. Aleatório 2              R$ 28.339,87   +R$ 146,87 (+0,52%)
  12. Aleatório 1              R$ 28.329,74   +R$ 136,74 (+0,49%)

Quem ganhou: Formador de mercado 1, com R$ 28.436,89 (+R$ 243,89).

Resultado médio por estratégia:
  formador de mercado     +R$ 225,44
  seguidor de tendência   +R$ 172,08
  aleatório               +R$ 164,80
  caçador de pechinchas   +R$ 164,08

Ao todo: 673 ordens aceitas, 0 recusadas e 229 negócios.
```

Algumas opções (a lista completa sai com `python -m bots.simulacao --help`):

- `--rodadas 100`: quantas rodadas (padrão: 50)
- `--aleatorios 10`, `--formadores`, `--seguidores`, `--cacadores`: quantos robôs de cada tipo (padrão: 6, 2, 2 e 2)
- `--semente 7`: repete a mesma simulação num banco novo
- `--pausa 1`: espera entre as rodadas, para acompanhar o livro pelo `/docs`
- `--url`: endereço da API, se não for o padrão

`Ctrl+C` para a simulação no meio e mostra o resultado até ali. O ranking do fim conta só os robôs daquela simulação; os de simulações anteriores continuam no `GET /ranking` até o `bolsa.db` ser apagado.

## Como rodar os testes

```bash
pytest
```

| Arquivo | O que testa |
|---|---|
| `tests/test_motor.py` | O motor de ordens: reserva, casamento, prioridade, execução parcial, cancelamento e autonegociação |
| `tests/test_regra_de_ouro.py` | Centenas de ordens ao acaso, sem criar nem destruir dinheiro ou ações |
| `tests/test_api.py` | As rotas, de ponta a ponta |
| `tests/test_robos.py` | Os robôs e a simulação |

Os testes usam um banco temporário e não mexem no `bolsa.db`. `pytest -v` mostra o nome de cada teste, e `pytest tests/test_motor.py` roda só um arquivo. No GitHub, eles rodam a cada push, no Linux e no Windows, com Python 3.12, 3.13 e 3.14.

## Progresso

O projeto segue um plano de 10 etapas. Minhas anotações, com as decisões e o que falta decidir, estão em [docs/anotacoes.md](docs/anotacoes.md).

| Etapa | O que entrega | Status |
|---|---|---|
| 1. Preparação | Repositório, ambiente Python e estudo das regras da bolsa | Concluída |
| 2. Planejamento | Empresas fictícias, modelo de dados e lista de rotas da API | Concluída |
| 3. Base da API | FastAPI, banco de dados, cadastro de empresas e investidores, carteira | Concluída |
| 4. Motor de ordens | Envio de ordens, reserva, casamento com prioridade preço-tempo, execução parcial, liquidação, cancelamento e último preço | Concluída |
| 5. Consultas de mercado | Livro de ofertas, histórico de negócios e ranking | Concluída |
| 6. Testes | pytest, testes do motor, da regra de ouro e da API | Concluída |
| 7. Robôs | Robôs com estratégias diferentes e simulação com ranking | Concluída |
| 8. Profissionalizar | PostgreSQL com Docker, login com JWT e concorrência | Próxima |
| 9. Extras (opcional) | Notícias aleatórias, candles, tempo real e tela simples | A fazer |
| 10. Portfólio | README completo, deploy online e post no LinkedIn | A fazer |

## Estrutura do repositório

```
bolsa-python/
├── .github/
│   └── workflows/
│       └── testes.yml             # roda o pytest no GitHub a cada push
├── app/
│   ├── banco.py                   # conexão com o banco e criação das tabelas
│   ├── carteira.py                # cadastro de investidor e cálculo do patrimônio
│   ├── main.py                    # rotas da API
│   ├── mercado.py                 # consultas de mercado: livro de ofertas, histórico e ranking
│   ├── modelos.py                 # as 5 tabelas, em classes do SQLAlchemy
│   ├── motor.py                   # motor de ordens: reserva, casamento, liquidação e cancelamento
│   ├── schemas.py                 # formato dos dados que entram e saem da API
│   └── seed.py                    # cadastro das 8 empresas
├── bots/
│   ├── api.py                     # chamadas à API feitas pelos robôs
│   ├── robos.py                   # os 4 robôs e suas estratégias
│   └── simulacao.py               # simulação com ranking: python -m bots.simulacao
├── docs/
│   ├── anotacoes.md               # decisões, pontos em aberto e histórico por etapa
│   ├── como-funciona-a-bolsa.md   # regras da bolsa explicadas, com exemplos
│   └── modelo-de-dados.md         # tabelas do banco, com diagrama
├── tests/
│   ├── conftest.py                # banco temporário e fixtures dos testes
│   ├── test_api.py                # rotas, de ponta a ponta
│   ├── test_motor.py              # motor de ordens
│   ├── test_regra_de_ouro.py      # centenas de ordens ao acaso
│   └── test_robos.py              # robôs e simulação
├── .gitignore
├── LICENSE
├── README.md
├── pytest.ini                     # configuração do pytest
└── requirements.txt               # dependências, com as versões
```

## Licença

[MIT](LICENSE)
