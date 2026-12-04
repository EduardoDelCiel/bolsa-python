# Bolsa Fictícia

Simulador de bolsa de valores com empresas inventadas, feito em Python.

> 🚧 **Em desenvolvimento.** A Etapa 1 (Preparação) está concluída; a próxima é a Etapa 2 (Planejamento). Veja o [progresso](#progresso).

## Sobre o projeto

Investidores, pessoas e robôs, recebem dinheiro fictício e enviam ordens de compra e venda de ações de empresas inventadas. O sistema casa essas ordens como uma bolsa de verdade: os preços sobem e descem conforme a oferta e a procura, e um ranking mostra quem está ganhando.

O foco do projeto é o **back-end**: API REST, modelagem de banco de dados, regras de negócio, transações e testes automatizados.

## Funcionalidades planejadas

Versão mínima (MVP):

- Cadastro de investidores, que começam com saldo inicial (ex.: R$ 10.000) e algumas ações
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
| Sem autonegociação | Ninguém fecha negócio consigo mesmo. |

**Regra de ouro:** o sistema nunca cria nem destrói dinheiro ou ações. A soma total antes e depois de qualquer negócio tem que ser a mesma.

A explicação completa, com livro de ofertas, spread e um exemplo de casamento do começo ao fim, está em [docs/como-funciona-a-bolsa.md](docs/como-funciona-a-bolsa.md).

## Tecnologias previstas

| Tecnologia | Para que serve |
|---|---|
| Python 3.12+ | Linguagem do projeto |
| FastAPI | API REST, com documentação interativa em `/docs` |
| SQLAlchemy | Acesso ao banco de dados com classes Python (ORM) |
| SQLite e PostgreSQL | Banco de dados: SQLite para começar, PostgreSQL na versão final |
| Pydantic | Validação dos dados que chegam na API |
| pytest | Testes automatizados |
| httpx | Robôs chamando a API como se fossem usuários |
| Docker (opcional) | Subir a API e o banco com um único comando |

## Como preparar o ambiente

Pré-requisitos: [Python 3.12+](https://www.python.org/downloads/), [Git](https://git-scm.com/) e [VS Code](https://code.visualstudio.com/) com a extensão Python.

```bash
git clone https://github.com/EduardoDelCiel/bolsa-python.git
cd bolsa-python
```

Depois, crie e ative o ambiente virtual na pasta `.venv`.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python --version
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
```

Com o ambiente ativo, `python --version` deve mostrar 3.12 ou mais novo. No VS Code, escolha o interpretador da `.venv` com `Ctrl+Shift+P` (no macOS, `Cmd+Shift+P`) → *Python: Select Interpreter*.

- No Windows, se o comando `python` não for encontrado, use `py` no lugar (ex.: `py -m venv .venv`).
- Se o PowerShell bloquear a ativação, rode uma vez `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`.
- A pasta `.venv` já está no `.gitignore` e não vai para o repositório.
- Ainda não há dependências para instalar: o `requirements.txt` entra na Etapa 3, junto com o FastAPI.

## Progresso

O projeto segue um plano de 10 etapas. Decisões, pontos em aberto e o histórico de cada etapa ficam em [docs/anotacoes.md](docs/anotacoes.md).

| Etapa | O que entrega | Status |
|---|---|---|
| 1. Preparação | Repositório, ambiente Python e estudo das regras da bolsa | ✅ Concluída |
| 2. Planejamento | Empresas fictícias, modelo de dados e lista de rotas da API | 🔜 Próxima |
| 3. Base da API | FastAPI, banco de dados, cadastro de empresas e investidores, carteira | ⬜ A fazer |
| 4. Motor de ordens | Envio, reserva, casamento, execução parcial, liquidação e cancelamento | ⬜ A fazer |
| 5. Consultas de mercado | Livro de ofertas, histórico de negócios e ranking | ⬜ A fazer |
| 6. Testes | pytest, testes do motor, da regra de ouro e da API | ⬜ A fazer |
| 7. Robôs | Robôs com estratégias diferentes e simulação com ranking | ⬜ A fazer |
| 8. Profissionalizar | PostgreSQL com Docker, login com JWT e concorrência | ⬜ A fazer |
| 9. Extras (opcional) | Notícias aleatórias, candles, tempo real e tela simples | ⬜ A fazer |
| 10. Portfólio | README completo, deploy online e post no LinkedIn | ⬜ A fazer |

## Estrutura do repositório

```
bolsa-python/
├── docs/
│   ├── anotacoes.md               # decisões, pontos em aberto e histórico por etapa
│   └── como-funciona-a-bolsa.md   # regras da bolsa explicadas, com exemplos
├── .gitignore
├── LICENSE
└── README.md
```

## Licença

Distribuído sob a licença [MIT](LICENSE).
