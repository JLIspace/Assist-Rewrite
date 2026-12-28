"""Plain text only. Reject an unsafe batch before submitting its first item."""
import re

RULES = """
Ausgabe für Assist, diese Regeln haben Vorrang:
Ordne jede Eingabe nach den Fähigkeiten von Home Assistant Assist ein:
- Home Assistant kann nur verfügbare Entitäten verwenden, die für Assist freigegeben sind. Erfinde keine Ziele oder Datenquellen.
- Geräte bedienen oder verändern: gib `STEUERUNG: ` und danach den korrigierten Befehl aus.
- Aktuelle Zustände, Messwerte oder Wetter aus Home Assistant abfragen: gib `ABFRAGE: ` und danach die korrigierte Frage aus.
- Allgemeinwissen, Unterhaltung oder kreative Wünsche ohne aktuelle Home-Assistant-Daten: gib nur `WISSEN` aus.
- Bei Mehrdeutigkeit, unklarer Absicht oder benötigten aktuellen externen Daten ohne Home-Assistant-Quelle: gib nur `UNKLAR` aus.
Das Rewrite-Modell selbst hat weder Zugriff auf Home-Assistant-Zustände noch auf das Internet. Es beantwortet keine Abfragen; `STEUERUNG` und `ABFRAGE` werden vom nativen Home-Assistant-Agenten verarbeitet.
Gib bei `STEUERUNG` und `ABFRAGE` genau ein Präfix und danach nur den korrigierten Satz aus.
Mehrere ausdrücklich gewünschte Schaltungen in einer Zeile durch Semikolon trennen.
Wiederhole das Verb pro Ziel. Beispiel: Licht und Kaffeemaschine einschalten → Licht einschalten; Kaffeemaschine einschalten
Bei zwei Räumen wiederhole das Gerät. Keine zusätzlichen Ziele. Keine Aufteilung von Bedingungen.
Der Standort ist nur Kontext. Explizite Räume gehen vor. Bei 'hier' darfst du den Standort verwenden.
"""

def has_negation(text):
    return bool(re.search(r"\b(nicht|nie|kein\w*)\b", text, re.I))

def tokens(text):
    return set(re.findall(r"\w+", text.casefold()))

def plan(original, sentence, areas=(), aliases=None):
    text = original.casefold().strip().rstrip(".!")
    commands = [s.strip().rstrip(".!").strip() for s in sentence.split(";")]
    if len(commands) == 1 and tokens(sentence)==tokens(original):
        split = shared_switch(sentence, areas)
        if split:
            commands = split
    if len(commands) == 1:
        if plan_is_control(sentence) and (has_negation(original) or has_negation(sentence)):
            return []
        if has_negation(original) and not has_negation(sentence):
            return []
        return [sentence]
    if not 2 <= len(commands) <= 5 or any(not s for s in commands):
        return []
    if (has_negation(original) or has_negation(sentence) or "?" in original
            or re.search(r"\b(wenn|falls|oder|außer|erst|bis|nach|sobald|später|statt|ohne)\b", text)
            or re.search(r"^(wie|wann|wo|wer|warum|ist|sind)\b",text)
            or not re.search(r"\b(und|sowie|dann)\b|[;,]", text)):
        return []
    # Independent actions with different verbs must retain their original clauses.
    clauses = re.split(r"\s*(?:;|,|\bund\b|\bsowie\b)\s*", text)
    if (len(clauses)==len(commands) and len(set(clauses))==len(clauses)
            and all(cmd.casefold()==part and len(tokens(part))>=2
                    for part,cmd in zip(clauses,commands))):
        return commands
    # Verify a shared switch verb and the scope of each target.
    actions = {
        "ein": {"ein", "an", "einschalten", "anschalten", "anmachen", "einschalte"},
        "aus": {"aus", "ausschalten", "ausmachen", "ausschalte"},
    }
    fillers = tokens("schalte schalt mach mache bitte das die den der im in dem am auf hier und sowie dann jetzt")
    mentioned_areas = []
    for area in areas:
        count = len(re.findall(r"(?<!\w)" + re.escape(area) + r"(?!\w)", original, re.I))
        mentioned_areas.extend([tokens(area)] * count)
    if len(mentioned_areas) == 1:
        fillers.update(mentioned_areas[0])
    aliases = aliases or {}
    def normalized(s):
        for alias, primary in sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True):
            s = re.sub(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", primary, s, flags=re.I)
        return s
    def parse(s):
        words = tokens(normalized(s))
        return words - fillers - set.union(*actions.values()), {k for k,v in actions.items() if words & v}
    shared = shared_switch(original, areas)
    if shared and len(shared)==len(commands) and all(parse(src)==parse(cmd) for src,cmd in zip(shared,commands)):
        parsed = [parse(c) for c in commands]
        if (all(names and len(verb)==1 for names,verb in parsed)
                and len({frozenset(names) for names,_ in parsed})==len(parsed)):
            return commands
    if shared and (len(shared)!=len(commands) or any(
            parse(src)!=parse(cmd) for src,cmd in zip(shared,commands))):
        return []
    targets, verbs = parse(text)
    seen = set()
    for cmd in commands:
        names, verb = parse(cmd)
        if (not names or not names <= targets or len(verb)!=1 or not verb <= verbs
                or frozenset(names) in seen or re.search(r"[?!:\n]|\bund\b",cmd,re.I)):
            return []
        seen.add(frozenset(names))
    if set().union(*seen) != targets or len(verbs)!=1:
        return []
    return commands


def shared_switch(text, areas):
    """Split only simple shared-verb phrases, preserving each named room."""
    match = re.fullmatch(r"(.+?)\s+(einschalten|ausschalten|anmachen|ausmachen|ein|an|aus)", text.strip().rstrip(".!"), re.I)
    if not match:
        return None
    target, verb = match.groups()
    parts = re.split(r"\s+(?:und|sowie)\s+",target,flags=re.I)
    if len(parts) < 2:
        return None
    explicit = [re.search(r"\b(einschalten|ausschalten|anmachen|ausmachen|ein|an|aus)$",part,re.I) for part in parts[:-1]]
    if any(explicit):
        if all(explicit):
            return parts[:-1] + [parts[-1]+" "+verb]
        return None
    parts[0] = re.sub(r"^(?:bitte )?(?:schalte|mach|mache) ", "", parts[0], flags=re.I)
    light = re.fullmatch(r"(?:das )?(?:Licht|Beleuchtung) (?:in (?:der |dem )?|im )(.+)", parts[0], re.I)
    if light:
        rooms = [light[1]] + [re.sub(r"^(?:im |in (?:der |dem )?)","",s,flags=re.I) for s in parts[1:]]
        if all(name.casefold() in areas for name in rooms):
            parts = ["Licht in " + name for name in rooms]
    return [f"{s} {verb}" for s in parts]



def plan_is_control(text):
    if re.search(
        r"\b(?:schalt\w*|einschalten|ausschalten|anschalten|ausmachen|anmachen|dimme?|öffne|schließe|stelle|setze)\b|\b(?:an|aus)\s*[.!]*$",
        text,
        re.I,
    ):
        return True
    target = r"\b\w*(?:licht|lampe|rollladen|rollo|jalousie|heizung|thermostat|klima|steckdose|schalter|maschine|markise|lüfter|temperatur)\w*\b"
    setting = r"%|\d|\b(?:prozent|grad|stufe|helligkeit|position|temperatur)\b"
    return bool(re.search(target, text, re.I) and re.search(setting, text, re.I))


def requires_live_data(text):
    """Return whether an utterance asks for weather or a current measurement."""
    if re.search(r"\b(?:wetterbericht|wettervorhersage|wetterprognose|wetterlage|regenradar)\b", text, re.I):
        return True
    if re.search(r"\bwetter\b", text, re.I) and re.search(
        r"\b(?:aktuell\w*|momentan|jetzt|derzeit|heute|morgen|gerade|wie|wird)\b", text, re.I
    ):
        return True
    metric = r"\b(?:temperatur|außentemperatur|luftfeuchtigkeit|feuchtigkeit|luftdruck|verbrauch|leistung|co2|luftqualität|wind|niederschlag|warm|kalt)\b"
    current = r"\b(?:aktuell\w*|momentan|jetzt|derzeit|heute|gerade|wieviel|viel|wert|anzeige|zeigt|beträgt)\b"
    return bool(re.search(metric, text, re.I) and re.search(current, text, re.I))
