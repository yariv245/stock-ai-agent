# Stock AI Agent

FastAPI + LangChain + Ollama stock analysis backend.

## Requirements
- Python 3.12
- PostgreSQL 
- Redis
- Ollama running locally

## Installation

1. Copy `.env.example` to `.env` and fill in your values.
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Run the app:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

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
