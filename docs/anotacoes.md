# Anotações

Registro do que já foi feito, do que foi decidido e do que ainda falta decidir, para não depender da memória na hora de continuar o projeto.

Ao fechar uma etapa: atualizar a tabela de progresso do [README](../README.md#progresso), registrar a etapa no [histórico](#histórico) e passar para [decisões](#decisões) o que sair dos pontos em aberto.

Próximo passo: **Etapa 4, Motor de ordens** (envio de ordens com reserva, casamento com prioridade preço-tempo, execução parcial, liquidação, cancelamento e último preço). Antes de começar, falta decidir a [autonegociação](#pontos-em-aberto).

## Organização

- O planejamento completo está em dois arquivos que ficam fora do repositório:
  - *Bolsa Fictícia - Estruturação do Projeto* (PDF): ideia, funcionalidades, regras da bolsa, tecnologias, arquitetura, modelo de dados, rotas e robôs.
  - *Bolsa Fictícia - Passo a Passo* (planilha): as 40 tarefas divididas em 10 etapas, com o que fazer, o que estudar, como saber que terminou, horas estimadas (88,5 h no total) e status.
- Uma etapa por vez, na ordem da planilha.
- A `main` é a branch principal, e é o README dela que aparece na página do repositório. O desenvolvimento acontece na `dev`, então o que está lá só aparece na página depois do merge na `main`.

## Decisões

Repositório e ambiente:

- Repositório `bolsa-python`, público, com licença MIT. No plano o nome era `bolsa-ficticia`, mas o projeto continua se chamando Bolsa Fictícia.
- Python 3.12+ com ambiente virtual em `.venv` e VS Code. O `.gitignore` padrão de Python já cobre `.venv/`, `venv/`, `.env` e `.pytest_cache/`.

Do planejamento:

- Só existem ordens limitadas, sem ordem a mercado.
- No banco, dinheiro fica em centavos, como inteiro (R$ 12,50 = 1250), nunca em `float`. Com float, 0,1 + 0,2 dá 0,30000000000000004.
- SQLite no começo e PostgreSQL na versão final.
- Camadas separadas: as rotas não têm regra de negócio, o motor de ordens não sabe nada de HTTP e os robôs usam a API como qualquer outro cliente.
- Pastas sugeridas: `app/` (main, motor, modelos, schemas, banco), `bots/` e `tests/`.

Da Etapa 2:

- São 8 empresas: as 5 do plano mais CAPI3, FOGU3 e COFR4 ([lista no README](../README.md#empresas-da-bolsa)). Todas levam "S.A." no nome, porque só sociedade anônima tem ações negociadas em bolsa (no plano, a Café Infinito estava como "Ltda.").
- O diagrama do banco é em Mermaid ([modelo-de-dados.md](modelo-de-dados.md)), que o GitHub desenha direto a partir do texto.
- `saldo` e `quantidade` guardam o que está livre; `saldo_reservado` e `quantidade_reservada`, o que está travado em ordens.
- O desempate por tempo usa o `id` da ordem, que cresce na ordem de chegada (o `criada_em` pode empatar).
- A API trabalha em reais (ex.: `12.50`, até duas casas decimais) e o banco em centavos. A conversão acontece na entrada e na saída da API.
- A ordem indica a ação pelo código (`"codigo": "PAOQ3"`), não pelo id.
- Até a Etapa 8 não tem login, então `POST /ordens` recebe o `usuario_id` no corpo. Com o JWT, o dono da ordem passa a vir do token.
- Erros: 422 para formato inválido (o FastAPI já faz isso), 400 para regra de negócio (ex.: saldo insuficiente) e 404 quando o que foi pedido não existe.
- `GET /usuarios/{id}/ordens` não tem tarefa na planilha. Ficou para a Etapa 4, junto com o cancelamento.

Da Etapa 3:

- Cada investidor novo começa com R$ 10.000 e 100 ações de cada uma das 8 empresas, ou seja, R$ 18.193 em ações e patrimônio inicial de R$ 28.193. Os dois números ficam em `SALDO_INICIAL` e `ACOES_INICIAIS`, no `app/carteira.py`.
- Nas respostas, dinheiro vem como número (`12.5`), e não como texto. As contas são feitas em centavos, e a conversão para reais só acontece na hora de montar a resposta (`em_reais` e o tipo `Reais`, em `app/schemas.py`).
- O patrimônio conta também o que está reservado em ordens: saldo livre + reservado, mais ações livres + reservadas × último preço. Senão, ele "cairia" toda vez que alguém enviasse uma ordem.
- Além dos arquivos sugeridos no plano, a pasta `app/` ganhou o `carteira.py` (cadastro de investidor e patrimônio, fora das rotas) e o `seed.py` (empresas). O motor da Etapa 4 vai para `app/motor.py`.
- As regras do [modelo de dados](modelo-de-dados.md) viraram restrições no próprio banco: valores ≥ 0 ou > 0, campos únicos, `lado` e `status` válidos e chaves estrangeiras. As restrições têm nome (ex.: `saldo_nao_negativo`), que aparece na mensagem de erro.
- Toda vez que o servidor sobe, ele cria as tabelas que faltam e roda o seed. Nada fica duplicado: o seed só insere a empresa que ainda não existe e não mexe no último preço das outras. Ele também roda sozinho, com `python -m app.seed`.
- Ainda não há migrações. O `create_all` só cria as tabelas que faltam e não altera as que já existem, então, se um modelo mudar, é preciso apagar o `bolsa.db`.
- O endereço do banco vem da variável `DATABASE_URL`. Sem ela, é o arquivo `bolsa.db` na pasta onde o servidor foi iniciado.
- O nome do investidor tem de 1 a 50 caracteres, sem contar os espaços das pontas, e pode repetir: quem identifica o investidor é o `id`.
- A carteira mostra só as ações que o investidor tem (livres ou reservadas), na ordem da lista de empresas. Uma posição zerada continua no banco, mas não aparece.
- As dependências ficam no `requirements.txt` com a versão exata. Testado com Python 3.12, 3.13 e 3.14.

## Pontos em aberto

Coisas que o plano não define e que precisam ser decididas na etapa indicada.

- **Autonegociação (Etapa 4):** quando uma ordem da Ana encontra outra ordem da própria Ana no livro, o motor pula essa ordem e continua procurando, ou recusa a ordem nova? Se pular, o livro pode ficar "cruzado" (compra mais cara que venda) com ordens da mesma pessoa.

## Lembretes

Etapa 4:

- O preço que chega em `POST /ordens` vira `Decimal` com `Field(gt=0, decimal_places=2)` e é convertido com `int(preco * 100)`. Nada de float: `int(0.29 * 100)` dá 28. Num teste com FastAPI 0.165 e Pydantic 2.14, o número do JSON chegou exato (1.99 virou `Decimal('1.99')`) e 0 ou 1.999 já voltaram com erro 422.
- Se algum modelo mudar (ex.: um índice novo em `ordens`), apagar o `bolsa.db` antes de subir o servidor.

Etapa 5:

- O ranking usa o mesmo cálculo da carteira, `patrimonio()` em `app/carteira.py`, que já conta o que está reservado em ordens.

Etapa 6:

- O cadastro de investidor é o único momento em que entra dinheiro e ação no sistema. O teste da regra de ouro mede os totais depois dos cadastros e confere que eles não mudam com as ordens e os negócios.
- Os testes não devem usar o `bolsa.db`. Uma saída é apontar a `DATABASE_URL` para outro arquivo antes de importar o app.

Etapa 8:

- O login vai precisar de campos novos em `usuarios` (ex.: nome de usuário e hash da senha), e `POST /ordens` deixa de receber o `usuario_id`.
- Sem token, as rotas protegidas devolvem 401 (é o critério da tarefa 32 da planilha).
- Para o PostgreSQL, basta apontar a `DATABASE_URL` para o banco e instalar o driver (ex.: `psycopg`). Como o `create_all` não altera tabelas, mudar um modelo sem perder os dados vai exigir migração (ex.: Alembic).

## Histórico

### Etapa 1: Preparação (04/12/2026)

| Tarefa | Resultado |
|---|---|
| 1. Criar o repositório no GitHub | Repositório público `bolsa-python` com README, `.gitignore` de Python e licença MIT. |
| 2. Configurar o ambiente | Python 3.12+, `.venv` e VS Code. Os comandos estão no [README](../README.md#como-preparar-o-ambiente); para conferir, `python --version` com o venv ativo. |
| 3. Entender como funciona uma bolsa | Regras explicadas, com um exemplo completo, em [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md). |

Também entraram o README novo (apresentação, regras, tecnologias, ambiente e progresso) e este arquivo de anotações.

### Etapa 2: Planejamento (04/12/2026)

| Tarefa | Resultado |
|---|---|
| 4. Definir as empresas fictícias | 8 empresas com código e preço inicial no [README](../README.md#empresas-da-bolsa). |
| 5. Desenhar o modelo de dados | Diagrama em Mermaid e descrição de cada campo em [modelo-de-dados.md](modelo-de-dados.md). |
| 6. Listar as rotas da API | Tabela de rotas, exemplos de requisição e códigos de resposta no [README](../README.md#rotas-da-api). |

Depois da Etapa 2, os documentos foram revisados e comparados com o planejamento. Entraram correções de texto, a descrição completa da Etapa 4 no progresso, o código 401 e o lembrete sobre chave estrangeira no SQLite.

### Etapa 3: Base da API (08/12/2026)

| Tarefa | Resultado |
|---|---|
| 7. Primeira API com FastAPI | `GET /` com mensagem de boas-vindas. Roda com `uvicorn app.main:app --reload`, e a documentação abre em `/docs`. |
| 8. Conectar ao banco de dados | SQLAlchemy com SQLite. O `bolsa.db` é criado com as 5 tabelas e as regras do modelo de dados; no SQLite, as chaves estrangeiras são ligadas em cada conexão (`PRAGMA foreign_keys = ON`, em `app/banco.py`). |
| 9. Cadastrar as empresas iniciais | Seed com as 8 empresas em `app/seed.py`, que só insere as que faltam. `GET /acoes` devolve as 8. |
| 10. Cadastro de investidores | `POST /usuarios` cria o investidor com R$ 10.000 e 100 ações de cada empresa. Conferido com dois cadastros no banco. |
| 11. Ver carteira | `GET /usuarios/{id}` mostra saldo, ações e patrimônio (R$ 28.193 para quem acabou de entrar) e responde 404 se o investidor não existe. |

Também entraram o `requirements.txt`, o banco no `.gitignore` e, no README, a instalação das dependências, como rodar a API e um exemplo de resposta.
