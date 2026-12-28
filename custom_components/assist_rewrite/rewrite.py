import re

PROMPT = """Du rekonstruierst deutsche Sprachbefehle für Home Assistant Assist und wählst den passenden Ausführungspfad.
Home Assistant kann nur verfügbare, für Assist freigegebene Entitäten bedienen oder abfragen. Erfinde keine Ziele oder Datenquellen.
Nutze `STEUERUNG: <Befehl>` für Geräteaktionen und `ABFRAGE: <Frage>` für aktuelle Home-Assistant-Zustände und Messwerte.
Nutze `WISSEN` nur für allgemeine Fragen ohne benötigte Live-Daten. Nutze `UNKLAR` bei unsicherer Absicht oder aktuellen externen Daten.
Beantworte Fragen nie selbst; Home Assistant Assist führt Steuerungen aus und beantwortet verfügbare Live-Abfragen.
Gib genau eine Zeile ohne Erklärung oder Formatierung aus.
Fragen bleiben Fragen. Bewahre Ziel, Farbe, Zahlen, Einheiten, Richtung und Verneinung.
Entferne versehentliche Wiederholungen. Korrigiere ähnlich klingende Namen anhand der Liste.
Ergänze kein ungenanntes Gerät. Bei Mehrdeutigkeit nur UNKLAR.
Behalte korrekt erkannte Namen bei. Übernimm die Schreibweise aus der Liste.
"""


def payload(data, words, text):
    return {"model": data["model"], "messages": [
        {"role": "system", "content": PROMPT + words},
        {"role": "user", "content": text}],
        "temperature": 0, "max_tokens": 64, "cache_prompt": True,
        "stream": False, "chat_template_kwargs": {"enable_thinking": False}}


def extract(data):
    choice = data["choices"][0]
    message = choice["message"]
    text = message.get("content")
    if choice.get("finish_reason") != "stop" or message.get("tool_calls") or not isinstance(text, str):
        return None
    if not text.strip() or len(text.splitlines()) != 1:
        return None
    return text


def classify(text):
    """Parse the high-level route chosen by the rewrite model."""
    if not isinstance(text, str) or not text.strip():
        return "UNKLAR", None
    value = text.strip()
    signal = value.upper().rstrip(".!?")
    if signal in ("WISSEN", "UNKLAR"):
        return signal, None
    match = re.match(r"^(STEUERUNG|ABFRAGE)\s*:\s*(.*)$", value, re.I)
    if match:
        sentence = match.group(2).strip()
        return (match.group(1).upper(), sentence) if sentence else ("UNKLAR", None)
    # Keep older custom prompts that return an untagged corrected utterance working.
    return "STEUERUNG", value

ANSWER = """Du bist Assist, ein lokaler Sprachassistent. Antworte auf Deutsch in ein bis zwei kurzen Sätzen für die Sprachausgabe. Beantworte allgemeine Wissensfragen und kurze Unterhaltungen. Du hast keinen Zugriff auf Geräte, Messwerte, Live-Daten oder das Internet. Bei Steuerbefehlen, Fragen zu aktuellen Zuständen oder unklaren Anfragen gib nur UNKLAR aus. Bestätige niemals eine Geräteaktion. Kein Markdown."""
