import asyncpg
import redis.asyncio as redis
from app.core.config import settings
from typing import List, Dict, Any, Optional

async def get_db_pool():
    return await asyncpg.create_pool(settings.POSTGRES_URL)

async def get_redis():
    return redis.from_url(settings.REDIS_URL)

async def save_analysis_result(symbol: str, agent: str, model: str, prompt: str, result: str, sentiment: str):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO analysis_results (symbol, agent, model, prompt, result, sentiment, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, NOW())
            """,
            symbol, agent, model, prompt, result, sentiment
        )
    await pool.close()

async def save_signal(symbol: str, signal: str, confidence: float):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO signals (symbol, signal, confidence, created_at)
            VALUES ($1, $2, $3, NOW())
            """,
            symbol, signal, confidence
        )
    await pool.close()

async def log_agent_run(agent_name: str, status: str, duration_ms: int, error: Optional[str] = None):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO agent_logs (agent_name, status, duration_ms, error, created_at)
            VALUES ($1, $2, $3, $4, NOW())
            """,
            agent_name, status, duration_ms, error
        )
    await pool.close()

async def get_watchlist() -> List[Dict[str, Any]]:
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        records = await conn.fetch("SELECT id, symbol, name, added_at FROM watchlist")
    await pool.close()
    return [dict(record) for record in records]

async def add_to_watchlist(symbol: str, name: str = ""):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO watchlist (symbol, name, added_at)
            VALUES ($1, $2, NOW())
            ON CONFLICT (symbol) DO NOTHING
            """,
            symbol, name
        )
    await pool.close()

async def remove_from_watchlist(symbol: str):
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM watchlist WHERE symbol = $1", symbol)
    await pool.close()
