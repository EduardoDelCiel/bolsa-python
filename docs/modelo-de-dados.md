# Modelo de dados

As cinco tabelas do banco e como elas se ligam. Todo valor em dinheiro fica em **centavos, como número inteiro** (R$ 12,50 = 1250).

## Diagrama

```mermaid
erDiagram
    usuarios ||--o{ posicoes : "tem"
    acoes ||--o{ posicoes : "está em"
    usuarios ||--o{ ordens : "envia"
    acoes ||--o{ ordens : "recebe"
    acoes ||--o{ negocios : "tem"
    ordens ||--o{ negocios : "ordem de compra"
    ordens ||--o{ negocios : "ordem de venda"

    usuarios {
        int id PK
        string nome
        int saldo "centavos, livre"
        int saldo_reservado "centavos, travado em ordens"
        bool eh_bot
    }
    acoes {
        int id PK
        string codigo UK "ex.: PAOQ3"
        string nome
        int ultimo_preco "centavos"
    }
    posicoes {
        int id PK
        int usuario_id FK
        int acao_id FK
        int quantidade "livre"
        int quantidade_reservada "travada em ordens"
    }
    ordens {
        int id PK
        int usuario_id FK
        int acao_id FK
        string lado "compra ou venda"
        int preco "centavos, preço limite"
        int quantidade
        int quantidade_restante
        string status "aberta, parcial, executada ou cancelada"
        datetime criada_em
    }
    negocios {
        int id PK
        int acao_id FK
        int ordem_compra_id FK
        int ordem_venda_id FK
        int preco "centavos"
        int quantidade
        datetime executado_em
    }
```

Como ler: `||--o{` é uma relação de **um para muitos**. Um usuário pode ter várias posições e várias ordens. Uma ordem pode aparecer em vários negócios, por causa da execução parcial.

## Tabelas

### usuarios

Os investidores, pessoas e robôs.

| Campo | Tipo | Regra | Para que serve |
|---|---|---|---|
| `id` | inteiro | chave primária | Identifica o investidor |
| `nome` | texto | obrigatório | Nome que aparece no ranking |
| `saldo` | inteiro (centavos) | ≥ 0 | Dinheiro livre para novas ordens |
| `saldo_reservado` | inteiro (centavos) | ≥ 0 | Dinheiro travado em ordens de compra abertas |
| `eh_bot` | booleano | padrão: falso | Diz se o investidor é um robô |

### acoes

As empresas da bolsa (lista no [README](../README.md#empresas-da-bolsa)).

| Campo | Tipo | Regra | Para que serve |
|---|---|---|---|
| `id` | inteiro | chave primária | Identifica a ação |
| `codigo` | texto | único | Código da ação, ex.: PAOQ3 |
| `nome` | texto | obrigatório | Nome da empresa, ex.: Padaria Quântica S.A. |
| `ultimo_preco` | inteiro (centavos) | > 0 | Preço do negócio mais recente; começa com o preço inicial |

### posicoes

Quantas ações de cada empresa cada investidor tem. Há um registro por usuário e ação: o par (`usuario_id`, `acao_id`) é único.

| Campo | Tipo | Regra | Para que serve |
|---|---|---|---|
| `id` | inteiro | chave primária | Identifica a posição |
| `usuario_id` | inteiro | → `usuarios.id` | Dono das ações |
| `acao_id` | inteiro | → `acoes.id` | Qual ação |
| `quantidade` | inteiro | ≥ 0 | Ações livres para vender |
| `quantidade_reservada` | inteiro | ≥ 0 | Ações travadas em ordens de venda abertas |

### ordens

Os pedidos de compra e venda.

| Campo | Tipo | Regra | Para que serve |
|---|---|---|---|
| `id` | inteiro | chave primária | Identifica a ordem e marca a ordem de chegada |
| `usuario_id` | inteiro | → `usuarios.id` | Quem enviou |
| `acao_id` | inteiro | → `acoes.id` | Qual ação |
| `lado` | texto | `compra` ou `venda` | Se é compra ou venda |
| `preco` | inteiro (centavos) | > 0 | Preço limite |
| `quantidade` | inteiro | > 0 | Quantidade pedida |
| `quantidade_restante` | inteiro | entre 0 e `quantidade` | Quanto ainda falta negociar |
| `status` | texto | `aberta`, `parcial`, `executada` ou `cancelada` | Situação da ordem |
| `criada_em` | data e hora | obrigatório | Quando a ordem chegou |

### negocios

Cada negócio fechado. É a base do histórico e, mais tarde, dos gráficos.

| Campo | Tipo | Regra | Para que serve |
|---|---|---|---|
| `id` | inteiro | chave primária | Identifica o negócio |
| `acao_id` | inteiro | → `acoes.id` | Ação negociada |
| `ordem_compra_id` | inteiro | → `ordens.id` | Ordem do comprador |
| `ordem_venda_id` | inteiro | → `ordens.id` | Ordem do vendedor |
| `preco` | inteiro (centavos) | > 0 | Preço do negócio (o da ordem que já estava no livro) |
| `quantidade` | inteiro | > 0 | Quantas ações mudaram de dono |
| `executado_em` | data e hora | obrigatório | Quando o negócio fechou |

## Por que o modelo é assim

- **Centavos no banco, reais na API.** O banco só guarda inteiros. A API recebe e devolve reais (12.50) e faz a conversão na entrada e na saída.
- **Livre e reservado em colunas separadas.** `saldo` e `quantidade` guardam o que está livre; `saldo_reservado` e `quantidade_reservada`, o que está travado em ordens.
  - Enviar uma ordem passa o valor do livre para o reservado, e cancelar devolve.
  - Num negócio, o dinheiro sai do reservado do comprador e entra no livre do vendedor; as ações fazem o caminho contrário. A sobra da reserva volta para o livre do comprador.
  - Como as colunas não podem ficar negativas, o próprio banco recusa gastar o que não existe. É uma segunda proteção, além do código.
- **Uma posição por usuário e ação.** Se alguém comprar uma ação que ainda não tem, a posição é criada na hora.
- **O `id` da ordem marca a chegada.** O `id` cresce a cada ordem nova, então desempata ordens com o mesmo preço. O `criada_em` guarda o horário, mas duas ordens podem chegar no mesmo instante.
- **`status` junto com `quantidade_restante`.** Um quase sempre dá para deduzir do outro, mas guardar o `status` deixa as consultas simples: o livro de ofertas são as ordens `aberta` ou `parcial`.
- **Comprador e vendedor vêm das ordens.** O negócio aponta para as duas ordens; quem comprou e quem vendeu sai de um JOIN com `ordens`, sem repetir dados.

## Contas que saem do modelo

- **Patrimônio** de um investidor: `saldo` + `saldo_reservado` + a soma, em cada ação, de (`quantidade` + `quantidade_reservada`) × `ultimo_preco`.
- **Regra de ouro:** enquanto acontecem ordens e negócios, estas duas somas não podem mudar:
  - dinheiro: `saldo + saldo_reservado` de todos os usuários;
  - ações: `quantidade + quantidade_reservada` de todas as posições, para cada ação.

  Só o cadastro de um investidor novo aumenta esses totais.
