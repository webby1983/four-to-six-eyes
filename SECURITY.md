# Sicherheit

## API-Schlüssel

- Schlüssel gehören ausschließlich in `four-to-six-eyes/einstellungen.json` (angelegt mit `einrichten.py`) oder in Umgebungsvariablen. Beide Wege sind per `.gitignore` von Git ausgeschlossen.
- Das gebaute Paket `dist/four-to-six-eyes.skill` enthält deine Schlüssel. Nicht weitergeben, nicht in Issues anhängen, nicht hochladen außer in dein eigenes Claude-Konto.
- Claude ist angewiesen, Schlüssel nie im Chat zu erfragen und `einstellungen.json` nie zu öffnen.
- Ist ein Schlüssel versehentlich öffentlich geworden: sofort beim Anbieter sperren und neu erstellen (OpenAI: platform.openai.com › API keys, Google: aistudio.google.com › API keys). Ein Löschen aus dem Git-Verlauf allein reicht nicht.

## Daten

- Der Skill pseudonymisiert Sachverhalte vor jedem Aufruf. Die Verantwortung für die Eingaben bleibt beim Anwender.
- Gemini Free Tier: Google darf Eingaben zur Produktverbesserung verwenden. Für vertrauliche Daten den Paid Tier nutzen.

## Schwachstellen melden

Bitte keine öffentlichen Issues für Sicherheitslücken. Melde sie über „Report a vulnerability“ im Tab *Security* dieses Repositorys.
