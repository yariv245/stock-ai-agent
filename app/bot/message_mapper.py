import re
import ast

def format_signal(signal: str) -> str:
    s = signal.upper() if signal else ""
    if "BUY" in s: return "🟢"
    elif "SELL" in s: return "🔴"
    else: return "🟡"

def beautify_report_text(report: str) -> str:
    """Beautify any JSON tool outputs in the report."""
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
        
    return re.sub(r'\[(.*?)\] Output:\s*(\{.*?\}|\'.*?\'|".*?")', repl, report)

def format_analysis_message(symbol: str, result) -> str:
    if isinstance(result, dict):
        report = result.get("report", "No report available.")
        
        report = beautify_report_text(report)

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
        return formatted_msg
    else:
        return f"📊 <b>Analysis for {symbol}</b>\n\n{result}"
