# Vor dem ersten öffentlichen Release

- Repository privat anlegen und den Inhalt des Projektordners ins Stammverzeichnis übernehmen. Nur den Quellcode aus diesem Projekt übernehmen. Keine HA-Konfiguration kopieren.
- In custom_components/assist_rewrite/manifest.json die Projekt-URL für documentation, die Issues-URL für issue_tracker und den eigenen GitHub-Namen mit @ in codeowners eintragen. Die Version vor dem ersten Release festlegen.
- Lizenz und Rechte der verwendeten Dateien prüfen und eine passende LICENSE ergänzen.
- Englische Texte prüfen. Die Spracherkennung und die Befehlsprüfung dieser Version sind auf Deutsch ausgelegt.
- GitHub Actions prüfen. Die Offline-Tests ersetzen keinen Integrationstest mit HA. HACS-Validierung und Hassfest vor einer HACS-Veröffentlichung ergänzen und prüfen.
- In einer Testinstallation mit harmlosen Geräten Vorschau, Verneinungen, Raumwechsel, Teilausfälle und Streaming prüfen. Die getesteten HA- und llama.cpp-Versionen dokumentieren. Einen Rückweg zur vorherigen Version testen.
- Vor der Freigabe den kompletten Git-Verlauf auf Schlüssel, Diagnosedaten und private Namen prüfen. Keine echten Prompt-Protokolle in Issues teilen.
- Erst nach Freigabe veröffentlichen und ein zur Manifest-Version passendes Release erstellen.

https://www.hacs.xyz/docs/publish/integration/
