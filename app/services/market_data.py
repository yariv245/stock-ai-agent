import yfinance as yf
import pandas_ta
import pandas as pd
from typing import Dict, Any

def get_stock_context(symbol: str) -> Dict[str, Any]:
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period="1y")
    
    if hist.empty:
        raise ValueError(f"No price data found for {symbol}")
        
    current_price = float(hist['Close'].iloc[-1])
    prev_close = float(hist['Close'].iloc[-2]) if len(hist) > 1 else current_price
    pct_change = ((current_price - prev_close) / prev_close) * 100
    
    hist.ta.rsi(length=14, append=True)
    hist.ta.macd(fast=12, slow=26, signal=9, append=True)
    hist.ta.sma(length=50, append=True)
    hist.ta.sma(length=200, append=True)
    
    rsi = float(hist['RSI_14'].iloc[-1]) if 'RSI_14' in hist.columns and not pd.isna(hist['RSI_14'].iloc[-1]) else None
    macd_signal = float(hist['MACDs_12_26_9'].iloc[-1]) if 'MACDs_12_26_9' in hist.columns and not pd.isna(hist['MACDs_12_26_9'].iloc[-1]) else None
    sma_50 = float(hist['SMA_50'].iloc[-1]) if 'SMA_50' in hist.columns and not pd.isna(hist['SMA_50'].iloc[-1]) else None
    sma_200 = float(hist['SMA_200'].iloc[-1]) if 'SMA_200' in hist.columns and not pd.isna(hist['SMA_200'].iloc[-1]) else None
    
    news = ticker.news[:5] if ticker.news else []
    headlines = []
    for n in news:
        if isinstance(n, dict):
            title = n.get('title') or ''
            if isinstance(n.get('content'), dict):
                title = title or n['content'].get('title', '')
            if title:
                headlines.append(title)
    
    return {
        "current_price": current_price,
        "pct_change_today": pct_change,
        "rsi_14": rsi,
        "macd_signal": macd_signal,
        "sma_50": sma_50,
        "sma_200": sma_200,
        "recent_news": headlines
    }
