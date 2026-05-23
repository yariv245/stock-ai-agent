import json
import time
import asyncio
import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.schemas import AnalysisRequest, AnalysisResponse
from app.services.market_data import get_stock_context
from app.services.ollama import analyze_with_ollama
from app.services.db import save_analysis_result, save_signal, log_agent_run, get_redis
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyze", tags=["analysis"])

@router.post("", response_model=AnalysisResponse)
async def analyze_symbol(request: AnalysisRequest, background_tasks: BackgroundTasks):
    start_time = time.time()
    symbol = request.symbol.upper()
    model = settings.OLLAMA_MODEL_FAST if request.use_fast_model else settings.OLLAMA_MODEL
    
    redis_client = await get_redis()
    cache_key = f"analysis:{symbol}:{model}"
    
    try:
        cached = await redis_client.get(cache_key)
        if cached:
            duration_ms = int((time.time() - start_time) * 1000)
            data = json.loads(cached)
            data["duration_ms"] = duration_ms
            await redis_client.aclose()
            return AnalysisResponse(**data)
            
        context = await asyncio.to_thread(get_stock_context, symbol)
        analysis, sentiment, signal, confidence, prompt = await analyze_with_ollama(symbol, context, model)
        
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Save to DB asynchronously
        background_tasks.add_task(save_analysis_result, symbol, "StockAgent", model, prompt, analysis, sentiment)
        background_tasks.add_task(save_signal, symbol, signal, confidence)
        background_tasks.add_task(log_agent_run, "StockAgent", "SUCCESS", duration_ms, None)
        
        response_data = {
            "symbol": symbol,
            "analysis": analysis,
            "sentiment": sentiment,
            "signal": signal,
            "confidence": confidence,
            "model_used": model,
            "duration_ms": duration_ms
        }
        
        await redis_client.setex(cache_key, 1800, json.dumps(response_data)) # 30 mins cache
        await redis_client.aclose()
        
        return AnalysisResponse(**response_data)
        
    except ValueError as e:
        logger.warning(f"Validation error during analysis of {symbol}: {str(e)}")
        duration_ms = int((time.time() - start_time) * 1000)
        background_tasks.add_task(log_agent_run, "StockAgent", "ERROR", duration_ms, str(e))
        await redis_client.aclose()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error during analysis of {symbol}")
        duration_ms = int((time.time() - start_time) * 1000)
        background_tasks.add_task(log_agent_run, "StockAgent", "ERROR", duration_ms, str(e))
        await redis_client.aclose()
        raise HTTPException(status_code=500, detail=str(e))
