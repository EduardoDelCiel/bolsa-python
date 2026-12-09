# Como funciona a bolsa

Aqui estão as regras que o simulador segue. Elas são a base do motor de ordens, em [app/motor.py](../app/motor.py), e das consultas de mercado, em [app/mercado.py](../app/mercado.py).

> Os exemplos usam a PAOQ3 (Padaria Quântica), uma das empresas da bolsa. A lista completa está no [README](../README.md#empresas-da-bolsa).

Resumindo: quem quer comprar diz quanto aceita pagar, quem quer vender diz quanto aceita receber, e a bolsa junta os dois quando os preços batem.

## 1. Ordem

Uma **ordem** é um pedido de compra ou de venda de uma ação. Toda ordem tem:

| Campo | Exemplo |
|---|---|
| Ação | PAOQ3 |
| Lado | compra ou venda |
| Quantidade | 10 ações |
| Preço limite | R$ 12,50 |

### Ordem limitada

No simulador, toda ordem é **limitada**:

- na **compra**, o preço limite é o **máximo** que a pessoa aceita pagar;
- na **venda**, é o **mínimo** que a pessoa aceita receber.

"Compro 10 PAOQ3 por até R$ 12,50" quer dizer: pago R$ 12,50 ou menos, nunca mais.

Não existe ordem "a mercado" (comprar pelo preço que estiver): o preço limite é sempre obrigatório.

## 2. Livro de ofertas (o "book")

As ordens que ainda não foram atendidas ficam esperando no **livro de ofertas** da ação. O livro tem dois lados:

- **compras**, do maior preço para o menor (quem paga mais fica no topo);
- **vendas**, do menor preço para o maior (quem cobra menos fica no topo).

Exemplo de livro da PAOQ3, com as quantidades somadas por preço:

| Qtd | Compra (R$) | Venda (R$) | Qtd |
|---:|---:|---:|---:|
| 8 | 11,50 | 11,90 | 6 |
| 5 | 11,20 | 12,00 | 9 |
| | | 12,80 | 10 |

Os 9 a R$ 12,00, por exemplo, são duas ordens somadas (4 da Carla e 5 do Davi), como mostra o [exemplo completo](#7-exemplo-completo-uma-compra-encontrando-vendas). Na API, esse livro sai em `GET /acoes/PAOQ3/livro`, que também diz quantas ordens há em cada preço ([exemplo de resposta no README](../README.md#rotas-da-api)).

- **Melhor compra** (em inglês, *bid*): R$ 11,50, o máximo que alguém aceita pagar agora.
- **Melhor venda** (*ask*): R$ 11,90, o mínimo que alguém aceita receber agora.

### Spread

**Spread** é a distância entre a melhor venda e a melhor compra: R$ 11,90 − R$ 11,50 = **R$ 0,40**.

Enquanto houver spread, nenhum negócio sai: quem mais paga ainda oferece menos do que o vendedor mais barato pede. O negócio só acontece quando chega uma ordem que cruza esse espaço, como uma compra a R$ 11,90 ou mais.

Spread pequeno indica um mercado com muita gente negociando. O robô formador de mercado (Etapa 7) vive disso: oferece compra um pouco abaixo e venda um pouco acima do preço, e ganha a diferença.

## 3. Casamento: quando sai um negócio

Um negócio acontece quando **preço de compra ≥ preço de venda**.

Quando uma ordem nova chega, ela é comparada com o **outro lado** do livro: uma compra procura vendas, e uma venda procura compras.

```mermaid
flowchart TD
    A[Nova ordem] --> B{Tem dinheiro ou ações livres suficientes?}
    B -- não --> X[Ordem recusada]
    B -- sim --> S{Casaria com uma ordem do próprio investidor?}
    S -- sim --> X
    S -- não --> C[Reserva o dinheiro ou as ações]
    C --> D{Existe ordem do outro lado com preço compatível?}
    D -- sim --> E[Fecha negócio com a melhor delas]
    E --> F{A ordem nova ainda tem quantidade?}
    F -- sim --> D
    F -- não --> G[Ordem executada]
    D -- não --> H[O que sobrou fica esperando no livro]
```

### Prioridade preço-tempo

Quando várias ordens do outro lado servem, quem é atendido primeiro é decidido assim:

1. **Preço:** a venda mais barata (ou a compra mais cara) vem primeiro.
2. **Tempo:** no empate de preço, quem chegou antes.

A venda a R$ 11,90 é atendida antes da venda a R$ 12,00. Entre duas vendas a R$ 12,00, a mais antiga vai primeiro.

### Preço do negócio

O negócio sai pelo preço da ordem que **já estava esperando** no livro, e não pelo da ordem que acabou de chegar:

- um comprador chega aceitando pagar até R$ 12,50 e encontra uma venda a R$ 12,00: o negócio sai a **R$ 12,00**, ele paga menos que o limite e a diferença volta para ele;
- um vendedor chega aceitando receber no mínimo R$ 11,00 e encontra uma compra a R$ 11,50: o negócio sai a **R$ 11,50**, e ele recebe mais que o mínimo.

Quem estava esperando recebe exatamente o preço que pediu; quem chegou depois pode sair ganhando, pagando menos (ou recebendo mais) do que o próprio limite.

### Execução parcial

Uma ordem pode ser atendida aos poucos, por várias outras: uma compra de 10 ações pode ser atendida por uma venda de 6 e outra de 4. Ao longo da vida, a ordem passa por estes status:

| Status | Quando |
|---|---|
| `aberta` | Ainda não teve nenhum negócio |
| `parcial` | Já teve negócio, mas ainda falta quantidade |
| `executada` | Toda a quantidade foi negociada |
| `cancelada` | O dono cancelou antes de terminar |

Cancelar uma ordem `parcial` cancela só o que falta; o que já foi negociado continua valendo.

## 4. Reserva

Assim que a ordem é enviada, o que ela pode gastar fica **travado**:

- **compra:** trava quantidade × preço limite em dinheiro (10 × R$ 12,50 = R$ 125,00);
- **venda:** trava as ações (10 PAOQ3).

O que está travado não pode ser usado em outra ordem: ninguém gasta o mesmo dinheiro duas vezes, nem vende a mesma ação duas vezes. Se a pessoa não tiver saldo (ou ações) **livre** suficiente, a ordem é recusada.

A reserva é liberada quando a ordem:

- é **executada**: o que foi pago sai, e a sobra (quando o negócio sai abaixo do limite) volta para o saldo livre;
- é **cancelada**: o que estava travado para a parte que faltava volta para o saldo livre.

## 5. Sem autonegociação

Ninguém fecha negócio consigo mesmo: a compra da Ana não casa com a venda da própria Ana.

Se, seguindo a prioridade preço-tempo, a ordem nova chegaria numa ordem da própria Ana, ela é **recusada** (erro 400) e nada acontece: nem reserva, nem negócio com os outros investidores. Para enviar essa ordem, a Ana cancela antes a ordem antiga. Assim o livro nunca fica com uma compra mais cara que uma venda.

Exemplo: a Ana tem uma venda de 5 PAOQ3 a R$ 12,00 no livro e, antes dela na fila, só está a venda do Bruno: 6 ações a R$ 11,90.

- Uma compra de 10 a R$ 12,50 da Ana levaria as 6 do Bruno e depois chegaria na venda dela mesma: é recusada.
- Uma compra de 6 a R$ 12,50 é atendida inteira pelo Bruno antes de chegar na venda dela: passa normalmente.

## 6. Regra de ouro

O sistema **nunca cria nem destrói** dinheiro ou ações. Em cada negócio, o dinheiro sai do comprador e entra no vendedor, e as ações fazem o caminho contrário. A soma total de dinheiro e de ações tem que ser a mesma antes e depois de qualquer negócio. Um teste automatizado confere essa regra com centenas de ordens ao acaso ([tests/test_regra_de_ouro.py](../tests/test_regra_de_ouro.py)).

## 7. Exemplo completo: uma compra encontrando vendas

Lado das vendas do livro da PAOQ3 (o mesmo livro da seção 2, agora ordem por ordem):

| Ordem | Investidor | Preço | Qtd | Chegou às |
|---|---|---:|---:|---|
| V1 | Bruno | R$ 11,90 | 6 | 10:02 |
| V2 | Carla | R$ 12,00 | 4 | 10:01 |
| V3 | Davi | R$ 12,00 | 5 | 10:03 |
| V4 | Eva | R$ 12,80 | 10 | 10:04 |

No lado das compras estão o Fábio (8 a R$ 11,50) e a Gabi (5 a R$ 11,20).

**A Ana envia uma compra de 10 PAOQ3 por até R$ 12,50.**

1. R$ 125,00 (10 × R$ 12,50) ficam reservados no saldo da Ana.
2. A venda mais barata é a V1, do Bruno. Como R$ 11,90 ≤ R$ 12,50, sai um negócio de **6 ações a R$ 11,90** (R$ 71,40). Faltam 4.
3. V2 e V3 empatam em R$ 12,00, mas a da Carla chegou antes (10:01). Sai um negócio de **4 ações a R$ 12,00** (R$ 48,00) e a compra da Ana termina.
4. A ordem da Ana fica `executada`, assim como V1 e V2. V3 e V4 continuam no livro sem mudança.
5. A Ana pagou R$ 119,40 e tinha reservado R$ 125,00, então **R$ 5,60 voltam** para o saldo livre dela.
6. O último preço da PAOQ3 passa a ser **R$ 12,00**, o preço do negócio mais recente.

Conferindo a regra de ouro:

| Investidor | Dinheiro | Ações PAOQ3 |
|---|---:|---:|
| Ana | − R$ 119,40 | + 10 |
| Bruno | + R$ 71,40 | − 6 |
| Carla | + R$ 48,00 | − 4 |
| **Soma** | **R$ 0,00** | **0** |

Depois do negócio, a melhor compra é R$ 11,50 (Fábio) e a melhor venda é R$ 12,00 (Davi): o spread passa a ser R$ 0,50.

Esses números também são conferidos por um teste automatizado, o `test_exemplo_completo_da_documentacao`, em [tests/test_motor.py](../tests/test_motor.py).

### E se sobrar quantidade?

Se a Ana tivesse pedido **20 ações por até R$ 12,00**, ela levaria 6 do Bruno, 4 da Carla e 5 do Davi: 15 ações, por R$ 179,40. A venda da Eva (R$ 12,80) passa do limite, então as **5 restantes ficam no livro** como uma compra a R$ 12,00, com status `parcial`.

Dos R$ 240,00 reservados (20 × R$ 12,00), R$ 179,40 foram pagos, R$ 0,60 voltam para o saldo livre (as 6 ações do Bruno saíram R$ 0,10 mais baratas que o limite) e **R$ 60,00 continuam travados** para as 5 ações que faltam.

## 8. Patrimônio e ranking

O **patrimônio** de um investidor é o dinheiro (livre e reservado) mais as ações (livres e reservadas) pelo último preço. O **ranking** lista todos os investidores, pessoas e robôs, do maior para o menor patrimônio. Quem empata divide a colocação.

Como o último preço vale para todo mundo, um negócio muda o patrimônio até de quem não negociou. No exemplo completo, a PAOQ3 foi de R$ 12,50 para R$ 12,00, e quem tinha 100 ações e ficou parado perdeu R$ 50,00 (de R$ 28.193 para R$ 28.143). A Ana pagou R$ 11,90 em 6 ações que agora valem R$ 12,00 e ficou R$ 0,60 acima disso, em 1º lugar; o Bruno, que vendeu essas 6 ações, ficou R$ 0,60 abaixo, em último.

Isso também quer dizer que basta um negócio, mesmo de 1 ação, para mudar o preço que vale para todos. Um preço muito fora da realidade mexe no ranking até o próximo negócio. O simulador aceita isso, como num mercado de verdade com pouco movimento, e os robôs ([seção 9](#9-robôs-investidores)) negociam perto do último preço.

## 9. Robôs investidores

Os robôs são investidores como os outros: cada um começa com R$ 10.000 e 100 ações de cada empresa, segue as mesmas regras (ordem limitada, reserva, sem autonegociação) e aparece no ranking. A diferença é que eles decidem sozinhos, cada um com uma estratégia, em [bots/robos.py](../bots/robos.py). Como rodar a simulação está no [README](../README.md#como-rodar-os-robôs).

- **Aleatório:** compra ou vende ao acaso de 1 a 10 ações, com preço até 3% acima ou abaixo do último. Às vezes a ordem casa na hora, às vezes fica no livro esperando. Antes de mandar uma ordem nova numa ação, ele cancela a que tinha nessa ação, para não negociar consigo mesmo.
- **Formador de mercado:** deixa no livro, em todas as ações, uma compra 1% abaixo e uma venda 1% acima do último preço, de 20 ações cada. Assim o livro sempre tem ofertas dos dois lados. Quando alguém negocia com ele, ele refaz as duas ofertas daquela ação em volta do novo último preço.
- **Seguidor de tendência:** olha os últimos 10 negócios de cada ação e compara a média dos 5 mais recentes com a dos 5 anteriores. Fica com a ação em que a diferença é maior: se o preço vem subindo, compra 10 ações; se vem caindo, vende 10.
- **Caçador de pechinchas:** faz o contrário. Procura a ação em que o último preço está mais longe da média dos últimos 10 negócios, desde que a distância seja de pelo menos 1%. Se o preço está abaixo da média, compra, apostando que ele volta; se está acima, vende.

O seguidor e o caçador querem o negócio na hora: aceitam pagar até 2% acima do último preço, ou vender até 2% abaixo, e o negócio sai pelo preço de quem estava esperando no livro. O que não sai fica no livro só até a vez seguinte do robô, quando ele cancela a ordem.

### Quem ganha com o spread

Com a PAOQ3 a R$ 12,50, o formador oferece compra a R$ 12,37 e venda a R$ 12,63. Se um robô aleatório compra dele a R$ 12,63, o último preço vai para R$ 12,63, e o formador refaz as ofertas: compra a R$ 12,50 e venda a R$ 12,76. Se depois outro robô vende para ele a R$ 12,50, o formador recomprou por R$ 12,50 a ação que tinha vendido por R$ 12,63. Ganhou R$ 0,13 por ação sem precisar adivinhar para onde o preço ia.

Quem paga essa diferença é quem quer o negócio na hora, como o seguidor e o caçador. Para ganhar, eles precisam acertar a direção do preço por mais do que o spread. Por isso o formador costuma ficar em primeiro: em 7 simulações de teste, com as opções padrão e sementes de 1 a 6 e 42, ele ganhou 6.

Todos os robôs começam com as mesmas ações, então uma alta ou uma queda geral dos preços mexe igual com todos. O que separa um robô do outro no ranking é o que cada um negociou.

### Seguidor contra caçador

Os dois olham os mesmos negócios e costumam discordar. Se a PAOQ3 negociou nove vezes a R$ 12,50 e a última a R$ 12,90, o seguidor vê o preço subindo e compra. Já o caçador vê o último preço 2,9% acima da média (R$ 12,54) e vende. Esse caso é um dos testes dos robôs, em [tests/test_robos.py](../tests/test_robos.py).

## Glossário

| Termo | Significado |
|---|---|
| Ação | Uma fração de uma empresa. Aqui, de empresas inventadas. |
| Código (*ticker*) | Identificador da ação, como PAOQ3. Na B3, o número final indica o tipo do papel: 3 = ordinária (ON), 4 = preferencial (PN), 11 = units e fundos. |
| Ordem | Pedido de compra ou de venda, com quantidade e preço limite. |
| Lado | Se a ordem é de compra ou de venda. |
| Preço limite | O máximo que o comprador paga ou o mínimo que o vendedor recebe. |
| Livro de ofertas (*book*) | As ordens que estão esperando, separadas em compras e vendas. |
| Melhor compra / melhor venda | O topo de cada lado do livro (em inglês, *bid* e *ask*). |
| Spread | Melhor venda − melhor compra. |
| Contraparte | A ordem do outro lado com quem o negócio é fechado. |
| Negócio | Uma compra e uma venda que casaram; tem preço, quantidade e horário. |
| Liquidação | Passar o dinheiro e as ações entre comprador e vendedor. Aqui é na hora; na B3 leva dois dias úteis (D+2). |
| Último preço | Preço do negócio mais recente da ação. |
| Posição | Quantas ações de uma empresa o investidor tem. |
| Carteira | O dinheiro e as ações de um investidor. |
| Patrimônio | Dinheiro + ações × último preço, contando também o que está reservado em ordens. É o que ordena o ranking. |
| Formador de mercado | Quem deixa ofertas dos dois lados do livro e ganha com o spread. |
| Robô | Investidor automático: um programa que negocia pela API seguindo uma estratégia. |
