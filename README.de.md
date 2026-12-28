![Assist Rewrite Logo](brand/logo.png)

# Assist Rewrite

[English documentation](README.md) · [Issues](https://github.com/JLIspace/Assist-Rewrite/issues)

Assist Rewrite ist ein experimenteller Conversation-Agent für Home Assistant. Ein lokales Sprachmodell rekonstruiert ein deutsches Sprachtranskript. Home Assistants nativer Conversation-Agent interpretiert Gerätebefehle und führt sie aus. Optional kann ein zweiter Modellaufruf allgemeine Wissensfragen beantworten.

Das Repository basiert auf dem bereitgestellten GitHub-Archiv 0.6.0. Es ist kein veröffentlichtes Release und wurde noch nicht in einer laufenden Home-Assistant-Installation geprüft. Die tatsächlich vorhandenen Funktionen und offenen Prüfungen stehen in [Architektur und Audit](ARCHITECTURE.md).

## Funktionen

- Native Home-Assistant-Conversation-Entity sowie Einrichtung, Reconfigure und Optionen über die Oberfläche.
- Anfragen an einen OpenAI-kompatiblen `/v1/chat/completions`-Endpunkt, einschließlich llama.cpp.
- Korrigiert jeweils eine deutsche Eingabe, ohne Gesprächsverlauf oder Home-Assistant-Werkzeuge an das Modell zu senden.
- Erstellt ein deterministisches Prompt-Vokabular aus für Assist freigegebenen Entitäten, Entitätsaliasen, Bereichen und Bereichsaliasen. Gerätenamen werden im aktuellen Code nicht als eigene Vokabulareinträge ergänzt.
- Ermittelt den Bereich eines Sprachsatelliten und ergänzt ihn als Kontext.
- Übergibt den korrigierten Text samt ursprünglichem Anfragekontext an den nativen Home-Assistant-Agenten.
- Enthält Vorschau, vorsichtige Mehrfachbefehlsaufteilung, optionalen Wissens-Fallback, Streaming der abschließenden LLM-Antwort über die Home-Assistant-ChatLog-Delta-API, optionales Prompt-Warmup und eine Diagnosehistorie der letzten 25 Anfragen im Arbeitsspeicher.

Das Rewrite-LLM erhält keine Home-Assistant-Werkzeuge und ruft keine Geräte-Dienste auf. Es wählt zwischen `STEUERUNG` für Geräteaktionen, `ABFRAGE` für aktuelle HA-Zustände und Messwerte, `WISSEN` für allgemeine Fragen und `UNKLAR` für Unsicheres. Nur allgemeines Wissen geht an den Wissens-Fallback; Steuerung und Abfrage übernimmt der native Home-Assistant-Agent. Das Modell sieht keine Live-Zustände und beantwortet keine aktuellen HA-Abfragen selbst.

## Verarbeitungskette

```text
Sprachsatellit / Chat
  -> Home-Assistant-Spracherkennung (bei Sprache)
  -> Assist Rewrite: ein lokaler Rewrite-Aufruf
  -> nativer Home-Assistant-Conversation-Agent (nur Gerätebefehle)
  -> Antwort von Home Assistant

Allgemeinwissen, falls aktiviert und Vorschau aus:
  Assist Rewrite -> ein lokaler Antwortaufruf -> Home-Assistant-ChatLog-Deltas
```

Nur die abschließende LLM-Fallback-Antwort kann während der Generierung streamen. Eine einzelne Antwort des nativen Agents wird gepuffert und nach Rückkehr des Aufrufs als Deltas weitergegeben. Ergebnisse aus Mehrfachbefehlen werden nach den nacheinander ausgeführten nativen Aufrufen zusammengeführt. Der tatsächliche Piper-TTS-Pfad wurde nicht in einem Integrationstest geprüft.

## Installation

### HACS oder Marketplace als Custom Repository

Das Repository muss öffentlich sein und einen Release oder einen Standard-Branch enthalten, bevor andere es installieren können. Ab Home Assistant 2026.11 ersetzt der integrierte Marketplace die separate HACS-Integration; Home Assistant 2026.10 und älter verwendet HACS. Beide nutzen denselben Katalog und dasselbe `hacs.json`-Format ([offizielle Übergangsnotiz](https://github.com/hacs/documentation/blob/main/source/docs/marketplace.md)). Folge dem Custom-Repository-Ablauf deiner Home-Assistant-Version.

1. `JLIspace/Assist-Rewrite` als benutzerdefiniertes Integrations-Repository hinzufügen.
2. **Assist Rewrite** auswählen und installieren.
3. Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Assist Rewrite** suchen.

Workflows für HACS-Validierung und Hassfest sind enthalten. Für die Veröffentlichung fehlen noch Repository-Einstellungen, eine Lizenzentscheidung und erfolgreiche Prüfungen.

### Manuelle Installation

1. `custom_components/assist_rewrite` nach `<config>/custom_components/assist_rewrite` kopieren.
2. Home Assistant neu starten.
3. **Assist Rewrite** unter **Einstellungen → Geräte & Dienste** hinzufügen.

Für ein Update zuerst den bestehenden Integrationsordner sichern, durch den neuen Ordner ersetzen und Home Assistant neu starten. Im Menü des Integrationseintrags **Reconfigure** wählen, um Server-URL/IP, Modellalias oder API-Schlüssel zu ändern. Ein leeres Schlüsselfeld behält den gespeicherten Schlüssel. Eine vollständige `http://`- oder `https://`-URL mit Hostname/IP, Port und `/v1` eingeben. Beim Speichern wird die Erreichbarkeit nicht geprüft. Beim Speichern der Optionen schreibt das Formular seine bekannten Felder; entfernte oder unbekannte alte Optionsschlüssel werden nicht migriert.

## Lokalen llama.cpp-Server konfigurieren

Starte eine aktuelle `llama-server`-Version mit einem zum Modell passenden Chat-Template. Das folgende Beispiel nutzt Platzhalter und bindet an alle Interfaces, damit Home Assistant einen getrennten Server erreichen kann. Beschränke den Zugriff mit einer Firewall und nutze ein vertrauenswürdiges Netz oder TLS-Terminierung. Stelle den Port nicht öffentlich ins Internet.

```sh
export ASSIST_REWRITE_API_KEY='replace-with-a-long-random-secret'
llama-server \
  --model /models/example-instruct.gguf \
  --alias assist-model \
  --ctx-size 4096 \
  --threads 4 \
  --api-key "$ASSIST_REWRITE_API_KEY" \
  --host 0.0.0.0 \
  --port 8080
```

Trage in Home Assistant eine Basisadresse wie `https://llm.example.invalid/v1` ein (ersetze sie durch deinen erreichbaren Endpunkt), den Modellalias `assist-model` und denselben API-Schlüssel. Die Integration hängt `/chat/completions` an die Basisadresse an. Optionen von llama.cpp können sich ändern; siehe die [Server-Dokumentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

## Konfigurationsoptionen

Die Ersteinrichtung und **Reconfigure** speichern Server-URL, Modellalias und API-Schlüssel. Die Optionen-Seite steuert die übrigen Einstellungen. Beim Speichern wird die Erreichbarkeit des Endpunkts aktuell nicht geprüft.

| Option | Standard | Bedeutung |
| --- | --- | --- |
| API-Basis-URL | Erforderlich | Vollständige `http://`- oder `https://`-URL mit Hostname oder IP-Adresse, Port und `/v1`. Die Integration ergänzt `/chat/completions`. |
| Modellalias | `home-llama` | Modellname im Feld `model` der Anfrage. |
| API-Schlüssel | Erforderlich | Wird als HTTP-Bearer-Token gesendet. |
| Nur Vorschau | Ein | Zeigt den geplanten Befehl und ruft den nativen Agenten nicht auf. Verhindert auch den Wissens-Fallback. |
| Zusätzliche Hinweise | Leer | Text, der an das automatisch zusammengestellte Entitäts- und Bereichsvokabular angehängt wird. |
| Rewrite-Systemprompt | Deutscher Standardprompt | Prompt zur Rekonstruktion. Das automatische Vokabular und feste Sicherheitsregeln folgen danach. Die Optionen zum Ersetzen der gespeicherten Rewrite- oder Antwort-Vorlage übernehmen beim Speichern jeweils einmalig den aktuellen Standard. |
| Rewrite-Temperatur | `0` | Temperatur des Rewrite-Aufrufs zwischen 0 und 1. |
| Wissens-Fallback | Aus | Erlaubt einen zweiten Modellaufruf bei `WISSEN` für allgemeine Fragen. Erkannte Wetter- und aktuelle Messwertabfragen gehen bei ausgeschalteter Vorschau direkt an den nativen Home-Assistant-Agenten, auch wenn der Wissens-Fallback aus ist. |
| Antwort-Systemprompt | Deutscher Standardprompt | Prompt für kurze gesprochene Wissensantworten. Er erhält weder Entitätsliste noch Gesprächsverlauf. |
| Antwort-Temperatur | `0` | Temperatur der Fallback-Antwort zwischen 0 und 1. |
| Rewrite-Tokenlimit | `64` | Ausgabelimit des Korrekturaufrufs zwischen 16 und 512 Tokens. Bei bestehenden Einträgen ohne diese Option gilt 64. |
| Antwort-Tokenlimit | `96` | Unabhängiges Ausgabelimit des Fallbacks zwischen 16 und 512 Tokens. |
| Antwort streamen | Ein | Aktiviert ChatLog-Deltas für die abschließende LLM-Fallback-Antwort, falls Home Assistant einen Listener bereitstellt. |
| Prompt-Cache vorwärmen | Aus | Einmaliger Warmup nach Start oder Optionsänderung. Eine echte Anfrage bricht das Warmup ab; es gibt kein regelmäßiges Nachladen. |
| Diagnose speichern | Ein | Behält bis zu 25 Anfragespuren im Arbeitsspeicher. Prompts und Modellantworten stehen in getrennten Codeblöcken; Prompt-/Cache- und Ausgabe-/Geschwindigkeitswerte erscheinen, wenn der Endpunkt sie meldet. Anfragen sind optisch getrennt. Beim Ausschalten wird die Historie geleert. |

## Beispielhafte Spracheingaben

Zuerst in der Vorschau prüfen:

- „Schalte Licht und Kaffeemaschine ein.“
- „Schalte das Licht in Küche und Wohnzimmer aus.“
- „Schalte das Licht aus und die Kaffeemaschine ein.“
- „Wie hoch ist der Eiffelturm?“

Die Implementierung unterstützt derzeit nur Deutsch. Die Aufteilung von Mehrfachbefehlen ist konservativ, erlaubt höchstens fünf Befehle, prüft Mehrdeutigkeit und Verneinungen vor dem ersten Aufruf und führt Befehle nacheinander aus. Bei einem Fehler werden folgende Befehle übersprungen; bereits erfolgreiche Aktionen werden nicht zurückgerollt.

## Datenschutz und Sicherheit

- Der konfigurierte Endpunkt erhält die Nutzereingabe und bei Rewrite-Anfragen das Vokabular freigegebener Entitätsnamen, Entitätsaliasen, Bereichsnamen und Bereichsaliasen. Falls ermittelt, wird außerdem der Satellitenbereich mitgesendet.
- Die optionale Antwortanfrage erhält Nutzereingabe und Satellitenbereich, aber keine Entitätsliste und keinen Gesprächsverlauf.
- Der API-Schlüssel liegt im Home-Assistant-Config-Entry und wird im `Authorization`-Header gesendet. Normale Logs der Integration verwenden Statuscodes oder Ausnahmetypen, nicht den Schlüssel. Server- und Reverse-Proxy-Logs sind separat zu prüfen.
- Unverschlüsseltes HTTP überträgt Prompts und Schlüssel im Netzwerk. HTTPS oder ein isoliertes, vertrauenswürdiges Netz verwenden.
- Die Diagnosehistorie kann private Namen, Eingaben, Modellausgaben und vollständige Prompts enthalten. Sie bleibt im Arbeitsspeicher und geht bei Neustart oder Entladen verloren. Vor dem Teilen prüfen.
- Die Vorschau verhindert nur Aktionen, die diese Integration auslösen würde. Eine Assist-Pipeline kann Eingaben bereits behandeln, bevor sie diesen Conversation-Agenten erreichen.
- Bei ausgeschalteter Vorschau wird korrigierter Text an den nativen Home-Assistant-Agenten gesendet. Ein Modell kann weiterhin falsch korrigieren; zunächst mit harmlosen Entitäten testen.

## Bekannte Einschränkungen

- Aktuell ist nur deutsches Rewrite implementiert und die Conversation-Entity meldet nur `de` als unterstützte Sprache.
- Entitätsaliase und Bereiche werden ergänzt, Gerätenamen aber nicht separat in das Prompt-Vokabular aufgenommen.
- Endpunkt, Modell und API-Schlüssel lassen sich über **Reconfigure** ändern; die Verbindung wird beim Speichern nicht geprüft. Unbekannte ältere Optionsschlüssel werden beim Speichern der Optionen nicht migriert.
- Mehrfachbefehle laufen nacheinander und können teilweise ausgeführt werden. Es gibt weder Rollback noch eine nachträgliche Zustandsprüfung.
- Gleichzeitige Satellitenanfragen teilen den Modellserver und die Diagnose-Deque im Arbeitsspeicher. Eine integrationsweite Warteschlange oder Parallelitätsgrenze gibt es nicht.
- Fallback und Warmup nutzen llama.cpp-spezifische Anfragefelder (`cache_prompt`, `chat_template_kwargs`, `stream_options`). Die Kompatibilität mit anderen OpenAI-kompatiblen Backends ist nicht belegt.
- Die vorhandenen Tests simulieren Home-Assistant-Schnittstellen und einen lokalen HTTP-Server. Sie belegen keine Kompatibilität mit einer bestimmten Home-Assistant-Version, keinem Piper-Pfad und keinem realen Sprachsatelliten.
- Es wurde keine Lizenz festgelegt. Vor einer Weiterverteilung muss die Repository-Inhaberin oder der Repository-Inhaber eine auswählen.

## Fehlersuche

| Problem | Prüfen |
| --- | --- |
| Integration erreicht das Modell nicht | Basis-URL mit `/v1`, Erreichbarkeit aus Home Assistant, Modellalias und API-Schlüssel prüfen. Serverlogs ohne Zugangsdaten prüfen. |
| Rewrite meldet einen nicht verfügbaren Sprachdienst | Modellserver, Firewall, TLS-Zertifikat, Endpunktpfad und Antwortzeit innerhalb von 12 Sekunden prüfen. |
| In der Vorschau erfolgt keine Aktion | Das ist beabsichtigt. Vorgeschlagenen Befehl kontrollieren und Vorschau erst für einen Test ausschalten. |
| Wissensantwort wird nicht aufgerufen | Vorschau aus, Fallback an und Rewrite-Ausgabe `WISSEN` erforderlich. Steuerungsähnliche Eingaben werden vom Fallback blockiert. |
| Prompt oder Raumname stimmt nicht | Diagnose sowie Home-Assistant-Entitäts-/Bereichsregister und Assist-Freigaben prüfen. Private Daten vor dem Teilen aus der Diagnose entfernen. |
| Streaming stoppt oder verzögert sich | SSE-Unterstützung des Endpunkts, ChatLog-Listener, Server-Timeouts und Diagnosezeiten prüfen. Der Offline-Test deckt Piper nicht ab. |
| Mehrfachbefehl wurde teilweise ausgeführt | Bei erstem Fehler stoppt die Integration; vorher erfolgreiche Aktionen bleiben bestehen. Diagnoseschritte und tatsächlichen Gerätezustand prüfen. |

## Entwicklungsprüfungen

```sh
python -m pip install -r requirements_test.txt
python tests/check.py
python tests/rooms.py
python -m unittest discover -s tests -p 'test_*.py'
```

Dies sind simulierte Offline-Prüfungen, keine Home-Assistant-Integrationstests. CI führt zusätzlich HACS-Repository-Validierung und Hassfest aus. Siehe [CONTRIBUTING.md](CONTRIBUTING.md), [ARCHITECTURE.md](ARCHITECTURE.md) und [ROADMAP.md](ROADMAP.md).
