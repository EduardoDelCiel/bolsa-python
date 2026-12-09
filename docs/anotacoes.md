# Anotações

Registro do que já foi feito, do que foi decidido e do que ainda falta decidir, para não depender da memória na hora de continuar o projeto.

Ao fechar uma etapa: atualizar a tabela de progresso do [README](../README.md#progresso), registrar a etapa no [histórico](#histórico) e passar para [decisões](#decisões) o que sair dos pontos em aberto.

Próximo passo: **Etapa 8, Profissionalizar** (PostgreSQL com Docker, login com JWT e tratamento de concorrência). Antes de começar, falta decidir os [pontos em aberto](#pontos-em-aberto) sobre migrações e sobre o banco padrão.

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

Da Etapa 4:

- O motor fica em `app/motor.py` e não sabe nada de HTTP. Quando uma regra impede a operação, ele levanta `OperacaoRecusada` ou `NaoEncontrado`, e a API transforma isso em erro 400 ou 404. Tudo é conferido antes de mudar qualquer coisa, então uma ordem recusada não deixa rastro.
- Cada ordem é gravada num único commit: a reserva, os negócios e a liquidação entram juntos no banco.
- Autonegociação: a ordem que casaria com outra do mesmo investidor é recusada com erro 400, e nada muda. Para enviá-la, é preciso cancelar antes a ordem antiga. A conferência segue a fila do livro, então, se as ordens de outros investidores que vêm antes já atendem a ordem nova inteira, ela passa. Assim o livro nunca fica cruzado (compra mais cara que venda). Exemplo em [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md#5-sem-autonegociação).
- Até o login da Etapa 8, `DELETE /ordens/{id}` cancela só pelo id, sem conferir quem é o dono.
- Só dá para cancelar uma ordem `aberta` ou `parcial`; cancelar uma ordem executada ou já cancelada dá erro 400. Na ordem cancelada, `quantidade_restante` guarda quanto foi cancelado.
- Validação da ordem: quantidade inteira maior que zero e preço maior que zero, com até duas casas decimais e no máximo R$ 1.000.000. O código da ação aceita minúsculas e espaços nas pontas (`" paoq3"` vira `PAOQ3`). Fora disso, erro 422.
- O preço chega como `Decimal` e vira centavos com `int(preco * 100)`, sem passar por float: `int(0.29 * 100)` daria 28.
- `POST /ordens` devolve a ordem e os negócios que ela fechou na hora. `GET /usuarios/{id}/ordens` lista só as ordens que estão no livro (abertas ou parciais), da mais antiga para a mais nova.
- As mensagens de erro trazem os valores, como "Saldo insuficiente: a compra precisa de R$ 12.500,00 e o saldo livre é R$ 9.880,60".
- Os horários (`criada_em` e `executado_em`) estão em UTC, porque vêm do relógio do banco.
- A documentação em `/docs` já vem com exemplos preenchidos em `POST /usuarios` e `POST /ordens`.

Da Etapa 5:

- Preços fora da realidade: fica como está. A carteira e o ranking usam o último preço, como no plano, e um negócio de 1 ação a um preço absurdo muda o patrimônio de todos até o próximo negócio. É uma limitação conhecida, explicada em [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md#8-patrimônio-e-ranking). Os robôs da Etapa 7 negociam perto do último preço.
- O ranking calcula o patrimônio em Python, com o mesmo `patrimonio()` da carteira (a planilha deixava escolher entre SQL e Python). Assim, ranking e carteira sempre batem. Com 2.000 investidores, ele respondeu em menos de meio segundo; se um dia ficar lento, a conta pode passar para uma consulta SQL. O SQL da etapa ficou no livro de ofertas (`GROUP BY`, `SUM` e `COUNT`) e no histórico (`ORDER BY` e `LIMIT`).
- As consultas ficam em `app/mercado.py`, que só lê o banco.
- Livro de ofertas: mostra todos os preços que têm ordem esperando, sem limite de níveis. Cada preço traz a quantidade somada e quantas ordens são, e a resposta traz também o último preço da ação.
- Histórico: 20 negócios por padrão, e o `?limite=` vai de 1 a 100. Ele usa o mesmo formato dos negócios de `POST /ordens` e é ordenado pelo `id`, porque o horário pode empatar.
- Ranking: pessoas e robôs na mesma lista, com o `eh_bot` mostrando quem é robô. Quem empata divide a colocação (1, 2, 2, 4...) e aparece na ordem de cadastro. O campo se chama `colocacao` para não confundir com posição, que no projeto é a quantidade de ações que o investidor tem de uma empresa.
- O código da ação na URL aceita minúsculas, como no corpo de `POST /ordens`. Os dois usam o tipo `Codigo`, de `app/schemas.py`.

Da Etapa 6:

- Os testes usam o pytest, configurado no `pytest.ini`: ele procura os testes na pasta `tests/` e encontra o pacote `app` sem precisar instalar o projeto. Basta rodar `pytest` na pasta do projeto.
- O pytest e o `httpx2` entram no mesmo `requirements.txt` da API, com a versão exata, para que um só `pip install -r requirements.txt` deixe tudo pronto. O `httpx2` é a continuação do `httpx`, mantida pela equipe do Pydantic, e é o pacote que o `TestClient` usa.
- Banco dos testes: o `tests/conftest.py` aponta a `DATABASE_URL` para um arquivo SQLite numa pasta temporária antes de importar o app. Assim o `bolsa.db` nunca é tocado, e os testes rodam mesmo com o servidor ligado. Antes de cada teste, as tabelas são apagadas e recriadas com as 8 empresas, e no fim a pasta temporária é apagada. Uma conferência garante que só o banco temporário é apagado.
- O banco dos testes é um arquivo, e não o SQLite em memória, porque o `TestClient` roda a API em outra thread, e cada thread enxergaria um banco em memória diferente.
- O motor é testado direto, sem HTTP, com valores em centavos (`tests/test_motor.py`). A API é testada de ponta a ponta com o `TestClient`, com valores em reais, como faz quem usa a API (`tests/test_api.py`).
- Regra de ouro: 500 ordens ao acaso entre 10 investidores, com preço até 10% acima ou abaixo do preço inicial e 20% de chance de cancelar uma ordem do livro depois de cada envio. O sorteio usa sementes fixas (1, 2 e 3, uma rodada para cada), então uma falha se repete sempre igual. Além dos totais, o teste confere as reservas e se o livro não ficou cruzado, e exige mais de 100 negócios, para garantir que as ordens realmente se encontraram.
- Os exemplos dos documentos viraram testes: o [exemplo completo](como-funciona-a-bolsa.md#7-exemplo-completo-uma-compra-encontrando-vendas), o livro de ofertas e o ranking do README e a mensagem de saldo insuficiente.
- GitHub Actions: o `.github/workflows/testes.yml` roda o `pytest` a cada push e a cada pull request, no Linux e no Windows, com Python 3.12, 3.13 e 3.14 (6 combinações). Uma combinação que falha não interrompe as outras. Ele usa as actions oficiais `actions/checkout@v5` e `actions/setup-python@v6`, com cache do pip.

Da Etapa 7:

- Robô próprio: o caçador de pechinchas, que faz o contrário do seguidor de tendência. A ideia de uma estratégia própria vem do PDF.
- Os robôs ficam em `bots/`, separados da API: `api.py` tem as chamadas à API, `robos.py` as quatro estratégias e `simulacao.py` a simulação. Eles não importam nada de `app/` e só falam com a API pela rede, como pede a separação em camadas.
- Os robôs usam o `httpx2`, que já estava no `requirements.txt` por causa dos testes, no lugar do `httpx` citado no plano. O uso é o mesmo, e não entrou dependência nova.
- A classe `Api` recebe o cliente HTTP pronto: na simulação, um `httpx2.Client` com o endereço do servidor; nos testes, o `TestClient`. Assim os testes dos robôs passam pela API de verdade sem subir o servidor.
- Dentro dos robôs, os preços são em centavos, como no resto do projeto. A conversão usa `round(reais * 100)`, e não `int`, porque `0.29 * 100` dá 28.999999999999996.
- Para um robô, ordem recusada (erro 400) é normal: o dinheiro ou as ações podem ter acabado. A `Api` devolve `None` e conta a recusa. Cancelar uma ordem que já foi executada também dá 400, e isso é ignorado.
- Os números de cada estratégia ficam em constantes no começo da classe: o aleatório vai até 3% acima ou abaixo do último preço, com 1 a 10 ações; o formador usa 1% de margem e 20 ações por oferta; o seguidor e o caçador olham os últimos 10 negócios de cada ação, mandam 10 ações e aceitam até 2% de folga; o caçador só age a partir de 1% de distância da média.
- Esses valores saíram de simulações com várias sementes. Com 2% de distância, o caçador quase não negociava, porque com o formador no livro o preço anda em passos de 0,5% a 1%. E olhando uma ação sorteada por rodada, em vez de todas, o seguidor e o caçador passavam boa parte da simulação parados, esperando a ação ter 10 negócios.
- O formador só refaz as ofertas de uma ação quando alguém negocia com ele nela. Refazendo tudo a cada mudança de preço, a simulação fazia quase o dobro de chamadas.
- Simulação: uma requisição por vez, como combinado para antes da tarefa 33. A ordem dos robôs é sorteada a cada rodada, e a `--semente` deixa a simulação repetível num banco novo. Padrão: 50 rodadas, com 6 aleatórios, 2 formadores, 2 seguidores e 2 caçadores, o que levou cerca de 20 segundos no Linux.
- O ranking do fim conta só os robôs da simulação, com a colocação contada entre eles e o empate dividido como na API. O `GET /ranking` continua com todos os investidores.
- No fim da simulação, ou no `Ctrl+C`, as ordens que os robôs deixaram no livro são canceladas, para não sobrar oferta de robô parado.
- Cada robô é um investidor novo, com `eh_bot` ligado e o nome da estratégia mais um número ("Aleatório 1", "Formador de mercado 2"). Os nomes se repetem entre simulações, e quem diferencia é o `id`.

## Pontos em aberto

Coisas que o plano não define e que precisam ser decididas na etapa indicada.

- **Migrações (Etapa 8):** o login precisa de campos novos em `usuarios` (nome de usuário e senha), mas o `create_all` não altera tabelas que já existem. Adotar o Alembic, que cria migrações para mudar as tabelas sem perder os dados, ou continuar apagando o `bolsa.db` quando um modelo muda?
- **Banco padrão (Etapa 8):** com o `docker compose up`, a API passa a usar o PostgreSQL. Fora do Docker, o padrão continua sendo o SQLite, mais simples para rodar e para os testes, ou tudo passa para o PostgreSQL?

## Lembretes

Etapa 8:

- O login vai precisar de campos novos em `usuarios` (ex.: nome de usuário e hash da senha), e `POST /ordens` deixa de receber o `usuario_id`.
- Sem token, as rotas protegidas devolvem 401 (é o critério da tarefa 32 da planilha). Com o login, `DELETE /ordens/{id}` passa a conferir se a ordem é de quem está logado.
- Concorrência (tarefa 33): mesmo com um só processo do uvicorn, as rotas rodam em várias threads. Hoje, duas ordens que chegam ao mesmo tempo podem ler os mesmos valores, e uma desfaz a conta da outra. Os dois cenários abaixo servem de teste para a correção (`SELECT ... FOR UPDATE` no PostgreSQL):
  - 40 compras simultâneas de 1 FOGU3 a R$ 500, de um investidor com R$ 10.000: as 40 foram aceitas (só cabiam 20). As ordens abertas somavam R$ 20.000, mas o `saldo_reservado` gravado ficou entre R$ 1.000 e R$ 1.500. Quando essas ordens fossem executadas, a reserva ficaria negativa e o banco recusaria o negócio.
  - 20 investidores comprando ao mesmo tempo a mesma venda de 5 ações: o negócio saiu uma vez só, porque as restrições do banco barraram o resto, mas numa das tentativas uma compra voltou com erro 500.
- Para o PostgreSQL, basta apontar a `DATABASE_URL` para o banco e instalar o driver (ex.: `psycopg`). Como o `create_all` não altera tabelas, mudar um modelo sem perder os dados vai exigir migração (ex.: Alembic).
- Os testes usam sempre um SQLite temporário (`tests/conftest.py`). O teste de concorrência da tarefa 33 vai precisar do PostgreSQL, que o GitHub Actions consegue subir junto com os testes (`services:` no workflow).
- Com o login, os robôs também vão precisar de senha e de token. Todas as chamadas deles estão em `bots/api.py`: o cadastro passa a criar a senha e pegar o token, e `enviar_ordem` deixa de mandar o `usuario_id`.
- Depois da tarefa 33, dá para rodar os robôs em paralelo, o que também serve de teste de carga para a concorrência. Hoje a simulação faz uma requisição por vez.
- Com o Docker, a simulação continua rodando de fora do contêiner, com o `--url` apontando para a API.

Etapa 9:

- Notícias aleatórias (tarefa 34): o critério da planilha é "uma notícia muda o comportamento dos robôs". Cada robô decide no próprio `jogar()`, em `bots/robos.py`, então é ali que ele passa a levar a notícia em conta.
- Candles (tarefa 35) e preços em tempo real (tarefa 36): uma simulação padrão gera mais de 200 negócios, o que basta para os dois, e o `--pausa` dá tempo de acompanhar.

Etapa 10:

- Colocar no README o selo (badge) do GitHub Actions, que mostra se os testes estão passando. Ele mostra o resultado da `main`, então só faz sentido depois do merge da `dev`.
- Para o GIF dos robôs negociando (tarefa 40), a simulação com `--pausa` dá tempo de gravar o livro mudando no navegador, ou o próprio terminal.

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

### Etapa 4: Motor de ordens (09/12/2026)

| Tarefa | Resultado |
|---|---|
| 12. Receber ordens | `POST /ordens` valida a ordem (quantidade e preço maiores que zero, senão erro 422) e, se não encontra contraparte, grava a ordem como `aberta`. |
| 13. Reservar dinheiro e ações | A compra trava quantidade × preço do saldo, e a venda trava as ações. Sem saldo ou sem ações livres, erro 400. |
| 14. Casamento simples | A ordem que chega procura o outro lado com preço compatível e fecha o negócio na hora. |
| 15. Prioridade preço-tempo | Vendas da mais barata para a mais cara e compras da mais cara para a mais barata; no empate, a mais antiga (menor `id`). |
| 16. Execução parcial | A compra de 10 atendida por 6 + 4 fica `executada`. Se sobrar quantidade, a ordem fica no livro como `parcial`. |
| 17. Liquidação | Dinheiro e ações trocam de mão pelo preço de quem estava no livro, e o comprador recebe de volta a diferença para o seu limite. |
| 18. Cancelar ordem | `DELETE /ordens/{id}` cancela a ordem aberta ou parcial e devolve o que estava reservado: o saldo volta ao valor de antes. |
| 19. Atualizar o preço da ação | Cada negócio grava o último preço da ação, que aparece em `GET /acoes`. |

Também entraram `GET /usuarios/{id}/ordens`, a regra de autonegociação e, no README, um exemplo de resposta de `POST /ordens`. As tabelas não mudaram, então o `bolsa.db` da Etapa 3 continua valendo.

Conferido pela API: o [exemplo completo](como-funciona-a-bolsa.md#7-exemplo-completo-uma-compra-encontrando-vendas) saiu com os mesmos números (a Ana paga R$ 119,40, recebe R$ 5,60 de volta, o Bruno recebe R$ 71,40, a Carla R$ 48,00 e o último preço fica em R$ 12,00), assim como a sobra que fica `parcial`, os cancelamentos, a autonegociação e as recusas 400, 404 e 422. Em 4.500 ordens e cancelamentos ao acaso, o total de dinheiro e de ações não mudou, as reservas bateram com as ordens abertas e o livro nunca ficou cruzado.

### Etapa 5: Consultas de mercado (09/12/2026)

| Tarefa | Resultado |
|---|---|
| 20. Livro de ofertas | `GET /acoes/{codigo}/livro` mostra as compras e as vendas que estão esperando, com as quantidades somadas por preço e o número de ordens em cada um. O livro do exemplo da seção 2 de [como-funciona-a-bolsa.md](como-funciona-a-bolsa.md#2-livro-de-ofertas-o-book) saiu igual, com os 9 a R$ 12,00 somando duas ordens. |
| 21. Histórico de negócios | `GET /acoes/{codigo}/negocios` lista os negócios do mais recente ao mais antigo, 20 por padrão ou quantos o `?limite=` pedir. |
| 22. Ranking | `GET /ranking` ordena os investidores pelo patrimônio. Conferido que ele muda quando os preços mudam: depois de um negócio que levou a MEME11 de R$ 1,99 para R$ 3,00, quem tinha 150 MEME11 passou à frente de quem tinha 50. |

Também entraram o `app/mercado.py`, a seção [Patrimônio e ranking](como-funciona-a-bolsa.md#8-patrimônio-e-ranking) e, no README, exemplos de resposta do livro e do ranking. As tabelas não mudaram, então o `bolsa.db` das etapas anteriores continua valendo.

Conferido pela API: a ordem parcial aparece no livro só com o que falta, a ordem executada ou cancelada sai dele, o patrimônio do ranking bate com o da carteira de cada investidor e quem empata divide a colocação. Os testes das Etapas 3 e 4 continuaram passando.

### Etapa 6: Testes (09/12/2026)

| Tarefa | Resultado |
|---|---|
| 23. Configurar o pytest | `pytest` roda sem erros na pasta do projeto. Os testes usam um banco SQLite temporário, recriado antes de cada teste, e o `bolsa.db` não é tocado. |
| 24. Testar o motor de ordens | 24 testes em `tests/test_motor.py`: casamento, prioridade de preço e de tempo, execução parcial, diferença devolvida, falta de saldo e de ações, cancelamento e autonegociação. |
| 25. Teste da regra de ouro | `tests/test_regra_de_ouro.py` envia 500 ordens ao acaso, três vezes, com sementes diferentes, e confere que o total de dinheiro e de ações não mudou. |
| 26. Testar a API | 30 testes em `tests/test_api.py`, com o `TestClient`: cadastro, carteira, ordens, cancelamento, livro de ofertas, histórico, ranking e os erros 400, 404 e 422. |

Também entraram o `pytest.ini`, o GitHub Actions e, no README, a seção [Como rodar os testes](../README.md#como-rodar-os-testes). O pytest e o `httpx2` foram para o `requirements.txt`. As tabelas não mudaram, então o `bolsa.db` das etapas anteriores continua valendo.

Conferido: os 57 testes passam com Python 3.12, 3.13 e 3.14, em cerca de 13 segundos. Para ver se os testes pegam erros de verdade, o motor foi estragado de cinco jeitos, um de cada vez: sem devolver a diferença ao comprador, pagando ao vendedor o limite do comprador, perdendo uma ação no cancelamento, invertendo a prioridade de tempo e deixando passar a autonegociação. Nos cinco casos, algum teste falhou.

### Etapa 7: Robôs (09/12/2026)

| Tarefa | Resultado |
|---|---|
| 27. Robô aleatório | `Aleatorio`, em `bots/robos.py`: cria o próprio investidor e manda ordens ao acaso pela API, com o `httpx2`. Com quatro robôs aleatórios sozinhos, os negócios começam nas primeiras rodadas e os preços mudam. |
| 28. Robô formador de mercado | `FormadorDeMercado`: compra 1% abaixo e venda 1% acima do último preço, em todas as ações. Em 6 simulações completas, conferindo cada ação depois de cada rodada (2.400 conferências), nenhum livro ficou sem um dos lados. |
| 29. Robô seguidor de tendência | `SeguidorDeTendencia`: com o preço subindo, compra; com o preço caindo, vende. Conferido com negócios montados de propósito, nos dois sentidos. |
| 30. Simulação com ranking | `python -m bots.simulacao`, com as opções pelo `argparse`. Termina mostrando os preços, o ranking dos robôs, quem ganhou e o resultado médio de cada estratégia. |

Também entraram o caçador de pechinchas (o robô próprio), os testes dos robôs em `tests/test_robos.py`, a seção [Robôs investidores](como-funciona-a-bolsa.md#9-robôs-investidores) e, no README, como rodar a simulação. A API e as tabelas não mudaram, então o `bolsa.db` das etapas anteriores continua valendo.

Conferido: os 79 testes passam com Python 3.12, 3.13 e 3.14. Os robôs foram estragados de oito jeitos, um de cada vez: seguidor invertido, caçador invertido, formador que nunca refaz as ofertas, formador com a margem errada, aleatório que não cancela a ordem antiga, negócios lidos na ordem errada, simulação que não limpa o livro e ranking sem empate. Nos oito casos, algum teste falhou. Em 7 simulações com as opções padrão (sementes 1 a 6 e 42), o formador de mercado ganhou 6 e o seguidor de tendência, 1.
