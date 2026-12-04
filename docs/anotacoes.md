# Anotações do projeto

O que já foi feito, o que foi decidido e o que ficou pendente, para dar continuidade ao projeto sem depender da memória.

Ao terminar uma etapa: atualize a tabela de progresso do [README](../README.md#progresso), registre a etapa no [histórico](#histórico) e passe para [decisões](#decisões-já-tomadas) os pontos em aberto que foram resolvidos.

**Próximo passo:** Etapa 2, Planejamento (definir as empresas fictícias, desenhar o modelo de dados e listar as rotas da API).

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
  - Dinheiro é guardado em **centavos, como número inteiro** (R$ 12,50 = 1250), nunca em `float`: com `float`, 0,1 + 0,2 dá 0,30000000000000004.
  - Banco: SQLite para começar, PostgreSQL na versão final.
  - Camadas separadas: as rotas da API não têm regra de negócio, o motor de ordens não sabe nada de HTTP e os robôs usam a API como um cliente qualquer.
  - Pastas sugeridas: `app/` (main, motor, modelos, schemas, banco), `bots/` e `tests/`.

## Pontos em aberto

O plano ainda não define estes pontos; eles precisam ser decididos na etapa indicada.

- **Autonegociação (Etapa 4):** quando uma ordem da Ana encontra outra ordem da própria Ana no livro, o motor pula essa ordem e segue procurando, ou recusa a ordem nova? Se pular, o livro pode ficar "cruzado" (compra mais cara que venda) com ordens da mesma pessoa.
- **Ações iniciais (Etapa 3):** o plano fala em R$ 10.000 e "algumas ações de cada empresa" para cada investidor novo; falta definir quantas.

## Lembretes para as próximas etapas

- **Etapa 3:** criar o `requirements.txt` ao instalar o FastAPI, e colocar o arquivo do banco SQLite no `.gitignore` (hoje só `db.sqlite3` é ignorado; um `bolsa.db`, por exemplo, iria para o commit).
- **Etapas 3 e 5:** o patrimônio conta também o que está reservado em ordens (saldo livre + reservado, e ações livres + reservadas × último preço). Sem isso, o patrimônio "cai" toda vez que alguém envia uma ordem.
- **Etapa 6:** o cadastro de investidor é o único momento em que dinheiro e ações entram no sistema. O teste da regra de ouro mede os totais depois dos cadastros e confere que eles não mudam com as ordens e os negócios.

## Histórico

### Etapa 1: Preparação (concluída em 04/12/2026)

| Tarefa | Resultado |
|---|---|
| 1. Criar o repositório no GitHub | Repositório público `bolsa-python` com README, `.gitignore` de Python e licença MIT. |
| 2. Configurar o ambiente | Python 3.12+, `.venv` e VS Code. Os comandos estão no [README](../README.md#como-preparar-o-ambiente); para conferir, `python --version` dentro do venv. |
| 3. Entender como funciona uma bolsa | Regras explicadas, com um exemplo completo, em [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md). |

Também nesta etapa: o README foi reescrito (apresentação, regras da bolsa, tecnologias, como preparar o ambiente e progresso) e estas anotações foram criadas.
