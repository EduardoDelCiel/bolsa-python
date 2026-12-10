# Anotações

Minhas anotações do projeto: o que já decidi, o que ainda falta decidir e lembretes para as próximas etapas.

O plano completo está fora do repositório, num PDF (*Bolsa Fictícia - Estruturação do Projeto*) e numa planilha (*Bolsa Fictícia - Passo a Passo*, com as 40 tarefas divididas em 10 etapas). Faço uma etapa por vez, na ordem da planilha, e desenvolvo na branch `dev`. A página do repositório mostra o README da `main`, então o que está na `dev` só aparece lá depois do merge.

## Onde parei

A Etapa 7 (robôs) está pronta. A próxima é a Etapa 8: PostgreSQL com Docker, login com JWT e concorrência. Antes de começar, preciso decidir os dois [pontos em aberto](#pontos-em-aberto).

## Decisões

### Dinheiro

- No banco, dinheiro fica sempre em centavos, como inteiro (R$ 12,50 = 1250). Nada de float: 0,1 + 0,2 dá 0,30000000000000004.
- A API fala em reais (`12.50`, com no máximo duas casas) e converte na entrada e na saída. O preço chega como `Decimal`, então a conversão é exata.
- Os robôs recebem o preço como float no JSON e convertem com `round(reais * 100)`, porque `0.29 * 100` dá 28.999999999999996.

### Ordens e motor

- Só existe ordem limitada, sem ordem a mercado.
- O motor (`app/motor.py`) não sabe nada de HTTP. Ele confere tudo antes de mexer no banco, então uma ordem recusada não deixa rastro, e grava cada ordem num commit só (reserva, negócios e liquidação juntos).
- Autonegociação: se a ordem nova chegaria numa ordem do mesmo investidor, ela é recusada com erro 400. Para enviar, é preciso cancelar a antiga antes. Se as ordens dos outros atendem a ordem nova inteira antes, ela passa. Assim o livro nunca fica com compra mais cara que venda.
- O desempate por tempo usa o `id` da ordem, porque duas ordens podem ter o mesmo `criada_em`.
- Até ter login, `DELETE /ordens/{id}` cancela só pelo id, sem conferir quem é o dono. Numa ordem cancelada, `quantidade_restante` mostra quanto foi cancelado.
- Preço fora da realidade: deixei como está. Um negócio de 1 ação a um preço absurdo muda o patrimônio de todo mundo até o próximo negócio. Os robôs, pelo menos, sempre negociam perto do último preço.

### Carteira e ranking

- Investidor novo começa com R$ 10.000 e 100 ações de cada empresa, o que dá patrimônio de R$ 28.193. Esses números ficam em `app/carteira.py`.
- O patrimônio conta também o que está reservado em ordens. Senão, ele cairia toda vez que alguém mandasse uma ordem.
- O ranking usa a mesma função `patrimonio()` da carteira, em Python, para os dois sempre baterem. Com 2.000 investidores, respondeu em menos de meio segundo. Quem empata divide a colocação (1, 2, 2, 4...).
- O campo do ranking se chama `colocacao`, para não confundir com posição, que aqui é quantas ações de uma empresa o investidor tem.

### Banco

- Por enquanto, SQLite: o arquivo `bolsa.db`, ou o banco da variável `DATABASE_URL`. As regras do [modelo de dados](modelo-de-dados.md) também são restrições no banco.
- Quando o servidor sobe, ele cria as tabelas que faltam e cadastra as empresas que faltam, sem mexer no último preço das que já existem.
- Ainda não tem migração. Se uma tabela mudar, é preciso apagar o `bolsa.db`.
- Os horários (`criada_em` e `executado_em`) são UTC e saem no JSON com "Z" no fim.

### Testes

- Basta rodar `pytest` na pasta do projeto. Cada teste começa com um banco SQLite temporário e zerado, e o `bolsa.db` não é tocado.
- O banco dos testes é um arquivo, e não SQLite em memória, porque o `TestClient` roda a API em outra thread, que enxergaria outro banco.
- No banco dos testes, o journal fica em memória e o SQLite não espera o disco a cada commit. Como o banco é jogado fora no fim, isso não tem risco e deixa os testes bem mais rápidos, principalmente no Windows.
- O teste da regra de ouro sorteia as ordens com sementes fixas, para uma falha sempre se repetir do mesmo jeito.
- O GitHub Actions roda os testes a cada push, no Linux e no Windows, com Python 3.12, 3.13 e 3.14.

### Robôs

- Ficam em `bots/` e só falam com a API pela rede, sem importar nada de `app/`. Usam o `httpx2` (a continuação do `httpx`), que já estava instalado por causa dos testes.
- A classe `Api` recebe o cliente HTTP pronto. Nos testes, recebe o `TestClient`, e dá para testar os robôs sem subir o servidor.
- O quarto robô, o caçador de pechinchas, foi a estratégia que eu escolhi. O PDF sugeria inventar uma.
- Os números de cada estratégia ficam em constantes no começo da classe. Fui ajustando com simulações: com 2% de distância da média, o caçador quase não negociava, então ficou 1%.
- O formador de mercado só refaz as ofertas de uma ação quando alguém negocia com ele nela.
- A simulação faz uma requisição por vez, até a concorrência ser resolvida na Etapa 8. No fim, ela cancela as ordens que os robôs deixaram no livro. O ranking do fim conta só os robôs daquela simulação.

## Pontos em aberto

- **Migrações (Etapa 8):** o login precisa de campos novos em `usuarios`, e o `create_all` não altera tabelas que já existem. Uso o Alembic, que muda as tabelas sem perder os dados, ou continuo apagando o `bolsa.db`?
- **Banco padrão (Etapa 8):** com o Docker, a API passa a usar o PostgreSQL. Fora do Docker, continuo com o SQLite, que é mais simples para rodar e testar, ou passo tudo para o PostgreSQL?

## Lembretes

### Etapa 8

- Login: campos novos em `usuarios` (nome de usuário e hash da senha). `POST /ordens` deixa de receber o `usuario_id`, as rotas protegidas devolvem 401 sem token e o cancelamento passa a conferir o dono da ordem.
- Os robôs também vão precisar de senha e token. Tudo o que eles chamam está em `bots/api.py`.
- Concorrência (tarefa 33): as rotas rodam em várias threads, e duas ordens ao mesmo tempo podem estragar as contas. Estes dois casos servem para conferir a correção (com `SELECT ... FOR UPDATE` no PostgreSQL):
  - 40 compras simultâneas de 1 FOGU3 a R$ 500, de quem tem R$ 10.000: as 40 foram aceitas, mas só cabiam 20, e a reserva ficou errada.
  - 20 compras ao mesmo tempo na mesma venda de 5 ações: o negócio saiu uma vez só, mas uma das compras voltou com erro 500.
- Esse teste vai precisar do PostgreSQL. O GitHub Actions consegue subir o banco junto com os testes (`services:` no workflow).
- Depois disso, dá para rodar os robôs em paralelo, o que também serve de teste de carga.
- Com o Docker, a simulação continua rodando de fora do contêiner, com o `--url`.

### Etapa 9

- Notícias: cada robô decide no próprio `jogar()`, em `bots/robos.py`. É ali que ele passa a levar a notícia em conta.
- Candles e tempo real: uma simulação padrão gera mais de 200 negócios, e o `--pausa` dá tempo de acompanhar.

### Etapa 10

- Colocar no README o selo do GitHub Actions, que mostra se os testes passam. Ele mostra o resultado da `main`, então só depois do merge.
- Para o GIF dos robôs negociando, rodar a simulação com `--pausa`.

## Histórico

- **04/12/2026:** Etapas 1 e 2. Repositório e ambiente, estudo das regras da bolsa ([como-funciona-a-bolsa.md](como-funciona-a-bolsa.md)), empresas, modelo de dados e rotas.
- **08/12/2026:** Etapa 3. FastAPI, banco, cadastro de empresas e investidores, e carteira.
- **09/12/2026:** Etapas 4 a 7. Motor de ordens, livro de ofertas, histórico e ranking, testes com GitHub Actions e robôs.
- **10/12/2026:** revisão, sem funcionalidade nova. Corrigi o erro 500 com id grande demais, os horários sem fuso, a `--pausa` aceitando `nan` e o formador refazendo ofertas à toa. Também deixei os testes mais rápidos e enxuguei a documentação.
