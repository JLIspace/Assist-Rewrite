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
    fence = "~~~"
    while fence in text:
        fence += "~"
    return f"{fence}text\n{text}\n{fence}"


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
    blocks = []
    for row in list(recent)[page*5:page*5+5]:
        lines = flow(row) + [""]
        for k,v in row.items():
            if k.startswith("_") or k=="Aktionen":
                continue
            lines.append(f"{k}: {json.dumps(v,ensure_ascii=False,default=str)}")
        for i,step in enumerate(row.get("Aktionen", []),1):
            lines.append(f"Assist {i}: " + json.dumps(step,ensure_ascii=False,default=str))
        blocks.append(block("\n".join(lines)))
        for key,title in (("_rewrite_messages","Rewrite"),("_fallback_messages","Fallback")):
            if messages := row.get(key):
                content = "\n".join(f"[{role}]\n{text}" for role,text in messages)
                blocks.append(f"**{title}-Prompt**\n\n"+block(content))
    return "\n\n".join(blocks)
