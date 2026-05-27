import httpx
import json
import logging
from langchain_core.prompts import PromptTemplate
from app.core.config import settings

logger = logging.getLogger(__name__)

async def analyze_with_ollama(symbol: str, market_context: dict, use_fast_model: bool = False) -> tuple[str, str, str, float, str, str]:
    prompt_template = PromptTemplate(
        input_variables=["symbol", "current_price", "pct_change", "rsi", "macd", "sma50", "sma200", "news"],
        template="""You are an expert stock analyst. Analyze the following data for {symbol}:
Current Price: {current_price}
% Change Today: {pct_change}
14-Day RSI: {rsi}
MACD Signal: {macd}
50-Day SMA: {sma50}
200-Day SMA: {sma200}
Recent News: {news}

Provide a brief analysis, a sentiment (BULLISH, BEARISH, or NEUTRAL), a signal (BUY, SELL, or HOLD), and a confidence score between 0 and 1.
Output strictly as a JSON object exactly like this:
{{
    "analysis": "your brief analysis text",
    "sentiment": "BULLISH",
    "signal": "BUY",
    "confidence": 0.85
}}"""
    )
    
    prompt = prompt_template.format(
        symbol=symbol,
        current_price=market_context.get('current_price', 'N/A'),
        pct_change=market_context.get('pct_change_today', 'N/A'),
        rsi=market_context.get('rsi_14', 'N/A'),
        macd=market_context.get('macd_signal', 'N/A'),
        sma50=market_context.get('sma_50', 'N/A'),
        sma200=market_context.get('sma_200', 'N/A'),
        news=', '.join(market_context.get('recent_news', []))
    )
    
    model_name = settings.OLLAMA_MODEL_FAST if use_fast_model else settings.OLLAMA_MODEL
    try:
        logger.info(f"Sending analysis request to Ollama for {symbol} using model: {model_name}")
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.OLLAMA_URL}/api/generate",
                json={
                    "model": model_name,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                },
                timeout=120.0
            )
            response.raise_for_status()
            result = response.json()
            response_text = result.get("response", "{}")
            logger.info(f"Received response from Ollama for {symbol}")
            
            try:
                parsed = json.loads(response_text)
                analysis = parsed.get("analysis", "No analysis provided")
                sentiment = parsed.get("sentiment", "NEUTRAL").upper()
                signal = parsed.get("signal", "HOLD").upper()
                confidence = float(parsed.get("confidence", 0.0))
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse JSON response from Ollama for {symbol}. Response was: {response_text[:100]}...")
                analysis = response_text
                sentiment = "NEUTRAL"
                signal = "HOLD"
                confidence = 0.0
                
        return analysis, sentiment, signal, confidence, prompt, model_name
    except Exception as e:
        logger.exception(f"Error communicating with Ollama for {symbol}")
        raise
