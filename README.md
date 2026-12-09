# Bolsa Fictícia

Simulador de bolsa de valores com empresas inventadas, feito em Python.

> Em desenvolvimento: Etapas 1 a 7 concluídas. A API já tem o motor de ordens, as consultas de mercado, testes automáticos, que rodam no GitHub a cada push, e robôs que negociam entre si numa simulação com ranking. A próxima é a Etapa 8 (Profissionalizar). Veja o [progresso](#progresso).

## Sobre o projeto

Pessoas e robôs recebem dinheiro fictício e enviam ordens de compra e venda de ações de empresas inventadas. O sistema casa essas ordens como uma bolsa de verdade: os preços sobem e descem conforme a oferta e a procura, e um ranking mostra quem está ganhando.

O foco do projeto é o **back-end**: API REST, modelagem de banco de dados, regras de negócio, transações e testes automatizados.

## Funcionalidades planejadas

Versão mínima (MVP):

- Cadastro de investidores, que começam com R$ 10.000 e 100 ações de cada empresa
- Lista de empresas fictícias com o último preço negociado
- Envio de ordens de compra e venda com preço limite
- Motor que casa as ordens automaticamente
- Cancelamento de ordens abertas
- Carteira do investidor: dinheiro, ações e patrimônio total
- Livro de ofertas: quem quer comprar e vender, e por quanto
- Histórico de negócios fechados e ranking dos investidores

Depois do MVP:

- Robôs investidores com estratégias diferentes competindo entre si
- Login com JWT, para cada um só mexer na própria carteira
- PostgreSQL e Docker, para rodar tudo com um comando
- Preços em tempo real (WebSocket) e gráfico de candles
- Notícias aleatórias que mexem nos preços
- Uma tela simples para jogar pelo navegador (opcional)
- Deploy online

## Como a bolsa funciona

| Regra | Resumo |
|---|---|
| Ordem limitada | Quem compra diz o preço máximo que aceita pagar; quem vende, o mínimo que aceita receber. |
| Casamento | Um negócio acontece quando o preço de compra é maior ou igual ao de venda. |
| Prioridade preço-tempo | O melhor preço é atendido primeiro; no empate, quem chegou antes. |
| Preço do negócio | Vale o preço da ordem que já estava esperando no livro. |
| Execução parcial | Uma ordem pode ser atendida aos poucos, por várias outras. |
| Reserva | O dinheiro ou as ações da ordem ficam travados até ela ser executada ou cancelada. |
| Sem autonegociação | Ninguém fecha negócio consigo mesmo: a ordem que casaria com outra do mesmo investidor é recusada. |

**Regra de ouro:** o sistema nunca cria nem destrói dinheiro ou ações. A soma total antes e depois de qualquer negócio tem que ser a mesma.

Explicação completa, com livro de ofertas, spread e um exemplo passo a passo, em [docs/como-funciona-a-bolsa.md](docs/como-funciona-a-bolsa.md).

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

Os códigos seguem o padrão da B3: quatro letras e um número no final que indica o tipo do papel (3 = ordinária, 4 = preferencial, 11 = unit). Até sair o primeiro negócio, o último preço de cada ação é o preço inicial.

## Modelo de dados

| Tabela | O que guarda |
|---|---|
| `usuarios` | Os investidores (pessoas e robôs), com o dinheiro livre e o reservado |
| `acoes` | As empresas da bolsa e o último preço de cada uma |
| `posicoes` | Quantas ações de cada empresa cada investidor tem, livres e reservadas |
| `ordens` | As ordens de compra e venda, com preço limite, quantidade que falta e status |
| `negocios` | Cada negócio fechado: preço, quantidade e as duas ordens que casaram |

No banco, o dinheiro fica em centavos, como número inteiro (R$ 12,50 = 1250), para evitar erro de arredondamento. O diagrama e os detalhes de cada campo estão em [docs/modelo-de-dados.md](docs/modelo-de-dados.md).

## Rotas da API

| Método | Rota | O que faz | Etapa |
|---|---|---|---|
| GET | `/` | Mensagem de boas-vindas, para ver que a API está no ar | 3 |
| POST | `/usuarios` | Cria um investidor com saldo e ações iniciais | 3 |
| GET | `/usuarios/{id}` | Mostra a carteira: dinheiro, ações e patrimônio | 3 |
| GET | `/acoes` | Lista as empresas e os últimos preços | 3 |
| POST | `/ordens` | Envia uma ordem de compra ou venda, que já tenta casar com o livro | 4 |
| DELETE | `/ordens/{id}` | Cancela uma ordem aberta e libera o que estava reservado | 4 |
| GET | `/usuarios/{id}/ordens` | Lista as ordens do investidor que ainda estão no livro | 4 |
| GET | `/acoes/{codigo}/livro` | Livro de ofertas, com as quantidades somadas por preço | 5 |
| GET | `/acoes/{codigo}/negocios` | Últimos negócios da ação, do mais recente ao mais antigo (20, ou quantos o `?limite=` pedir, até 100) | 5 |
| GET | `/ranking` | Investidores, pessoas e robôs, ordenados por patrimônio | 5 |

A coluna Etapa indica em qual etapa do [plano](#progresso) cada rota foi feita, e todas já funcionam. Na API, os valores em dinheiro são em reais, e a conversão para centavos é feita internamente. Nas respostas, eles vêm como número (R$ 12,50 aparece como `12.5`); nas ordens, o preço aceita até duas casas decimais (`12.50`).

Exemplos do corpo das requisições:

`POST /usuarios`

```json
{ "nome": "Ana", "eh_bot": false }
```

`POST /ordens`

```json
{ "usuario_id": 1, "codigo": "PAOQ3", "lado": "compra", "quantidade": 10, "preco": 12.50 }
```

Em `lado` vai `"compra"` ou `"venda"`, e `preco` é o preço limite. Como o login só entra na Etapa 8, até lá a ordem informa o dono pelo `usuario_id`; depois disso, o dono passa a vir do token JWT.

Exemplo de resposta de `POST /usuarios` e `GET /usuarios/{id}`, a carteira de quem acabou de se cadastrar:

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

A lista `acoes` vem com as 8 empresas (aqui aparecem só duas). O `valor` de cada uma é a quantidade (livre e reservada) vezes o último preço, e o `patrimonio` soma o dinheiro (livre e reservado) com o `valor_em_acoes`.

Exemplo de resposta de `POST /ordens`, com a compra da Ana do [exemplo completo](docs/como-funciona-a-bolsa.md#7-exemplo-completo-uma-compra-encontrando-vendas). Ela foi atendida na hora por duas vendas, a do Bruno (ordem 2) e a da Carla (ordem 1), e já sai `executada`:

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
  "criada_em": "2026-12-09T11:38:39",
  "negocios": [
    { "id": 1, "ordem_compra_id": 7, "ordem_venda_id": 2, "preco": 11.9, "quantidade": 6, "executado_em": "2026-12-09T11:38:39" },
    { "id": 2, "ordem_compra_id": 7, "ordem_venda_id": 1, "preco": 12.0, "quantidade": 4, "executado_em": "2026-12-09T11:38:39" }
  ]
}
```

Quando não há contraparte, a ordem fica no livro como `aberta` e `negocios` vem vazio; se só uma parte casou, ela fica como `parcial`. `DELETE /ordens/{id}` e `GET /usuarios/{id}/ordens` devolvem as ordens no mesmo formato, sem a lista de negócios. Os horários estão em UTC.

Exemplo de resposta de `GET /acoes/PAOQ3/livro`, com o livro do mesmo exemplo antes da compra da Ana. Em cima de cada lado fica quem tem prioridade; `quantidade` é a soma do que falta negociar nas ordens daquele preço, e `ordens` diz quantas são:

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

`GET /acoes/{codigo}/negocios` devolve os negócios no mesmo formato da lista `negocios` de `POST /ordens`.

Exemplo de resposta de `GET /ranking`, logo depois da compra da Ana. A PAOQ3 foi de R$ 12,50 para R$ 12,00, e quem não negociou ficou com R$ 28.143. A Ana pagou R$ 11,90 em 6 ações que agora valem R$ 12,00 e ficou R$ 0,60 à frente; o Bruno, que vendeu essas ações, ficou R$ 0,60 atrás. Quem empata divide a colocação:

```json
[
  { "colocacao": 1, "id": 1, "nome": "Ana", "eh_bot": false, "patrimonio": 28143.6 },
  { "colocacao": 2, "id": 3, "nome": "Carla", "eh_bot": false, "patrimonio": 28143.0 },
  { "colocacao": 2, "id": 4, "nome": "Davi", "eh_bot": false, "patrimonio": 28143.0 },
  { "colocacao": 2, "id": 5, "nome": "Eva", "eh_bot": false, "patrimonio": 28143.0 },
  { "colocacao": 2, "id": 6, "nome": "Fábio", "eh_bot": false, "patrimonio": 28143.0 },
  { "colocacao": 2, "id": 7, "nome": "Gabi", "eh_bot": false, "patrimonio": 28143.0 },
  { "colocacao": 7, "id": 2, "nome": "Bruno", "eh_bot": false, "patrimonio": 28142.4 }
]
```

Códigos de resposta:

| Código | Quando |
|---|---|
| 200 OK | Consulta ou cancelamento feito com sucesso |
| 201 Created | Investidor cadastrado ou ordem enviada |
| 400 Bad Request | A operação esbarra numa regra de negócio: saldo ou ações insuficientes, ordem que casaria com outra do mesmo investidor ou ordem que já foi executada ou cancelada |
| 401 Unauthorized | Rota protegida chamada sem token (a partir da Etapa 8, com o login) |
| 404 Not Found | Recurso não encontrado (investidor, ação ou ordem) |
| 422 Unprocessable Entity | Dados em formato inválido, como quantidade 0, preço com três casas decimais ou `limite` acima de 100 (o FastAPI responde sozinho) |

## Tecnologias

| Tecnologia | Para que serve |
|---|---|
| Python 3.12+ | Linguagem do projeto |
| FastAPI | API REST, com documentação interativa em `/docs` |
| Uvicorn | Servidor que roda a API |
| SQLAlchemy | Acesso ao banco de dados com classes Python (ORM) |
| SQLite e PostgreSQL | Banco de dados: SQLite para começar, PostgreSQL na versão final |
| Pydantic | Validação dos dados que chegam na API |
| pytest | Testes automatizados |
| GitHub Actions | Rodar os testes a cada push, no Linux e no Windows |
| httpx2 | Robôs chamando a API como se fossem usuários (o httpx2 é a continuação do httpx) |
| Docker (opcional) | Subir a API e o banco com um único comando |

As versões usadas estão no `requirements.txt`. PostgreSQL e Docker entram nas próximas etapas.

## Como preparar o ambiente

Pré-requisitos: [Python 3.12+](https://www.python.org/downloads/), [Git](https://git-scm.com/) e [VS Code](https://code.visualstudio.com/) com a extensão Python.

```bash
git clone https://github.com/EduardoDelCiel/bolsa-python.git
cd bolsa-python
```

Depois, crie e ative o ambiente virtual na pasta `.venv` e instale as dependências.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python --version
pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
pip install -r requirements.txt
```

Com o ambiente ativo, `python --version` deve mostrar 3.12 ou mais novo. No VS Code, escolha o interpretador da `.venv` com `Ctrl+Shift+P` (no macOS, `Cmd+Shift+P`) → *Python: Select Interpreter*.

- No Windows, se o comando `python` não for encontrado, use `py` no lugar (ex.: `py -m venv .venv`).
- Se o PowerShell bloquear a ativação, rode uma vez `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.
- A pasta `.venv` já está no `.gitignore` e não vai para o repositório.
- Em cada terminal novo, ative o ambiente antes de rodar a API. Sem isso, o comando `uvicorn` não é encontrado.

## Como rodar a API

Com o ambiente ativo, na pasta do projeto:

```bash
uvicorn app.main:app --reload
```

A API sobe em http://127.0.0.1:8000, e a documentação interativa, onde dá para testar todas as rotas, fica em http://127.0.0.1:8000/docs. Com o `--reload`, o servidor reinicia sozinho a cada arquivo salvo. Para parar, `Ctrl+C`.

- Na primeira vez, o servidor cria o banco `bolsa.db` na pasta do projeto, com as 5 tabelas e as 8 empresas. O arquivo fica fora do Git.
- Para começar do zero, pare o servidor e apague o `bolsa.db`. Também é preciso apagar quando um modelo muda, porque as tabelas que já existem não são alteradas.
- O cadastro das empresas também roda sem subir a API, com `python -m app.seed`. Ele só insere as empresas que ainda não estão no banco.
- Para usar outro banco, defina a variável de ambiente `DATABASE_URL` (sem ela, o padrão é `sqlite:///./bolsa.db`).
- Para ver um negócio sair pelo `/docs`: cadastre dois investidores em `POST /usuarios` e envie uma venda de um em `POST /ordens`. Ela aparece no livro, em `GET /acoes/{codigo}/livro`. Depois envie uma compra do outro pelo mesmo preço e confira as duas carteiras, o histórico em `GET /acoes/{codigo}/negocios` e o `GET /ranking`.

## Como rodar os robôs

Os robôs ficam na pasta `bots/` e são um programa separado da API: eles negociam pela rede, como qualquer outro cliente. Por isso, a API precisa estar rodando.

Com a API no ar (veja a seção anterior), abra outro terminal, ative o ambiente e, na pasta do projeto:

```bash
python -m bots.simulacao
```

A simulação cria os robôs e joga 50 rodadas. Em cada uma, todos os robôs jogam uma vez, numa ordem sorteada. No fim, ela mostra como os preços mudaram, o ranking dos robôs e quem ganhou.

| Robô | Estratégia |
|---|---|
| Aleatório | Compra ou vende ao acaso, até 3% acima ou abaixo do último preço. |
| Formador de mercado | Deixa em todas as ações uma compra 1% abaixo e uma venda 1% acima do último preço, e ganha com a diferença (o spread). Quando alguém negocia com ele, refaz as duas ofertas em volta do novo preço. |
| Seguidor de tendência | Olha os últimos 10 negócios de cada ação e escolhe a de tendência mais forte: se o preço vem subindo, compra; se vem caindo, vende. |
| Caçador de pechinchas | Faz o contrário: escolhe a ação em que o último preço está mais longe da média dos últimos 10 negócios (pelo menos 1%). Se está abaixo, compra, apostando que o preço volta; se está acima, vende. |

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

Opções, todas opcionais:

| Opção | O que faz | Padrão |
|---|---|---|
| `--rodadas` | Quantas rodadas a simulação tem | 50 |
| `--aleatorios`, `--formadores`, `--seguidores`, `--cacadores` | Quantos robôs de cada estratégia | 6, 2, 2 e 2 |
| `--semente` | Número que fixa o sorteio: num banco novo, a mesma semente repete a mesma simulação | Um sorteio diferente a cada vez |
| `--pausa` | Segundos de espera entre as rodadas, para acompanhar o livro e os negócios pelo `/docs` enquanto os robôs jogam | 0 |
| `--url` | Endereço da API | `http://127.0.0.1:8000` |

- Exemplo com opções: `python -m bots.simulacao --rodadas 100 --aleatorios 10 --semente 7`. A lista completa sai com `python -m bots.simulacao --help`.
- Cada rodada aparece no terminal assim que termina. Para uma simulação mais curta, use `--rodadas 10`. Para parar no meio, `Ctrl+C`: ela mostra o resultado até ali.
- Cada robô é um investidor novo, marcado como robô (`eh_bot`), com R$ 10.000 e 100 ações de cada empresa. As ordens dele vão para o mesmo livro das pessoas, então dá para negociar com os robôs pelo `/docs` durante uma simulação com `--pausa`.
- O ranking do fim conta só os robôs daquela simulação. O `GET /ranking` mostra todo mundo, inclusive os robôs das simulações anteriores; para começar do zero, pare o servidor e apague o `bolsa.db`.
- No fim, a simulação cancela as ordens que os robôs deixaram no livro.
- Como cada estratégia usa as regras da bolsa, e quem costuma ganhar com isso, está explicado em [docs/como-funciona-a-bolsa.md](docs/como-funciona-a-bolsa.md#9-robôs-investidores).

## Como rodar os testes

Com o ambiente ativo, na pasta do projeto:

```bash
pytest
```

O pytest roda todos os testes da pasta `tests/`:

| Arquivo | O que testa |
|---|---|
| `tests/test_motor.py` | O motor de ordens, chamado direto: reserva, casamento, prioridade, execução parcial, liquidação, cancelamento e autonegociação |
| `tests/test_regra_de_ouro.py` | 500 ordens ao acaso, em três rodadas, sem criar nem destruir dinheiro ou ações |
| `tests/test_api.py` | As rotas de ponta a ponta, com o `TestClient` do FastAPI |
| `tests/test_robos.py` | Os robôs e a simulação, com o `TestClient` no lugar do servidor |

- Os testes usam um banco temporário, criado do zero antes de cada teste e apagado no final. O `bolsa.db` não é tocado, então dá para rodar os testes com o servidor ligado.
- `pytest -v` mostra o nome de cada teste, e `pytest tests/test_motor.py` roda só um arquivo.
- No GitHub, os testes rodam sozinhos a cada push, no Linux e no Windows, com Python 3.12, 3.13 e 3.14. O resultado aparece na aba Actions do repositório e ao lado de cada commit: um sinal verde quando tudo passa, ou um X vermelho quando algum teste falha.

## Progresso

O projeto segue um plano de 10 etapas. Decisões, pontos em aberto e o histórico de cada etapa ficam em [docs/anotacoes.md](docs/anotacoes.md).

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
