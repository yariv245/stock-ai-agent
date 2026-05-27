from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import List
from app.models.schemas import WatchlistItem, AnalysisRequest
from app.services.db import get_watchlist, add_to_watchlist, remove_from_watchlist
from app.routers.analysis import analyze_symbol

router = APIRouter(prefix="/watchlist", tags=["watchlist"])

@router.get("", response_model=List[WatchlistItem])
async def list_watchlist():
    try:
        items = await get_watchlist()
        return [WatchlistItem(**item) for item in items]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("", response_model=dict)
async def add_watchlist_item(item: WatchlistItem):
    try:
        await add_to_watchlist(item.symbol.upper(), item.name or "")
        return {"status": "success", "message": f"Added {item.symbol} to watchlist"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{symbol}", response_model=dict)
async def remove_watchlist_item(symbol: str):
    try:
        await remove_from_watchlist(symbol.upper())
        return {"status": "success", "message": f"Removed {symbol} from watchlist"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/analyze-all", response_model=dict)
async def analyze_all(background_tasks: BackgroundTasks):
    try:
        items = await get_watchlist()
        for item in items:
            req = AnalysisRequest(symbol=item["symbol"], use_fast_model=False)
            background_tasks.add_task(analyze_symbol, req, background_tasks)
        return {"status": "success", "message": f"Triggered analysis for {len(items)} symbols"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
