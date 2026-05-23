from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import analysis, watchlist
from app.services.db import get_db_pool, get_redis
from app.core.config import settings
import httpx
import logging
from contextlib import asynccontextmanager
from app.bot.telegram_bot import start_bot, stop_bot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await start_bot()
    yield
    await stop_bot()

app = FastAPI(title="Stock AI Agent Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis.router)
app.include_router(watchlist.router)

@app.get("/health")
async def health_check():
    status = {
        "status": "healthy",
        "services": {
            "postgres": "unknown",
            "redis": "unknown",
            "ollama": "unknown"
        }
    }
    
    # Check Postgres
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute("SELECT 1")
        await pool.close()
        status["services"]["postgres"] = "up"
    except Exception as e:
        status["services"]["postgres"] = f"down: {str(e)}"
        status["status"] = "unhealthy"
        
    # Check Redis
    try:
        redis_client = await get_redis()
        await redis_client.ping()
        await redis_client.aclose()
        status["services"]["redis"] = "up"
    except Exception as e:
        status["services"]["redis"] = f"down: {str(e)}"
        status["status"] = "unhealthy"
        
    # Check Ollama
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{settings.OLLAMA_URL}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                status["services"]["ollama"] = "up"
            else:
                status["services"]["ollama"] = f"down: {resp.status_code}"
                status["status"] = "unhealthy"
    except Exception as e:
        status["services"]["ollama"] = f"down: {str(e)}"
        status["status"] = "unhealthy"
        
    return status
