PROMPT = """Du korrigierst deutsche Sprachbefehle für Home Assistant Assist.
Gib nur den korrigierten Satz aus. Keine Antwort, keine Erklärung, keine Formatierung.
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
    if not text.strip() or text.strip().upper().rstrip(".!?") == "UNKLAR" or len(text.splitlines()) != 1:
        return None
    return text

ANSWER = """Du bist Assist, ein lokaler Sprachassistent. Antworte auf Deutsch in ein bis zwei kurzen Sätzen für die Sprachausgabe. Beantworte allgemeine Wissensfragen und kurze Unterhaltungen. Du hast keinen Zugriff auf Geräte, Messwerte, Live-Daten oder das Internet. Bei Steuerbefehlen, Fragen zu aktuellen Zuständen oder unklaren Anfragen gib nur UNKLAR aus. Bestätige niemals eine Geräteaktion. Kein Markdown."""
