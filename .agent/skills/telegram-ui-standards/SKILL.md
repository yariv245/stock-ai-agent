# Telegram UI & API Architecture Standards

## Goal
To maintain a clean separation of concerns within the `stock-ai-agent` repository, ensuring that Telegram bot mechanics, REST API routing, and backend service integration remain distinct, non-blocking, and highly scalable.

## Instructions
1. **Separation of Concerns:** 
   - Place all Telegram-specific handlers and logic in `app/bot/`.
   - Use `app/routers/` exclusively for FastAPI route definitions.
   - Core business logic, data access, and API integrations (e.g., calling the CrewAI backend) must reside in `app/services/`.
2. **Asynchronous Execution:** Ensure all endpoints, bot handlers, and database interactions use async patterns (`async def`, `await`).
3. **State Management:** Use the provided asynchronous Redis connection (`app/services/db.py`) for managing user states, caching, and rate limiting.
4. **Backend Integration:** Always use `httpx.AsyncClient` when communicating with the CrewAI backend or external APIs.
5. **Webhook Only:** Forbid long-polling in production. Require setting up FastAPI webhook routes for receiving Telegram updates.

## Constraints
- **NEVER** use `get_updates` or long-polling mechanisms for production bots.
- **NEVER** mix Telegram bot API logic or dependencies into the core services.
- **NEVER** execute heavy analytical workloads, CrewAI agents, or long-running pipelines in this repository. Delegate these to the CrewAI backend API.
- **NEVER** use synchronous or blocking database/network calls (e.g., `requests` or `psycopg2`). Always use `httpx` and `asyncpg`.

## Examples
**User Prompt:** "Set up the bot to receive messages."
**Expected Agent Behavior:**
1. The agent configures a FastAPI POST endpoint in `app/routers/telegram.py` to act as the webhook receiver.
2. The agent ensures `set_webhook` is called with the production URL on startup.
