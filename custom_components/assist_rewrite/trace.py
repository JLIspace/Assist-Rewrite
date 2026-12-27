from collections import deque
from datetime import datetime
import json

recent = deque(maxlen=25)

def start_trace(user):
    return {"Start": datetime.now().astimezone().isoformat(timespec="seconds"),
            "Satellit": getattr(user,"satellite_id",None) or "–",
            "Original": user.text, "HA-Eingabe": "nicht aufgerufen",
            "Fallback": "nicht aufgerufen", "Quelle": "Integration"}


def block(text):
    text = str(text)
    fence = "~~~"
    while fence in text:
        fence += "~"
    return f"{fence}text\n{text}\n{fence}"


def metric(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "nicht gemeldet"
    if isinstance(value, int) or value.is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def model_section(title, messages, response, stats):
    if not messages and response is None and not stats:
        return None

    parts = [f"### {title}"]
    parts.append(
        "**Prompt-Tokens:** "
        f"{metric(stats.get('prompt_tokens'))} · "
        "**davon Cache:** "
        f"{metric(stats.get('cached_tokens'))}"
    )
    if messages:
        content = "\n".join(f"[{role}]\n{text}" for role, text in messages)
        parts.extend(("**Prompt**", block(content)))

    output_stats = [
        f"Antwort-Tokens: {metric(stats.get('response_tokens'))}"
    ]
    server_rate = stats.get("server_tokens_per_second")
    elapsed_rate = stats.get("end_to_end_tokens_per_second")
    if server_rate is not None:
        output_stats.append(f"Server: {metric(server_rate)} Tokens/s")
    if elapsed_rate is not None:
        output_stats.append(f"Ende-zu-Ende: {metric(elapsed_rate)} Tokens/s")
    parts.append("**Antwort-Stats:** " + " · ".join(output_stats))
    if response is not None:
        parts.extend(("**LLM-Antwort**", block(response)))
    return "\n\n".join(parts)


def flow(row):
    nodes = ["Spracheingabe (STT-Zeit extern)" if row.get("Satellit","–") != "–" else "Eingabe"]
    if "Rewrite ms" in row:
        nodes.append(f'Rewrite {row["Rewrite ms"]} ms')
    if "Fallback ms" in row:
        nodes.append(f'LLM {row["Fallback ms"]} ms')
    lines = [" → ".join(nodes)]
    for i, step in enumerate(row.get("Aktionen", []), 1):
        state = "Erfolg" if step["Erfolg"] else f'Fehler ({step["Code"]})'
        lines.append(f'{i}. {step["Befehl"]} → Assist {step["ms"]} ms → {state}')
        lines.append(f'   {step["Antwort"]}')
    for cmd in row.get("Übersprungen", []):
        lines.append(f"– {cmd} → übersprungen")
    lines.append(f'{row.get("Quelle","–")} · {row.get("Gesamt ms","–")} ms gesamt')
    return lines


def display(page=0):
    if not recent:
        return "Noch keine Anfrage über Assist Rewrite seit dem Start."
    requests = []
    hidden = {
        "Rewrite roh", "Fallback roh", "Tokens / Cache", "Antworttokens",
        "Fallback Prompt", "Fallback Cache", "Generierung t/s (Server)",
        "Antwort t/s inkl. Prompt",
    }
    for index, row in enumerate(list(recent)[page*5:page*5+5], page*5+1):
        lines = flow(row) + [""]
        for k,v in row.items():
            if k.startswith("_") or k == "Aktionen" or k in hidden:
                continue
            lines.append(f"{k}: {json.dumps(v,ensure_ascii=False,default=str)}")
        for i,step in enumerate(row.get("Aktionen", []),1):
            lines.append(f"Assist {i}: " + json.dumps(step,ensure_ascii=False,default=str))
        request = [f"### Anfrage {index} · {row.get('Start', 'Zeit unbekannt')}", block("\n".join(lines))]

        rewrite_stats = row.get("_rewrite_stats") or {}
        elapsed_ms = row.get("Rewrite ms")
        if (rewrite_stats.get("end_to_end_tokens_per_second") is None
                and rewrite_stats.get("response_tokens") is not None
                and elapsed_ms):
            rewrite_stats = {
                **rewrite_stats,
                "end_to_end_tokens_per_second": round(
                    rewrite_stats["response_tokens"] * 1000 / elapsed_ms, 2
                ),
            }
        rewrite = model_section(
            "Rewrite", row.get("_rewrite_messages"), row.get("Rewrite roh"),
            rewrite_stats,
        )
        if rewrite:
            request.append(rewrite)

        fallback_stats = {
            "prompt_tokens": row.get("Fallback Prompt"),
            "cached_tokens": row.get("Fallback Cache"),
            "response_tokens": row.get("Antworttokens"),
            "server_tokens_per_second": row.get("Generierung t/s (Server)"),
            "end_to_end_tokens_per_second": row.get("Antwort t/s inkl. Prompt"),
        }
        fallback = model_section(
            "Fallback", row.get("_fallback_messages"), row.get("Fallback roh"),
            fallback_stats if row.get("_fallback_messages") or row.get("Fallback roh") is not None else {},
        )
        if fallback:
            request.append(fallback)
        requests.append("\n\n".join(request))
    return "\n\n---\n\n".join(requests)
