# Anotações do projeto

O que já foi feito, o que foi decidido e o que ficou pendente, para dar continuidade ao projeto sem depender da memória.

Ao terminar uma etapa: atualize a tabela de progresso do [README](../README.md#progresso), registre a etapa no [histórico](#histórico) e passe para [decisões](#decisões-já-tomadas) os pontos em aberto que foram resolvidos.

**Próximo passo:** Etapa 3, Base da API (primeira API com FastAPI, banco SQLite com as 5 tabelas, cadastro das empresas, cadastro de investidores e carteira).

## Como o projeto está organizado

- O planejamento completo está em dois arquivos, fora do repositório:
  - **Bolsa Fictícia - Estruturação do Projeto** (PDF): ideia, funcionalidades, regras da bolsa, tecnologias, arquitetura, modelo de dados, rotas da API e robôs.
  - **Bolsa Fictícia - Passo a Passo** (planilha): as 40 tarefas em 10 etapas, com o que fazer, o que estudar, como saber que terminou, horas estimadas (88,5 h no total) e status.
- O trabalho segue uma etapa por vez, na ordem da planilha.
- Branches: `main` é a principal (é o README dela que aparece na página do repositório no GitHub); o desenvolvimento acontece na `dev`. O que está na `dev` só aparece na página depois de mesclado na `main`.

## Decisões já tomadas

- **Repositório:** `bolsa-python`, público, com licença MIT. No plano o nome era `bolsa-ficticia`; o nome do projeto continua sendo Bolsa Fictícia.
- **Ambiente:** Python 3.12+, ambiente virtual na pasta `.venv` e VS Code. O `.gitignore` padrão de Python já ignora `.venv/`, `venv/`, `.env` e `.pytest_cache/`.
- **Do planejamento, valendo para as próximas etapas:**
  - Só existem ordens limitadas (sem ordem a mercado).
  - No banco, dinheiro é guardado em **centavos, como número inteiro** (R$ 12,50 = 1250), nunca em `float`: com `float`, 0,1 + 0,2 dá 0,30000000000000004.
  - Banco: SQLite para começar, PostgreSQL na versão final.
  - Camadas separadas: as rotas da API não têm regra de negócio, o motor de ordens não sabe nada de HTTP e os robôs usam a API como um cliente qualquer.
  - Pastas sugeridas: `app/` (main, motor, modelos, schemas, banco), `bots/` e `tests/`.
- **Da Etapa 2:**
  - **Empresas:** 8, as 5 sugeridas no plano mais CAPI3, FOGU3 e COFR4 ([lista no README](../README.md#empresas-da-bolsa)). Todos os nomes levam "S.A.": no plano, a Café Infinito era "Ltda.", mas só sociedade anônima tem ações em bolsa.
  - **Diagrama do modelo em Mermaid**, em [modelo-de-dados.md](modelo-de-dados.md): o GitHub desenha o diagrama a partir do texto.
  - **Livre e reservado:** `saldo` e `quantidade` guardam o que está livre; `saldo_reservado` e `quantidade_reservada`, o que está travado em ordens.
  - **Prioridade de tempo pelo `id` da ordem**, que cresce na ordem de chegada (o `criada_em` pode empatar).
  - **API em reais, banco em centavos.** A API recebe e devolve reais (ex.: `12.50`, no máximo duas casas) e converte na entrada e na saída.
  - **A ordem indica a ação pelo código** (`"codigo": "PAOQ3"`), não pelo id.
  - **Sem login até a Etapa 8:** `POST /ordens` recebe o `usuario_id` no corpo; com JWT, o dono passa a vir do token.
  - **Códigos de erro:** 422 para formato inválido (o FastAPI faz sozinho), 400 para regra de negócio (ex.: saldo insuficiente) e 404 para o que não existe.
  - **`GET /usuarios/{id}/ordens`** não tem tarefa na planilha; ficou para a Etapa 4, junto com o cancelamento.

## Pontos em aberto

O plano ainda não define estes pontos; eles precisam ser decididos na etapa indicada.

- **Ações iniciais (Etapa 3):** o plano fala em R$ 10.000 e "algumas ações de cada empresa" (agora são 8) para cada investidor novo; falta definir quantas.
- **Dinheiro nas respostas (Etapa 3):** por padrão, o FastAPI devolve `Decimal` como texto (`"preco": "12.5"`). Falta escolher entre número (`12.5`) e texto com duas casas (`"12.50"`).
- **Autonegociação (Etapa 4):** quando uma ordem da Ana encontra outra ordem da própria Ana no livro, o motor pula essa ordem e segue procurando, ou recusa a ordem nova? Se pular, o livro pode ficar "cruzado" (compra mais cara que venda) com ordens da mesma pessoa.

## Lembretes para as próximas etapas

- **Etapa 3:**
  - Criar o `requirements.txt` ao instalar o FastAPI, e colocar o arquivo do banco SQLite no `.gitignore` (hoje só `db.sqlite3` é ignorado; um `bolsa.db`, por exemplo, iria para o commit).
  - Criar as tabelas com as regras do [modelo de dados](modelo-de-dados.md): campos únicos, valores maiores que zero e saldos que não ficam negativos.
  - O cadastro inicial das empresas (seed) usa as 8 do README, com o preço inicial em centavos no `ultimo_preco`.
  - Preço de entrada como `Decimal` com `Field(gt=0, decimal_places=2)`, convertido para centavos com `int(preco * 100)`. Nunca usar `float`: `int(0.29 * 100)` dá 28. Num teste com FastAPI 0.165 e Pydantic 2.14, o número do JSON chegou exato (1.99 virou `Decimal('1.99')`), e 0 ou 1.999 voltaram 422 sem código extra.
- **Etapas 3 e 5:** o patrimônio conta também o que está reservado em ordens (saldo livre + reservado, e ações livres + reservadas × último preço). Sem isso, o patrimônio "cai" toda vez que alguém envia uma ordem.
- **Etapa 6:** o cadastro de investidor é o único momento em que dinheiro e ações entram no sistema. O teste da regra de ouro mede os totais depois dos cadastros e confere que eles não mudam com as ordens e os negócios.
- **Etapa 8:** o login vai precisar de campos novos em `usuarios` (ex.: nome de usuário e hash da senha), e `POST /ordens` deixa de receber o `usuario_id`.

## Histórico

### Etapa 1: Preparação (concluída em 04/12/2026)

| Tarefa | Resultado |
|---|---|
| 1. Criar o repositório no GitHub | Repositório público `bolsa-python` com README, `.gitignore` de Python e licença MIT. |
| 2. Configurar o ambiente | Python 3.12+, `.venv` e VS Code. Os comandos estão no [README](../README.md#como-preparar-o-ambiente); para conferir, `python --version` dentro do venv. |
| 3. Entender como funciona uma bolsa | Regras explicadas, com um exemplo completo, em [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md). |

Também nesta etapa: o README foi reescrito (apresentação, regras da bolsa, tecnologias, como preparar o ambiente e progresso) e estas anotações foram criadas.

### Etapa 2: Planejamento (concluída em 04/12/2026)

| Tarefa | Resultado |
|---|---|
| 4. Definir as empresas fictícias | 8 empresas, com código e preço inicial, no [README](../README.md#empresas-da-bolsa). |
| 5. Desenhar o modelo de dados | Diagrama em Mermaid e a descrição de cada campo em [modelo-de-dados.md](modelo-de-dados.md). |
| 6. Listar as rotas da API | Tabela de rotas, o que as rotas de criação recebem e os códigos de resposta no [README](../README.md#rotas-da-api). |
