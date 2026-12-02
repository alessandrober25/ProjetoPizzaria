<a id="readme-top"></a>

<!-- BADGES DO PROJETO -->
<div align="center">

[![Python][python-shield]][python-url]
[![FastAPI][fastapi-shield]][fastapi-url]
[![LangGraph][langgraph-shield]][langgraph-url]
[![Google Gemini][gemini-shield]][gemini-url]
[![PostgreSQL][postgres-shield]][postgres-url]
[![TailwindCSS][tailwind-shield]][tailwind-url]
[![Telegram][telegram-shield]][telegram-url]

</div>

<!-- CABEÇALHO DO PROJETO -->
<br />
<div align="center">
  <h3 align="center">🍕 Senac Pizzaria — Atendimento IA & Painel de Cozinha (KDS)</h3>

  <p align="center">
    Assistente virtual multicanal (Web & Telegram) orquestrado com LangGraph, RAG e MCP, integrado a um Painel de Cozinha (KDS) em tempo real.
    <br />
    <a href="https://github.com/alessandrober25/ProjetoPizzaria"><strong>Explorar a documentação »</strong></a>
    <br />
    <br />
    <a href="#uso">Ver Como Usar</a>
    ·
    <a href="https://github.com/alessandrober25/ProjetoPizzaria/issues">Reportar Bug</a>
    ·
    <a href="https://github.com/alessandrober25/ProjetoPizzaria/issues">Solicitar Funcionalidade</a>
  </p>
</div>

<!-- ÍNDICE -->
<details>
  <summary>Índice</summary>
  <ol>
    <li>
      <a href="#sobre-o-projeto">Sobre o Projeto</a>
      <ul>
        <li><a href="#feito-com">Feito Com</a></li>
      </ul>
    </li>
    <li>
      <a href="#comecando">Começando</a>
      <ul>
        <li><a href="#pre-requisitos">Pré-requisitos</a></li>
        <li><a href="#instalacao">Instalação</a></li>
        <li><a href="#configuracao-do-banco-de-dados">Configuração do Banco de Dados</a></li>
      </ul>
    </li>
    <li><a href="#uso">Uso</a></li>
    <li><a href="#evidencias-dos-resultados">Evidências dos Resultados</a></li>
    <li><a href="#arquitetura-e-fluxo">Arquitetura e Fluxo</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#contato">Contato</a></li>
  </ol>
</details>

---

<!-- SOBRE O PROJETO -->
## Sobre o Projeto

O **Senac Pizzaria** é um sistema full-stack desenvolvido para a disciplina de **Construção de Assistentes Virtuais Inteligentes (CAVI)** que automatiza o atendimento de pedidos de ponta a ponta — desde dúvidas sobre sabores, promoções e taxas de entrega até o acompanhamento em tempo real na bancada da cozinha.

Diferente de chatbots estáticos, o sistema combina **RAG (Retrieval-Augmented Generation)** com roteamento por metadados para consulta semântica ao cardápio e regras de negócio com ferramentas determinísticas via **MCP (Model Context Protocol)** para cálculo de prazo, validação de negócio e gravação segura no banco de dados.

Destaques da operação:
- **Atendimento Multicanal:** Interface web responsiva estilo chat (desktop e mobile, com isolamento de sessão por aba via `sessionStorage` e suporte a `Shift + Enter`) sincronizada com atendimento ativo via **Telegram Bot**.
- **Roteamento Semântico no RAG:** Índice vetorial único (`InMemoryVectorStore` + `gemini-embedding-001`) dividido em quatro ferramentas especializadas (`consultar_cardapio`, `consultar_entregas`, `consultar_promocoes` e `consultar_faq`).
- **Cálculo Determinístico de Prazo:** A ferramenta MCP consulta a fila ativa no PostgreSQL e calcula o tempo total estimado em minutos sem expor detalhes internos da cozinha ao cliente.
- **Registro Estruturado com Validação:** Bloqueio defensivo no servidor MCP para impedir gravação sem nome real, modalidade de entrega/retirada ou forma de pagamento, isolando observações críticas de preparo (ex.: *sem cebola*, *borda recheada*).
- **Monitor de Cozinha (KDS):** Atualização automática a cada 5 segundos com cronômetro por pedido, alertas visuais progressivos (`< 50%`, `50%–85%`, `> 85%`) e transições diretas na bancada.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

### Feito Com

- [![Python][python-shield]][python-url]
- [![FastAPI][fastapi-shield]][fastapi-url]
- [![LangGraph][langgraph-shield]][langgraph-url]
- [![Google Gemini][gemini-shield]][gemini-url]
- [![PostgreSQL][postgres-shield]][postgres-url]
- [![TailwindCSS][tailwind-shield]][tailwind-url]
- [![Telegram][telegram-shield]][telegram-url]

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- COMEÇANDO -->
## Começando

Siga os passos abaixo para configurar e executar o projeto localmente em sua máquina.

### Pré-requisitos

- **Python 3.11+** instalado
- **Git** instalado
- Instância **PostgreSQL** ativa (ex.: [Neon](https://neon.tech/))
- Chave de API do **Google Gemini** (`GOOGLE_API_KEY`)
- Token de bot criado via `@BotFather` no **Telegram** (`TELEGRAM_BOT_TOKEN`)

### Instalação

1. **Clone o repositório e acesse a pasta do projeto:**
   ```sh
   git clone [https://github.com/alessandrober25/ProjetoPizzaria.git](https://github.com/alessandrober25/ProjetoPizzaria.git)
   cd ProjetoPizzaria
   ```

2. **Crie e ative o ambiente virtual (`venv`):**
   ```sh
   python -m venv venv

   # No Windows (PowerShell ou CMD):
   venv\Scripts\activate

   # No Linux / macOS:
   source venv/bin/activate
   ```

3. **Instale todas as dependências Python:**
   ```sh
   pip install -r requirements.txt
   ```

4. **Configure as variáveis de ambiente:**
   Crie um arquivo chamado `.env` na raiz do projeto (`ProjetoPizzaria/.env`) com o seguinte conteúdo:
   ```env
   GOOGLE_API_KEY=sua_chave_google_gemini
   DATABASE_URL=postgresql://usuario:senha@host/neondb?sslmode=require
   TELEGRAM_BOT_TOKEN=seu_token_do_botfather
   ATIVAR_TELEGRAM=false
   ```
   > **Nota:** Mantenha `ATIVAR_TELEGRAM=false` em ambiente local caso a aplicação já esteja publicada e rodando no Render, evitando conflito de `getUpdates` no polling do Telegram.

### Configuração do Banco de Dados

No painel SQL do seu banco PostgreSQL (Neon), certifique-se de que a tabela `pedidos` esteja criada com a estrutura esperada:

```sql
CREATE TABLE IF NOT EXISTS pedidos (
    id SERIAL PRIMARY KEY,
    cliente VARCHAR(150) NOT NULL,
    sabor VARCHAR(150) NOT NULL,
    tamanho VARCHAR(50) NOT NULL,
    valor_total NUMERIC(10, 2) NOT NULL,
    quantidade INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(50) NOT NULL DEFAULT 'Recebido',
    observacoes TEXT DEFAULT '',
    criado_em TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

5. **Inicie o servidor local:**
   ```sh
   uvicorn api:app --reload
   ```
   A aplicação estará disponível em `http://127.0.0.1:8000`.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- USO -->
## Uso

Com o servidor em execução, abra `http://127.0.0.1:8000` no navegador (ou utilize a URL de produção no Render):

1. **Atendimento IA (Web & Telegram):**
   - Inicie uma conversa simulando um cliente (ex.: *"Quero uma pizza grande de calabresa sem cebola e uma Coca 2L"*).
   - O assistente consulta preços e taxas de entrega via RAG, solicita nome completo, modalidade (entrega/retirada) e forma de pagamento, apresenta o resumo e grava o pedido via MCP.
   - Utilize `Shift + Enter` para quebrar linhas na mensagem e `Enter` para enviar.
2. **Monitor de Cozinha (KDS):**
   - Selecione **Monitor de Cozinha** no menu lateral (ou acesse `/cozinha`).
   - Acompanhe os pedidos em fila, os cronômetros por faixa de tempo, as observações de preparo e finalize o pedido clicando em **Pronto p/ Entrega**.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- EVIDÊNCIAS -->
## Evidências dos Resultados

### 1. Atendimento com RAG e Regras de Negócio
Consulta de sabores, taxas de entrega e validação de área atendida diretamente da base documental.

![Atendimento RAG](evidencias/01_atendimento_rag.JPG)

### 2. Validação Transacional via Servidor MCP
Bloqueio automático de registros incompletos ou dados inválidos antes da gravação no banco PostgreSQL.

![Validação MCP](evidencias/02_validacao_mcp.JPG)

### 3. Fechamento e Confirmação de Pedido
Cálculo automático do valor total, aplicação de regras e emissão do comprovante com prazo dinâmico.

![Pedido Confirmado](evidencias/03_pedido_confirmado.JPG)

### 4. Monitor de Cozinha em Tempo Real (KDS)
Sincronização automática dos pedidos aprovados com SLA dinâmico e controle de status na bancada.

![Painel da Cozinha](evidencias/04_painel_cozinha.JPG)

### 5. Atendimento pelo Telegram
Atendimento realizado via Telegram por bot.

![Atendimento Telegram](evidencias/05_chat_telegram.JPG)

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- ARQUITETURA -->
## Arquitetura e Fluxo

```text
ProjetoPizzaria/
├── api.py                  # Servidor FastAPI, endpoints REST, sessões isoladas, Telegram e cliente MCP
├── core/
│   ├── atendente.py        # Agente LangGraph, system prompt e orquestração de ferramentas
│   ├── rag_cardapio.py     # Vetorização singleton e roteamento RAG por categoria
│   └── servidor_mcp.py     # Servidor FastMCP com validações transacionais e persistência no PostgreSQL
├── dados/                  # Base de conhecimento (.txt) — cardápio, entregas, promoções e FAQ
├── evidencias/             # Capturas de tela dos resultados e testes do sistema
├── static/
│   ├── index.html          # Interface principal responsiva (Chat Web + Sidebar)
│   └── cozinha.html        # Painel da Cozinha (KDS em tempo real)
├── requirements.txt        # Dependências do projeto
└── README.md               # Documentação
```

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- ROADMAP -->
## Roadmap

- [x] Busca semântica (RAG) roteada por metadados sobre cardápio, taxas por bairro, promoções e FAQ
- [x] Integração MCP com PostgreSQL (Neon) com validação defensiva antes da persistência
- [x] Cálculo determinístico de prazo estimado sem exposição da fila interna
- [x] Canal externo ativo no Telegram + Interface Web responsiva com isolamento de sessões
- [x] Painel da Cozinha (KDS) com cronômetros em tempo real e destaque de observações
- [ ] Notificação automática ao cliente via Telegram quando o status mudar para *Pronto p/ Entrega*

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

---

<!-- CONTATO -->
## Contato

**Equipe de Desenvolvimento — Pós-Graduação em Inteligência Artificial (Centro Universitário Senac):**
- **Alessandro Rodrigues dos Santos** — [@alessandrober25](https://github.com/alessandrober25)
- **Ana Júlia P. Juncioni**
- **Matheus Alves da Silva**

Link do Projeto: [https://github.com/alessandrober25/ProjetoPizzaria](https://github.com/alessandrober25/ProjetoPizzaria)

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[python-shield]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[fastapi-shield]: https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white
[fastapi-url]: https://fastapi.tiangolo.com/
[langgraph-shield]: https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white
[langgraph-url]: https://www.langchain.com/langgraph
[gemini-shield]: https://img.shields.io/badge/Google%20Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white
[gemini-url]: https://ai.google.dev/
[postgres-shield]: https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white
[postgres-url]: https://www.postgresql.org/
[tailwind-shield]: https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white
[tailwind-url]: https://tailwindcss.com/
[telegram-shield]: https://img.shields.io/badge/Telegram_Bot-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white
[telegram-url]: https://core.telegram.org/bots
