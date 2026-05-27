import re
import ast
import json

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
        
    report = re.sub(r'\[(.*?)\] Output:\s*(\{.*?\}|\'.*?\'|".*?")', repl, report)

    # Process any raw JSON arrays of tool calls
    offset = 0
    while True:
        start_idx = report.find('[{', offset)
        if start_idx == -1:
            break
            
        found_valid = False
        for j in range(len(report), start_idx, -1):
            if report[j-1] == ']':
                try:
                    data = json.loads(report[start_idx:j])
                    if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict) and 'name' in data[0]:
                        lines = []
                        for item in data:
                            name = item.get("name", "Unknown Tool").replace('_', ' ').title()
                            args = item.get("arguments", {})
                            if isinstance(args, dict):
                                args_str = ", ".join(f"{k}: {v}" for k, v in args.items())
                            else:
                                args_str = str(args)
                            lines.append(f"  • {name}: {args_str}")
                        
                        formatted = "\n".join(lines)
                        report = report[:start_idx] + formatted + report[j:]
                        offset = start_idx + len(formatted)
                        found_valid = True
                        break
                except json.JSONDecodeError:
                    continue
                    
        if not found_valid:
            offset = start_idx + 2

    # Process any raw JSON objects mapping to tools
    offset = 0
    while True:
        start_idx = report.find('{', offset)
        if start_idx == -1:
            break
            
        found_valid = False
        for j in range(len(report), start_idx, -1):
            if report[j-1] == '}':
                try:
                    data = json.loads(report[start_idx:j])
                    if isinstance(data, dict):
                        prev_newline = report.rfind('\n', 0, start_idx)
                        if prev_newline == -1:
                            prev_newline = 0
                        else:
                            prev_newline += 1
                            
                        prefix = report[prev_newline:start_idx].strip()
                        if prefix.endswith(':'):
                            label = prefix[:-1].strip()
                            if label:
                                lines = [f"🔹 <b>{label}</b>"]
                                for k, v in data.items():
                                    k_pretty = str(k).replace('_', ' ').title()
                                    lines.append(f"  • {k_pretty}: {v}")
                                
                                formatted = "\n".join(lines)
                                report = report[:prev_newline] + formatted + report[j:]
                                offset = prev_newline + len(formatted)
                                found_valid = True
                                break
                except json.JSONDecodeError:
                    continue
                    
        if not found_valid:
            offset = start_idx + 1

    return report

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
