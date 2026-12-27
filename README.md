# Assist Rewrite 0.6.0

Experimenteller deutschsprachiger Conversation-Agent für Home Assistant. Ein lokales LLM korrigiert die Spracheingabe, Home Assistant führt Gerätebefehle aus. Allgemeine Fragen kann das Modell direkt beantworten.

## Ersteinrichtung

1. Einen vertrauenswürdigen llama.cpp-Server mit Chat-Completions-Endpunkt und API-Schlüssel bereitstellen. Alle für Assist freigegebenen Namen, die Transkription und gegebenenfalls der Sprecherraum werden an diesen Server gesendet. HTTP überträgt die Daten einschließlich Schlüssel unverschlüsselt.
2. Den Ordner `custom_components/assist_rewrite` nach `/config/custom_components/` kopieren. Home Assistant neu starten.
3. Unter Einstellungen → Geräte & Dienste → Integration hinzufügen nach Assist Rewrite suchen. API-Basis einschließlich `/v1`, Modellalias und API-Schlüssel eintragen. Beispiel für eine Basisadresse ist `http://llama-server.local:8080/v1`.
4. Den Agenten im Sprachassistenten auswählen und mit der Vorschau testen. Bei bevorzugter lokaler Verarbeitung kann HA Befehle vor dem Agenten ausführen. Für reine Vorschautests diese Option ausschalten. Die Vorschau schützt nur Anfragen, die diesen Agenten erreichen.

## Update

Sichere den alten Ordner außerhalb von custom_components. Ersetze /config/custom_components/assist_rewrite durch den gleichnamigen Ordner im ZIP. Starte Home Assistant Core neu. Der Modellserver bleibt unverändert. Vorhandene Einstellungen werden weiterverwendet, die bisherige Option für Ziel-Fehler entfällt. Teste zunächst unter Einstellungen → Geräte & Dienste → Assist Rewrite → Konfigurieren → Einstellungen mit aktivierter Vorschau. Die Vorschau schaltet keine Geräte. Deaktiviere sie für den Echtbetrieb.

## Befehle und Antworten

Der Agent ergänzt den gespeicherten Korrekturprompt automatisch um kurze Regeln. Die letzte Anweisung im Prompt hat Vorrang. Allgemeinwissen und Unterhaltung sollen WISSEN ergeben. Nur dieses Signal erlaubt bei aktiviertem Fallback eine freie Antwort. UNKLAR bedeutet Rückfrage. Frühere Anweisungen, bei allgemeinen Fragen UNKLAR zu senden, bitte aus eigenen Prompts entfernen. Assist-Fehler bleiben erhalten, auch wenn no_intent_match oder no_valid_targets zurückkommt. Ein Modell kann Fragen weiterhin falsch einordnen.

Einzelbefehle bleiben Klartext. Bis zu fünf Teilbefehle passen in eine Zeile mit Semikolon. Vor dem Ausführen wird die gesamte Aufteilung geprüft. Einfache gemeinsame Schaltverben werden auch bei unverändertem Modelltext aufgeteilt. Die Integration prüft Zielwörter und Schaltverben konservativ. Getrennte vollständige Anweisungen mit unterschiedlichen Aktionen müssen bei der Prüfung im Original erkennbar sein. Komplexe Bedingungen, Zeitpläne und beliebige Umformulierungen mehrerer Geräte werden nicht zuverlässig unterstützt. Sprachmodelle können Ziele verwechseln. Gib nur geeignete Geräte für Assist frei.

Beispiele zum Prüfen in der Vorschau

- Licht und Kaffeemaschine einschalten
- Licht in Küche und Wohnzimmer ausschalten
- Licht aus und Kaffeemaschine einschalten
- Wie hoch ist der Eiffelturm?

Assist verarbeitet die Teilbefehle nacheinander mit dem ursprünglichen Geräte- und Satellitenkontext. Beim ersten Fehler endet die Folge. Bereits ausgeführte Befehle bleiben wirksam. Erfolg entspricht der Rückmeldung von Assist. Der physische Zustand wird nicht nachgemessen.

## Räume und Diagnose

Der Bereich der Satelliten-Entität hat Vorrang vor dem zugehörigen Gerät und der Geräte-ID der Eingabe. Bei unbekanntem Standort wird kein Raum ergänzt. Der Standort steht am Ende der Systemnachricht für beide Modellaufrufe. Der Fallback bekommt keine Geräteliste. Die erste Stufe bekommt die Assist-Namen und Räume. Der Agent speichert keinen LLM-Verlauf.

Unter Konfigurieren → Letzte Anfragen und Diagnose stehen bis zu 25 Anfragen im RAM. Je fünf pro Seite. Die Übersicht und die vollständig gesendeten Nachrichten stehen in getrennten Markdown-Codeblöcken. Ein Fallback-Prompt erscheint nur bei tatsächlichem Aufruf. Kopieren per Textauswahl, eigene Kopierbuttons sind nicht enthalten. Die Historie enthält private Namen und Eingaben. Vor dem Teilen prüfen. Abschalten oder Neustart leert die Historie. Unabhängige Serverlogs bleiben bestehen. Die Agentenzeit schließt STT und Audiowiedergabe aus. Whisper-Zeiten stehen im Assist-Pipeline-Protokoll.

Optionales Vorwärmen nach 30 Sekunden lädt die gemeinsamen Präfixe ohne Satellitenstandort. Eine echte Anfrage unterbricht das Vorwärmen. Es erfolgt kein regelmäßiges Nachladen. Streaming bleibt für die letzte Antwort optional.

## Lokale Tests

python tests/check.py und python tests/rooms.py verwenden simulierte HA-Schnittstellen. Der HTTP-Test benötigt aiohttp.
