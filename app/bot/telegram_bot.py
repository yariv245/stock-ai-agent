import logging
import asyncio
import httpx
import re
import ast
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from app.core.config import settings
from app.services.db import get_watchlist, add_to_watchlist, remove_from_watchlist

logger = logging.getLogger(__name__)

application = None

# Helper decorators/functions
def check_allowed_user(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not update.effective_user:
            return
        if update.effective_user.id not in settings.allowed_telegram_users:
            logger.warning(f"Unauthorized access attempt by user {update.effective_user.id}")
            return
        return await func(update, context)
    return wrapper

def format_signal(signal: str) -> str:
    s = signal.upper() if signal else ""
    if "BUY" in s: return "🟢"
    elif "SELL" in s: return "🔴"
    else: return "🟡"

async def send_long_message(update: Update, text: str):
    """Splits message if over Telegram's 4096 character limit."""
    chunk_size = 4000
    for i in range(0, len(text), chunk_size):
        await update.message.reply_text(
            text[i:i + chunk_size],
            parse_mode=ParseMode.HTML
        )

# Command Handlers
@check_allowed_user
async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a symbol: /analyze <symbol>")
        return
        
    symbol = context.args[0].upper()
    logger.info(f"Received /analyze command for {symbol} from user {update.effective_user.id}")
    status_msg = await update.message.reply_text(f"⏳ Analyzing {symbol}, this may take 30-60 seconds...")
    
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            resp = await client.post(f"{settings.CREWAI_URL}/run", json={"symbol": symbol})
            
            if resp.status_code == 200:
                data = resp.json()
                result = data.get("result", {}) if isinstance(data, dict) else data
                if isinstance(result, dict):
                    report = result.get("report", "No report available.")
                    
                    # Beautify any JSON tool outputs in the report
                    def repl(match):
                        tool_name = match.group(1)
                        output_str = match.group(2)
                        
                        try:
                            data = ast.literal_eval(output_str.strip())
                            if isinstance(data, dict):
                                lines = []
                                for k, v in data.items():
                                    k_pretty = str(k).replace('_', ' ').title()
                                    lines.append(f"  • {k_pretty}: {v}")
                                return f"🔹 <b>{tool_name}</b>\n" + "\n".join(lines)
                            elif isinstance(data, str):
                                return f"🔹 <b>{tool_name}</b>\n  • {data}"
                            elif isinstance(data, list):
                                return f"🔹 <b>{tool_name}</b>\n  • " + ", ".join(map(str, data))
                        except Exception:
                            pass
                            
                        return f"🔹 <b>{tool_name}</b>\n  • {output_str}"
                        
                    report = re.sub(r'\[(.*?)\] Output:\s*(\{.*?\}|\'.*?\'|".*?")', repl, report)

                    sentiment = result.get("sentiment", "N/A")
                    signal = result.get("signal", "HOLD")
                    confidence = result.get("confidence", 0.0)
                    
                    if isinstance(confidence, (int, float)):
                        conf_str = f"{int(confidence * 100)}%"
                    else:
                        conf_str = str(confidence)
                        
                    emoji = format_signal(signal)
                    
                    formatted_msg = (
                        f"📊 <b>Analysis for {symbol}</b>\n\n"
                        f"<b>Signal:</b> {emoji} {signal}\n"
                        f"<b>Sentiment:</b> {sentiment}\n"
                        f"<b>Confidence:</b> {conf_str}\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n\n"
                        f"{report}"
                    )
                else:
                    formatted_msg = f"📊 <b>Analysis for {symbol}</b>\n\n{result}"
                
                await status_msg.delete()
                await send_long_message(update, formatted_msg)
                logger.info(f"Successfully sent /analyze report for {symbol}")
            else:
                logger.error(f"/analyze for {symbol} failed with status {resp.status_code}")
                try:
                    error_detail = resp.json().get("detail")
                except Exception:
                    error_detail = None
                
                if error_detail:
                    await status_msg.edit_text(f"❌ {error_detail}")
                else:
                    await status_msg.edit_text(f"❌ Failed to get analysis for {symbol}. Status: {resp.status_code}")
    except Exception as e:
        logger.exception(f"Exception during /analyze command for {symbol}")
        await status_msg.edit_text(f"❌ Error analyzing {symbol}: {str(e)}")

@check_allowed_user
async def quick_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a symbol: /quick <symbol>")
        return
        
    symbol = context.args[0].upper()
    logger.info(f"Received /quick command for {symbol} from user {update.effective_user.id}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"http://localhost:8000/analyze",
                json={"symbol": symbol, "use_fast_model": True}
            )
            
            if resp.status_code == 200:
                data = resp.json()
                signal = data.get("signal", "HOLD")
                confidence = data.get("confidence", 0)
                emoji = format_signal(signal)
                
                msg = f"{emoji} <b>{symbol}</b>: {signal} ({confidence}% confidence)"
                await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
                logger.info(f"Successfully sent /quick report for {symbol}")
            else:
                logger.error(f"/quick for {symbol} failed with status {resp.status_code}")
                try:
                    error_detail = resp.json().get("detail")
                except Exception:
                    error_detail = None
                
                if error_detail:
                    await update.message.reply_text(f"❌ {error_detail}")
                else:
                    await update.message.reply_text(f"❌ Quick analysis failed. Status: {resp.status_code}")
    except Exception as e:
        logger.exception(f"Exception during /quick command for {symbol}")
        await update.message.reply_text(f"❌ Error: {str(e)}")

@check_allowed_user
async def watchlist_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.info(f"Received /watchlist command from user {update.effective_user.id}")
    try:
        watchlist = await get_watchlist()
        if not watchlist:
            await update.message.reply_text("Watchlist is empty.")
            return
            
        msg = "<b>Your Watchlist:</b>\n"
        for item in watchlist:
            msg += f"• {item['symbol']}\n"
            
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.exception("Exception during /watchlist command")
        await update.message.reply_text(f"❌ Error fetching watchlist: {str(e)}")

@check_allowed_user
async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a symbol: /add <symbol>")
        return
        
    symbol = context.args[0].upper()
    logger.info(f"Received /add command for {symbol} from user {update.effective_user.id}")
    try:
        await add_to_watchlist(symbol)
        await update.message.reply_text(f"✅ Added {symbol} to watchlist.")
    except Exception as e:
        logger.exception(f"Exception during /add command for {symbol}")
        await update.message.reply_text(f"❌ Error adding {symbol}: {str(e)}")

@check_allowed_user
async def remove_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a symbol: /remove <symbol>")
        return
        
    symbol = context.args[0].upper()
    logger.info(f"Received /remove command for {symbol} from user {update.effective_user.id}")
    try:
        await remove_from_watchlist(symbol)
        await update.message.reply_text(f"🗑️ Removed {symbol} from watchlist.")
    except Exception as e:
        logger.exception(f"Exception during /remove command for {symbol}")
        await update.message.reply_text(f"❌ Error removing {symbol}: {str(e)}")

@check_allowed_user
async def runall_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.info(f"Received /runall command from user {update.effective_user.id}")
    try:
        watchlist = await get_watchlist()
        if not watchlist:
            await update.message.reply_text("Watchlist is empty. Nothing to run.")
            return
            
        await update.message.reply_text(f"🚀 Starting analysis for {len(watchlist)} symbols...")
        
        async with httpx.AsyncClient(timeout=600.0) as client:
            for item in watchlist:
                symbol = item["symbol"]
                try:
                    logger.info(f"Triggering analysis for {symbol} during /runall")
                    resp = await client.post(f"{settings.CREWAI_URL}/run", json={"symbol": symbol})
                    if resp.status_code == 200:
                        data = resp.json()
                        result = data.get("result", {}) if isinstance(data, dict) else data
                        report = result.get("report") if isinstance(result, dict) else str(result)
                        await send_long_message(update, f"<b>Analysis for {symbol}</b>\n\n{report}")
                    else:
                        logger.error(f"/runall analysis for {symbol} failed with status {resp.status_code}")
                        try:
                            error_detail = resp.json().get("detail")
                        except Exception:
                            error_detail = None
                        
                        if error_detail:
                            await update.message.reply_text(f"❌ Failed to get analysis for {symbol}: {error_detail}")
                        else:
                            await update.message.reply_text(f"❌ Failed to get analysis for {symbol}.")
                except Exception as e:
                    logger.exception(f"Exception analyzing {symbol} during /runall")
                    await update.message.reply_text(f"❌ Error analyzing {symbol}: {str(e)}")
                    
        await update.message.reply_text("✅ Completed runall.")
        logger.info("Successfully completed /runall command")
    except Exception as e:
        logger.exception("Exception during /runall command execution")
        await update.message.reply_text(f"❌ Error in runall: {str(e)}")

@check_allowed_user
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🤖 <b>Available Commands:</b>\n\n"
        "• /analyze &lt;symbol&gt; - Deep analysis via CrewAI (30-60s)\n"
        "• /quick &lt;symbol&gt; - Quick signal (phi4-mini)\n"
        "• /watchlist - View your watchlist\n"
        "• /add &lt;symbol&gt; - Add to watchlist\n"
        "• /remove &lt;symbol&gt; - Remove from watchlist\n"
        "• /runall - Analyze entire watchlist\n"
        "• /status - System health check\n\n"
        "<i>Example: /analyze AAPL</i>"
    )
    await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)

@check_allowed_user
async def unknown_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = "🤷‍♂️ I didn't get that, but here are the available commands:\n\n"
    # We call help_command logic here
    await help_command(update, context)

@check_allowed_user
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    status_msg = "<b>System Status:</b>\n"
    
    # Check FastAPI health endpoint
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.FASTAPI_URL}/health")
            if resp.status_code == 200:
                data = resp.json()
                services = data.get("services", {})
                
                pg_status = "✅" if services.get("postgres") == "up" else "❌"
                redis_status = "✅" if services.get("redis") == "up" else "❌"
                ollama_status = "✅" if services.get("ollama") == "up" else "❌"
                
                status_msg += f"{pg_status} PostgreSQL\n"
                status_msg += f"{redis_status} Redis\n"
                status_msg += f"{ollama_status} Ollama\n"
            else:
                status_msg += "❌ FastAPI Health Check Failed\n"
    except Exception:
        status_msg += "❌ FastAPI /health unreachable\n"
        
    # Check CrewAI health
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.CREWAI_URL}/")
            if resp.status_code in (200, 404, 405): 
                status_msg += "✅ CrewAI\n"
            else:
                status_msg += "❌ CrewAI (Bad Status)\n"
    except Exception:
        status_msg += "❌ CrewAI Unreachable\n"
        
    await update.message.reply_text(status_msg, parse_mode=ParseMode.HTML)


async def start_bot():
    """Initializes and starts the bot in a non-blocking way."""
    global application
    
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN is missing. Bot will not start.")
        return
        
    application = ApplicationBuilder().token(settings.TELEGRAM_BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("analyze", analyze_command))
    application.add_handler(CommandHandler("quick", quick_command))
    application.add_handler(CommandHandler("watchlist", watchlist_command))
    application.add_handler(CommandHandler("add", add_command))
    application.add_handler(CommandHandler("remove", remove_command))
    application.add_handler(CommandHandler("runall", runall_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("start", help_command))
    
    # Fallback for any text that isn't a command
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), unknown_message))
    
    await application.initialize()
    await application.start()
    await application.updater.start_polling()
    logger.info("Telegram bot started successfully.")

async def stop_bot():
    """Stops the bot safely."""
    global application
    if application:
        logger.info("Stopping Telegram bot...")
        await application.updater.stop()
        await application.stop()
        await application.shutdown()
        logger.info("Telegram bot stopped.")
