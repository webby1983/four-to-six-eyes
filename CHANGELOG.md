# Änderungen

## 1.0.0 – Dezember 2026

- Erste öffentliche Version.
- Zusammenführung der bisherigen Skills „vier-augen“ (GPT) und „vier-augen-gemini“ zu einem Skill.
- Neu: Sechs-Augen mit GPT und Gemini gleichzeitig (`--anbieter beide`), gemeinsamer Kostenausweis.
- Neu: kostenloser Verbindungstest mit Anleitung zur Domain-Freigabe.
- Neu: `einrichten.py` fragt Schlüssel verdeckt ab und baut das Skill-Paket; Schlüssel und Pakete sind per `.gitignore` ausgeschlossen.
- Modelle und Preise getrennt in `modelle.json`.
- GPT: Standard-Ausgabelimit von 4.000 auf 8.000 Tokens erhöht, abgeschnittene Antworten werden gekennzeichnet.
- Anweisungen an die Modelle: Pseudonyme werden nicht mehr als fehlende Angaben gewertet.
