"""OpenAI-compatible llama.cpp stream. No actions, retries or reasoning output."""
import json
from time import monotonic

import aiohttp


def ms(start):
    return round((monotonic() - start) * 1000)


def metrics(event, row):
    usage = event.get("usage") or {}
    timings = event.get("timings") or {}
    prompt_tokens = usage.get("prompt_tokens")
    if prompt_tokens is None:
        prompt_tokens = timings.get("prompt_n")
    response_tokens = usage.get("completion_tokens")
    if response_tokens is None:
        response_tokens = timings.get("predicted_n")
    cached_tokens = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    if cached_tokens is None:
        cached_tokens = timings.get("cache_n")
    for key, value in (
        ("Antworttokens", response_tokens),
        ("Fallback Prompt", prompt_tokens),
        ("Fallback Cache", cached_tokens),
        ("Generierung t/s (Server)", timings.get("predicted_per_second")),
    ):
        if isinstance(value, (int, float)):
            row[key] = round(value, 2)


async def events(response, row):
    if response.content_type != "text/event-stream":
        row["Transport"] = "JSON"
        yield await response.json()
        return
    row["Transport"] = "SSE"
    # aiohttp's line iterator reassembles network fragments, including split UTF-8.
    lines = []
    async for raw in response.content:
        line = raw.decode("utf-8").rstrip("\r\n")
        if line.startswith("data:"):
            lines.append(line[5:].lstrip(" "))
        elif not line and lines:
            data = "\n".join(lines)
            lines.clear()
            if data.strip() == "[DONE]":
                return
            yield json.loads(data)
    if lines and "\n".join(lines).strip() != "[DONE]":
        yield json.loads("\n".join(lines))


async def generate(response, row, start, began, live):
    pending = ""
    published = ""
    raw = ""
    finish = None
    blocked = False
    try:
        async for event in events(response, row):
            if "error" in event:
                raise ValueError("API error")
            metrics(event, row)
            if not event.get("choices"):
                continue
            choice = event["choices"][0]
            part = choice.get("delta") or choice.get("message") or {}
            finish = choice.get("finish_reason") or finish
            if part.get("tool_calls") or part.get("function_call"):
                blocked = True
                break
            piece = part.get("content")
            if not piece:
                continue
            if not isinstance(piece, str):
                raise ValueError("Non-text content")
            row.setdefault("Erster Text ab Fallback ms", ms(start))
            raw += piece
            pending += piece
            if not published:
                pending = pending.lstrip()
                upper = pending.upper()
                if not pending or "UNKLAR".startswith(upper):
                    continue
                if upper.startswith("UNKLAR") or pending.startswith(("{", "[", "<", chr(96))):
                    blocked = True
                    break
            if live and row["Transport"] == "SSE":
                if not published:
                    yield {"role": "assistant"}
                    row["Erste Textübergabe ab Agentenstart ms"] = ms(began)
                published += pending
                row["Textblöcke an HA"] = row.get("Textblöcke an HA", 0) + 1
                yield {"content": pending}
                pending = ""
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, IndexError, AttributeError) as err:
        row["Fallback-Fehler"] = type(err).__name__
    finally:
        row["Fallback roh"] = raw
        row["Endgrund"] = "gesperrt" if blocked else (finish or "Verbindung beendet")
        row["Fallback ms"] = ms(start)
        count = row.get("Antworttokens")
        if count and row["Fallback ms"]:
            row["Antwort t/s inkl. Prompt"] = round(count * 1000 / row["Fallback ms"], 2)

    if not published:
        clean = raw.strip()
        if (blocked or not clean or clean.upper().startswith("UNKLAR")
                or clean.startswith(("{", "[", "<", chr(96))) or finish not in ("stop", "length")):
            return
        published = clean
        if live:
            yield {"role": "assistant"}
            row["Erste Textübergabe ab Agentenstart ms"] = ms(began)
            row["Textblöcke an HA"] = 1
            yield {"content": published}
    if finish != "stop" or blocked:
        note = " … Die Antwort wurde gekürzt." if finish == "length" else " … Die Übertragung wurde unterbrochen."
        published += note
        if live:
            row["Textblöcke an HA"] += 1
            yield {"content": note}
    row["Ausgabe"] = published
    row["Quelle"] = "LLM-Fallback"
