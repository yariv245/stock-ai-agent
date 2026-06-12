# CONTEXT.md — Stock AI Telegram Bot (stock-ai-agent)

## Project Overview

This is the **FastAPI + Telegram Bot** microservice of the Stock AI homelab system. It serves as the primary user interface and API gateway. Users interact with the system exclusively through a Telegram bot, which triggers stock analysis, manages the watchlist, and delivers results in real time to a mobile device.

The service runs inside **LXC-200** on a self-hosted Proxmox homelab.

---

## Architecture Role

```
Telegram App (mobile)
        ↓  bot commands
Telegram Bot  ←→  FastAPI (this service, LXC-200:8000)
                        ↓ deep analysis
                  CrewAI Agents (LXC-203:8001)
                        ↓ quick signals
                  Ollama LLM (VM-101:11434)
                        ↓ persistence
                  PostgreSQL + Redis (LXC-201)
```

This service is responsible for:
- Hosting the Telegram bot and handling all user commands
- Quick single-model analysis via Ollama (configurable model, defaults to `llama3.1:8b`; fast model `phi4-mini`)
- Watchlist CRUD (add/remove/list symbols) against PostgreSQL
- Health check endpoint that validates Ollama, PostgreSQL, and Redis connectivity
- **Does NOT proxy to CrewAI** — the bot calls CrewAI directly via `CREWAI_URL`

---

## Infrastructure

| Resource | Value |
|---|---|
| **Host** | Proxmox LXC-200 |
| **OS** | Debian 13 (Trixie) |
| **Python** | 3.13 |
| **Runtime** | Docker + docker-compose |
| **Internal IP** | `192.168.0.xxx` (DHCP — update this) |
| **Port** | `8000` |
| **Repo** | `https://github.com/youruser/stock-ai-agent` |

---

## Environment Variables

All secrets live in `.env` (gitignored). Use `.env.example` as the template.

| Variable | Description | Example |
|---|---|---|
| `OLLAMA_URL` | Ollama API base URL | `http://192.168.0.135:11434` |
| `OLLAMA_MODEL` | Primary model for analysis (used by `/analyze` router) | `llama3.1:8b` |
| `OLLAMA_MODEL_FAST` | Fast model for quick signals | `phi4-mini` |
| `POSTGRES_URL` | PostgreSQL connection string | `postgresql://stockai:password@192.168.0.xxx:5432/stockai` |
| `REDIS_URL` | Redis connection string | `redis://192.168.0.xxx:6379/0` |
| `TELEGRAM_BOT_TOKEN` | Token from @BotFather | `123456:ABC-DEF...` |
| `TELEGRAM_ALLOWED_USERS` | Comma-separated Telegram user IDs | `123456789,987654321` |
| `CREWAI_URL` | CrewAI service URL | `http://192.168.0.113:8001` |
| `FASTAPI_URL` | Self-reference URL (used by `/status` command health check) | `http://localhost:8000` |

---

## Project Structure

```
stock-ai-agent/
├── .agent/                      # Agent skills (e.g. Telegram UI standards)
├── app/
│   ├── main.py                  # FastAPI entry point, lifespan startup
│   ├── bot/
│   │   ├── __init__.py
│   │   ├── telegram_bot.py      # All Telegram command handlers
│   │   └── message_mapper.py    # Formats bot messages (signals, analysis reports)
│   ├── routers/
│   │   ├── analysis.py          # POST /analyze — Ollama signal
│   │   └── watchlist.py         # GET/POST/DELETE /watchlist + /analyze-all
│   ├── services/
│   │   ├── ollama.py            # Async httpx calls to Ollama API
│   │   ├── market_data.py       # yfinance + pandas data fetching
│   │   └── db.py                # asyncpg PostgreSQL + redis.asyncio
│   ├── models/
│   │   └── schemas.py           # Pydantic v2 request/response models
│   └── core/
│       └── config.py            # pydantic-settings, loads .env
├── Dockerfile
├── docker-compose.yml           # Port 8000, Dozzle on 8888, env_file, restart policy
├── requirements.txt
├── .env                         # Secret — gitignored
├── .env.example                 # Committed template
└── CONTEXT.md                   # This file
```

---

## Key Dependencies

| Package | Version | Purpose |
|---|---|---|
| `fastapi` | latest | REST API framework |
| `uvicorn` | latest | ASGI server |
| `python-telegram-bot` | `>=21.0` | Telegram bot, async-native |
| `langchain` + `langchain-core` | latest | LangChain base libraries |
| `yfinance` | latest | Stock market data (price, news, fundamentals) |
| `pandas` | latest | Data manipulation |
| `pandas-ta` | latest | Technical indicators (RSI, MACD, Bollinger Bands) |
| `asyncpg` | latest | Async PostgreSQL driver |
| `redis` | latest | Async Redis client (`redis.asyncio`) |
| `httpx` | latest | Async HTTP client for Ollama + CrewAI calls |
| `pydantic-settings` | latest | Settings management from `.env` |

---

## Telegram Bot Commands

| Command | Description | Calls |
|---|---|---|
| `/analyze [SYMBOL]` | Deep analysis via CrewAI; if no symbol given, bot asks for one interactively | `POST CREWAI_URL/run` |
| `/quick <SYMBOL>` | Fast BUY/SELL/HOLD signal via Ollama | `POST localhost:8000/analyze` → Ollama |
| `/watchlist` | List all tracked symbols | PostgreSQL `watchlist` table |
| `/add <SYMBOL>` | Add symbol to watchlist | PostgreSQL insert |
| `/remove <SYMBOL>` | Remove symbol from watchlist | PostgreSQL delete |
| `/runall` | Deep-analyze entire watchlist via CrewAI | `POST CREWAI_URL/run` per symbol |
| `/status` | Health check all services | `GET FASTAPI_URL/health` + `GET CREWAI_URL/` |
| `/help` / `/start` | Show available commands | — |

### Security
Every command checks `update.effective_user.id` against `TELEGRAM_ALLOWED_USERS`. Unauthorized users receive no response (silent ignore).

### Message Formatting
- 🟢 BUY / 🔴 SELL / 🟡 HOLD
- Confidence shown as percentage
- Messages over 4096 chars are split automatically (chunk size: 4000)
- "⏳ Analyzing {SYMBOL}, this may take 30-60 seconds..." sent before CrewAI calls

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Checks Ollama, PostgreSQL, Redis connectivity |
| `POST` | `/analyze` | Quick analysis — Ollama phi4-mini direct call |
| `GET` | `/watchlist` | Returns all watchlist symbols |
| `POST` | `/watchlist` | Adds a symbol |
| `DELETE` | `/watchlist/{symbol}` | Removes a symbol |
| `POST` | `/watchlist/analyze-all` | Triggers quick analysis on all watchlist symbols |

---

## Database Schema (PostgreSQL — LXC-201)

```sql
-- Watchlist of stocks to monitor
CREATE TABLE watchlist (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(100),
    added_at TIMESTAMP DEFAULT NOW()
);

-- Every analysis run result
CREATE TABLE analysis_results (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    agent VARCHAR(50),
    model VARCHAR(50),
    prompt TEXT,
    result TEXT,
    sentiment VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Buy/sell/hold signals
CREATE TABLE signals (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    signal VARCHAR(10) CHECK (signal IN ('BUY','SELL','HOLD')),
    confidence FLOAT,
    reason TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Agent run logs
CREATE TABLE agent_logs (
    id SERIAL PRIMARY KEY,
    agent_name VARCHAR(50),
    status VARCHAR(20),
    duration_ms INT,
    error TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

---

## Redis Usage

| Key Pattern | TTL | Purpose |
|---|---|---|
| `analysis:{SYMBOL}` | 30 min | Cached analysis result — avoids re-running identical prompts |
| `signal:{SYMBOL}` | 30 min | Cached quick signal |

---

## Deployment

### First Time
```bash
git clone https://github.com/youruser/stock-ai-agent
cd stock-ai-agent
cp .env.example .env
nano .env          # fill in all values
docker compose up -d
```

### Update Deployment
```bash
git pull && docker compose up --build -d
```

### View Logs
```bash
docker compose logs -f
# or via Dozzle at http://192.168.0.xxx:8888
```

### Health Check
```bash
curl http://192.168.0.xxx:8000/health
# Expected: {"status":"healthy","services":{"postgres":"up","redis":"up","ollama":"up"}}
```

---

## Known Issues & Notes

- **Redis caching**: analysis results are cached for 30 minutes (`analysis:{SYMBOL}` key) — during active market hours this may serve stale data. Consider reducing TTL to 5 minutes for the `/quick` endpoint
- **yfinance rate limiting**: avoid calling more than 5 symbols per minute or Yahoo Finance may throttle requests
- **Telegram 4096 char limit**: long CrewAI reports must be split — `telegram_bot.py` handles this automatically with 4000-char chunks
- **Bot runs in FastAPI lifespan**: the Telegram bot starts and stops with the FastAPI process via the `lifespan` context manager in `main.py`
- **`/analyze` interactive mode**: if called without a symbol argument, the bot sets `awaiting_ticker` state and accepts the next text message as the ticker
- **`/status` checks FastAPI + CrewAI**: the command calls `FASTAPI_URL/health` (which internally checks Postgres, Redis, Ollama) and then pings `CREWAI_URL/` directly

---

## Related Services

| Service | Repo | Internal URL | Purpose |
|---|---|---|---|
| CrewAI Agents | `stock-ai-crew` | `http://192.168.0.113:8001` | Deep multi-agent analysis |
| Ollama LLM | VM-101 | `http://192.168.0.135:11434` | LLM inference (llama3.1:8b, phi4-mini) |
| PostgreSQL + Redis | LXC-201 | `192.168.0.xxx:5432 / 6379` | Persistence + caching |

---

## Last Updated
June 2026 — corrected to match actual codebase
