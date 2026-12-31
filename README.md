# Stock AI Agent

A Telegram bot and FastAPI service that gives quick, LLM-based stock signals and runs deep multi-agent analysis on a watchlist. Everything runs on local models through [Ollama](https://ollama.com), so no paid LLM API is needed.

It is the user-facing half of a two-service system. The other half, [stock-ai-crew](https://github.com/yariv245/stock-ai-crew), runs the CrewAI multi-agent pipeline and the deterministic risk/reward model.

## How it works

```
Telegram app
    |  /quick, /analyze, /watchlist ...
    v
Telegram bot  <-->  FastAPI (this repo, :8000)
                       |-- quick signal --> Ollama (phi4-mini / llama3.1:8b)
                       |-- deep analysis -> stock-ai-crew (CrewAI, :8001)
                       |-- market data ---> yfinance + pandas-ta
                       '-- persistence ---> PostgreSQL (watchlist, results, signals)
                                            Redis (30 min analysis cache)
```

- **Quick signal** (`/quick`): pulls price, volume and indicators with `yfinance` / `pandas-ta`, builds a LangChain prompt and asks a local Ollama model for a BUY / SELL / HOLD signal with sentiment and confidence. Results are cached in Redis and stored in PostgreSQL.
- **Deep analysis** (`/analyze`, `/runall`): hands the symbol to the CrewAI service, where researcher, analyst and reporter agents produce a full report.
- **Watchlist**: CRUD over PostgreSQL, from the bot or the REST API.
- **Access control**: only Telegram user ids in `TELEGRAM_ALLOWED_USERS` get answers.
- **Health**: `/health` checks PostgreSQL, Redis and Ollama; the bot's `/status` also pings the CrewAI service.

## Tech stack

Python 3.13, FastAPI, python-telegram-bot, LangChain, Ollama, asyncpg + PostgreSQL, Redis, yfinance, pandas-ta, Docker Compose.

## Project structure

```
app/
  main.py            FastAPI app, health check, starts the bot in the lifespan
  bot/               Telegram commands and message formatting
  routers/           /analyze and /watchlist REST endpoints
  services/          Ollama client, market data, PostgreSQL / Redis access
  core/config.py     Settings from environment variables
```

## Run it

Requirements: Python 3.12+, PostgreSQL, Redis and Ollama with the models pulled (`ollama pull llama3.1:8b && ollama pull phi4-mini`).

1. Copy `.env.example` to `.env` and fill in your values (bot token from @BotFather, your Telegram user id, database URLs).
2. Locally:
   ```bash
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   Or with Docker: `docker compose up -d --build`.

## REST API

| Method | Path | What it does |
|---|---|---|
| `POST` | `/analyze` | Quick analysis for `{"symbol": "AAPL", "use_fast_model": true}` |
| `GET` | `/watchlist` | List tracked symbols |
| `POST` | `/watchlist` | Add a symbol |
| `DELETE` | `/watchlist/{symbol}` | Remove a symbol |
| `POST` | `/watchlist/analyze-all` | Analyze the whole watchlist in the background |
| `GET` | `/health` | Service health |

Interactive docs at `http://localhost:8000/docs`.

## Telegram Bot Commands

The backend includes an integrated Telegram bot for remote management and analysis.

| Command | Description | Example |
|---------|-------------|---------|
| `/analyze <symbol>` | Deep analysis via CrewAI (takes 30-60s) | `/analyze AAPL` |
| `/quick <symbol>` | Quick signal analysis (phi4-mini) | `/quick TSLA` |
| `/watchlist` | List all tracked symbols | `/watchlist` |
| `/add <symbol>` | Add symbol to PostgreSQL watchlist | `/add BTC` |
| `/remove <symbol>` | Remove symbol from watchlist | `/remove BTC` |
| `/runall` | Run deep analysis on entire watchlist | `/runall` |
| `/status` | Check health of all services (✅/❌) | `/status` |

### Security
Only Telegram IDs listed in `TELEGRAM_ALLOWED_USERS` (in `.env`) can interact with the bot. Unauthorized users will be silently ignored.

### Examples
- **Deep Analysis**: `/analyze NVDA` -> Returns a comprehensive report with technical and fundamental data.
- **Quick Signal**: `/quick AAPL` -> 🟢 **AAPL**: BUY (85% confidence)
- **Watchlist Management**: `/add MSTR` followed by `/watchlist` to see your updated list.

> Not financial advice. This is a learning project.
