import re
import ast
import json
import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_BACKEND_LOG_KEYS = {
    "database save confirmation",
    "database save",
    "db confirmation",
    "saved to database",
    "save confirmation",
}

_PRICE_RE = re.compile(r"\$([\d,]+\.\d{4,})")


def _round_prices_in_text(text: str) -> str:
    """Round any bare fiat dollar values with 4+ decimals to 2 dp."""
    return _PRICE_RE.sub(lambda m: f"${float(m.group(1).replace(',', '')):.2f}", text)


def _format_value(v) -> str:
    """Pretty-print a scalar value, rounding floats to 2 dp."""
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def parse_risk_json_block(risk_text: str) -> str:
    """
    Intercept any raw JSON blob inside the risk agent output.

    Behaviour:
    - Finds the last (or only) JSON object ``{...}`` in the text.
    - Routes any key whose name contains a backend-log keyword to
      ``logger.info`` instead of the user-facing string.
    - Rounds all float values and $-prefixed prices to 2 dp.
    - Renders the remaining data as a structured Markdown report with
      two sections: 🎯 The Trade Plan and ⚖️ Risk Metrics.
    - If no JSON is found, returns the text after rounding prices.
    """
    # ── locate the outermost JSON object ──────────────────────────────────
    start = risk_text.rfind('{')
    end   = risk_text.rfind('}')
    if start == -1 or end == -1 or end < start:
        return _round_prices_in_text(risk_text)

    json_str = risk_text[start:end + 1]
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError:
        return _round_prices_in_text(risk_text)

    if not isinstance(data, dict):
        return _round_prices_in_text(risk_text)

    # ── separate backend logs from user-facing data ────────────────────────
    trade_plan_keys   = {"confidence", "current_price", "current price", "buy", "buy_price", 
                         "take_profit", "take profit", "stop_loss", "stop loss",
                         "upside", "downside", "upside_downside_ratio",
                         "upside/downside ratio", "atr", "risk_level", "risk level"}
    risk_metrics_keys = {"sharpe", "sharpe_ratio", "sortino", "sortino_ratio",
                         "var", "value_at_risk", "cvar", "conditional_var",
                         "max_drawdown", "maximum_drawdown", "drawdown"}

    trade_plan:   list[tuple[str, str]] = []
    risk_metrics: list[tuple[str, str]] = []
    other:        list[tuple[str, str]] = []

    for raw_key, raw_val in data.items():
        key_lower = raw_key.lower().replace('-', ' ').replace('_', ' ')

        # filter backend system logs
        if any(bk in key_lower for bk in _BACKEND_LOG_KEYS):
            logger.info("[Risk Module DB Log] %s: %s", raw_key, raw_val)
            continue

        label = raw_key.replace('_', ' ').title()
        value = _format_value(raw_val) if not isinstance(raw_val, str) else raw_val
        value = _round_prices_in_text(value)

        if any(k in key_lower for k in trade_plan_keys):
            trade_plan.append((label, value))
        elif any(k in key_lower for k in risk_metrics_keys):
            risk_metrics.append((label, value))
        else:
            other.append((label, value))

    # ── build preamble: everything in the text BEFORE the JSON block ───────
    preamble = _round_prices_in_text(risk_text[:start].strip())

    # ── assemble the formatted output ─────────────────────────────────────
    lines: list[str] = []
    if preamble:
        lines.append(preamble)
        lines.append("")

    if trade_plan:
        lines.append("🎯 <b>The Trade Plan</b>")
        for label, value in trade_plan:
            lines.append(f"  • <b>{label}:</b> {value}")
        lines.append("")

    if risk_metrics:
        lines.append("⚖️ <b>Risk Metrics</b>")
        for label, value in risk_metrics:
            lines.append(f"  • <b>{label}:</b> {value}")
        lines.append("")

    for label, value in other:
        lines.append(f"  • <b>{label}:</b> {value}")

    return "\n".join(lines).strip()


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

_RISK_SECTION_SEP = "--- Risk & Reward Analysis ---"


def format_analysis_message(symbol: str, result) -> str:
    if isinstance(result, dict):
        report: str = result.get("report", "No report available.")

        # ── Pre-process the risk section BEFORE beautify_report_text ──────
        # The risk mini-crew may append raw JSON at the bottom of the report.
        # We intercept that section here, parse + clean it, then hand the
        # reconstituted report to beautify_report_text as usual.
        if _RISK_SECTION_SEP in report:
            main_body, _, risk_raw = report.partition(_RISK_SECTION_SEP)
            risk_formatted = parse_risk_json_block(risk_raw.strip())
            report = (
                f"{main_body.rstrip()}\n\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📈 <b>Risk &amp; Reward Analysis</b>\n\n"
                f"{risk_formatted}"
            )

        report = beautify_report_text(report)

        sentiment  = result.get("sentiment", "N/A")
        signal     = result.get("signal", "HOLD")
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

