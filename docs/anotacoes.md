# Anotações

Registro do que já foi feito, do que foi decidido e do que ainda falta decidir, para não depender da memória na hora de continuar o projeto.

Ao fechar uma etapa: atualizar a tabela de progresso do [README](../README.md#progresso), registrar a etapa no [histórico](#histórico) e passar para [decisões](#decisões) o que sair dos pontos em aberto.

Próximo passo: **Etapa 3, Base da API** (primeira API com FastAPI, banco SQLite com as 5 tabelas, cadastro das empresas, cadastro de investidores e carteira).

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

## Pontos em aberto

Coisas que o plano não define e que precisam ser decididas na etapa indicada.

- **Ações iniciais (Etapa 3):** o plano fala em R$ 10.000 e "algumas ações de cada empresa" para cada investidor novo. Como agora são 8 empresas, falta definir quantas ações de cada.
- **Dinheiro nas respostas (Etapa 3):** por padrão, o FastAPI devolve `Decimal` como texto (`"preco": "12.5"`). Falta escolher entre número (`12.5`) e texto com duas casas (`"12.50"`).
- **Autonegociação (Etapa 4):** quando uma ordem da Ana encontra outra ordem da própria Ana no livro, o motor pula essa ordem e continua procurando, ou recusa a ordem nova? Se pular, o livro pode ficar "cruzado" (compra mais cara que venda) com ordens da mesma pessoa.

## Lembretes

Etapa 3:

- Criar o `requirements.txt` quando instalar o FastAPI.
- Colocar o arquivo do banco SQLite no `.gitignore`. Hoje só `db.sqlite3` é ignorado; um `bolsa.db`, por exemplo, iria parar no commit.
- Criar as tabelas já com as regras do [modelo de dados](modelo-de-dados.md): campos únicos, valores maiores que zero e saldos que não ficam negativos.
- No SQLite, as chaves estrangeiras só são checadas com `PRAGMA foreign_keys = ON`, que precisa ser ligado em cada conexão (no SQLAlchemy, com um evento de `connect`).
- O seed usa as 8 empresas do README, com o preço inicial em centavos no `ultimo_preco`.
- O preço que chega na API vira `Decimal` com `Field(gt=0, decimal_places=2)` e é convertido com `int(preco * 100)`. Nada de float: `int(0.29 * 100)` dá 28. Num teste com FastAPI 0.165 e Pydantic 2.14, o número do JSON chegou exato (1.99 virou `Decimal('1.99')`) e 0 ou 1.999 já voltaram com erro 422.

Etapas 3 e 5:

- O patrimônio conta também o que está reservado em ordens (saldo livre + reservado, e ações livres + reservadas × último preço). Senão, o patrimônio "cai" toda vez que alguém envia uma ordem.

Etapa 6:

- O cadastro de investidor é o único momento em que entra dinheiro e ação no sistema. O teste da regra de ouro mede os totais depois dos cadastros e confere que eles não mudam com as ordens e os negócios.

Etapa 8:

- O login vai precisar de campos novos em `usuarios` (ex.: nome de usuário e hash da senha), e `POST /ordens` deixa de receber o `usuario_id`.
- Sem token, as rotas protegidas devolvem 401 (é o critério da tarefa 32 da planilha).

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
