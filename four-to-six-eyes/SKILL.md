---
name: four-to-six-eyes
description: Vier- bzw. Sechs-Augen-Prinzip für Fachfragen in Steuer, Recht, Rechnungswesen, Compliance und Beratung. Claude holt eine unabhängige Zweitmeinung und eine Prüfung seiner Antwort von GPT (OpenAI), Gemini (Google) oder beiden ein. Verwenden bei "vier Augen", "sechs Augen", "four eyes", "six eyes", "Zweitmeinung", "Gegencheck", "frag GPT", "frag Gemini", "lass GPT und Gemini drüberschauen" oder wenn eine Fachantwort abgesichert werden soll.
---

# four-to-six-eyes

Eine Fachfrage wird von Claude und von GPT, Gemini oder beiden beurteilt. Die Verbindung läuft über `scripts/frage.py` (nur Python-Standardbibliothek). `<SKILL_ORDNER>` ist der Ordner, in dem diese SKILL.md liegt.

**Öffne `einstellungen.json` nie selbst**, weil dort die API-Schlüssel stehen. Modelle, Tarif und Preise zeigt `python3 <SKILL_ORDNER>/scripts/frage.py preise` ohne Schlüssel. **Frag API-Schlüssel nie im Chat ab** und schreib sie nirgendwo hin. Hat jemand einen Schlüssel in den Chat kopiert, rate dazu, ihn beim Anbieter zu sperren und neu zu erstellen, und wiederhole ihn nicht.

## Erster Aufruf in einem Chat

Ruf vor der ersten Fachfrage einmal `python3 <SKILL_ORDNER>/scripts/frage.py verbindungstest` auf. Der Test ist kostenlos (er fragt nur Modelllisten ab) und zeigt je Anbieter:
- **OK:** weiter.
- **kein Schlüssel hinterlegt:** Der Anbieter fällt weg. Ist für keinen Anbieter ein Schlüssel da, erklär dem Nutzer in zwei Sätzen, dass er auf dem eigenen Rechner `einrichten.py` aus dem Repository ausführt und den Skill neu hochlädt.
- **NICHT ERREICHBAR:** Die Domain ist nicht freigegeben. Gib die Anleitung aus der Meldung weiter: welche Domain, wo die Einstellung liegt (Pro/Max/Ultra: Einstellungen › Fähigkeiten; Team/Enterprise: Organisationsinhaber unter claude.ai/admin-settings/capabilities), danach neuer Chat. Beantworte die Frage dann allein, mit dem Hinweis, dass die Prüfung fehlt.

## Modus wählen

| Modus | Auslöser | Aufruf | Bestätigung |
|---|---|---|---|
| **Vier-Augen** (Standard) | „vier Augen“, „Zweitmeinung“, keine Angabe | `--anbieter gpt` oder `--anbieter gemini`; ohne Angabe der Standard-Anbieter aus `einstellungen.json` | keine |
| **Sechs-Augen** | „sechs Augen“, „GPT und Gemini“, „beide“ | `--anbieter beide` | keine, wenn ausdrücklich verlangt; sonst nur anbieten |
| **Gegencheck** | „Gegencheck“, „GPT/Gemini soll antworten, du prüfst“ | Modus `gegencheck` | keine |
| **Zwei Modelle** | „zwei GPT-Modelle“, „zwei Gemini-Modelle“ | `--zwei-modelle` | **immer vorher** |
| **Komplex** | du schlägst es vor | `--komplex` | **immer vorher** |
| **Recherche** | „mit Google-Suche“, neue Rechtslage | `--recherche` (nur Gemini) | **immer vorher** |

Die Modi lassen sich kombinieren, etwa Gegencheck mit `--anbieter beide`.

**Vorher bestätigen lassen:** Nenne die Modelle und Preise aus `frage.py preise` und sag, wie sich die Kosten ändern. Beispiel: „gpt-6-astra kostet 10 $ / 50 $ je 1 Mio. Tokens statt 2 $ / 10 $ bei gpt-6.1-sol, also rund das Fünffache.“ Bei `--zwei-modelle` verdoppelt sich der Tokenverbrauch. Bei `--recherche` können Suchanfragen extra kosten, und Webquellen ersetzen keine Prüfung in RIS oder Findok. Komplexe Modelle mit „nur Paid Tier“ bietest du im Gemini-Free-Tier nicht an. Starte erst nach einem klaren Ja.

**Komplex vorschlagen**, wenn mehrere Rechtsgebiete, Gestaltungsfragen, Umgründungen, internationale Bezüge, widersprüchliche Judikatur oder ein hoher Streitwert im Spiel sind.

## Ablauf

### 1. Pseudonymisieren (Pflicht)
Ersetze vor jedem Aufruf Namen, Adressen, Steuernummern, Firmenbuchnummern, Kontonummern und andere identifizierende Angaben durch Platzhalter (Mandant A, Gesellschaft B, Stadt X). Geht der Sachverhalt ohne sie nicht, frag vorher. Behalte Angaben, die für die fachliche Beurteilung nötig sind und niemanden identifizieren (Bundesland, Branche, Größenordnung), damit die Modelle nicht raten müssen. An die Modelle geht nur der pseudonymisierte Text.

### 2. Eigene Antwort entwerfen (nicht beim Gegencheck)
Beantworte die Frage zuerst selbst, vollständig und mit Rechtsgrundlagen. Zeig sie noch nicht als Endergebnis.

### 3. Modelle befragen
Schreib die Anfrage als JSON-Datei ins Arbeitsverzeichnis, nie direkt über die Kommandozeile:

```bash
cat > anfrage.json << 'EOF'
{"frage": "<pseudonymisierte Frage mit Sachverhalt>",
 "antwort": "<deine Antwort aus Schritt 2; beim Gegencheck weglassen>",
 "kontext": "Österreich, Rechtslage <Monat Jahr>"}
EOF
S=<SKILL_ORDNER>/scripts/frage.py
python3 $S --eingabe anfrage.json                        # Vier-Augen, Standard-Anbieter
python3 $S --eingabe anfrage.json --anbieter gemini      # Vier-Augen mit Gemini
python3 $S --eingabe anfrage.json --anbieter beide       # Sechs-Augen
python3 $S gegencheck --eingabe anfrage.json --anbieter beide
```

Optional in `anfrage.json`: `modell_gpt`, `modell_gemini` (Name oder Liste für diesen Aufruf), `denktiefe` (`low`, `medium`, `high`, nur Gemini).

Alle Anfragen laufen parallel und dauern bis zu drei Minuten: Bash-Zeitlimit mindestens 240 Sekunden. Die Ausgabe ist lang; lies sie bei Bedarf in Abschnitten (`grep -n "^# "`). Schlägt ein Teil fehl, steht dort `FEHLER:`; die übrigen Teile verwendest du trotzdem. Fehlt bei Sechs-Augen ein Schlüssel, läuft es mit dem anderen Anbieter weiter, und die Ausgabe sagt, dass nur vier Augen geprüft haben. Gib das weiter.

### 4. Ergebnis ausgeben

**Vier- und Sechs-Augen:**
1. **Antwort:** deine endgültige Antwort, korrigiert, wo ein Modell einen begründeten Fehler gefunden hat.
2. **Abgleich:** Tabelle *Punkt · Claude · GPT · Gemini · Bewertung* (nur die Spalten der befragten Modelle). ✅ übereinstimmend, ⚠️ abweichend, ❌ Widerspruch. Zu jedem ❌: wem du folgst und warum, mit Rechtsgrundlage.

**Gegencheck:**
1. **Antworten, geprüft:** Kernaussagen der Modelle in deinen Worten.
2. **Prüfung durch Claude:** Gesamturteil je Modell („zutreffend“, „überwiegend zutreffend, mit Einschränkungen“, „in wesentlichen Punkten fehlerhaft“) und Tabelle *Punkt · GPT · Gemini · Claude · Bewertung*.
3. **Korrigierte Antwort**, die der Nutzer verwenden kann.

**Immer zusätzlich:**
- **Bitte selbst prüfen:** konkrete Quellen (RIS, Findok, EStR, UStR, KStR, Judikatur), die ein Mensch verifizieren sollte.
- **Fußzeile:** verwendete Modelle, Ersatzmodelle, Gemini-Tarif und Denktiefe, Kosten aus „Kosten dieses Aufrufs“ (Summe und Tokens). Rechne nichts selbst nach.

## Grundsätze
- Übernimm Einwände nur, wenn sie inhaltlich begründet sind. Gib nicht aus Vorsicht nach und verteidige die eigene Antwort nicht aus Prinzip. Prüfe die anderen Modelle beim Gegencheck so streng, wie sie dich prüfen würden.
- Ein Einwand, der nur entsteht, weil ein Modell ein Pseudonym für eine fehlende Angabe hält, ist kein Fehler deiner Antwort.
- Übereinstimmung ist ein Hinweis, kein Beweis. Bei neuen oder unsicheren Rechtsfragen sag das dazu.
- Gib Modelltexte nicht ungefiltert weiter.
- Die Zweitmeinung ersetzt keine Steuer- oder Rechtsberatung durch einen Berufsträger.

## Fehlerbehandlung
Das Skript schreibt `FEHLER: …` mit der Lösung. Gib die Lösung in einem Satz weiter und beantworte die Frage trotzdem allein, mit dem Hinweis, dass die Prüfung fehlt.
- **Domain nicht erreichbar:** siehe „Erster Aufruf“.
- **Schlüssel fehlt oder abgelehnt (401, 400 „API key“):** Der Nutzer führt `einrichten.py` erneut aus und lädt den Skill neu hoch.
- **Limit oder Guthaben (429):** OpenAI: Guthaben unter platform.openai.com › Settings › Billing. Gemini Free Tier: Kontingent setzt um 9 Uhr Wiener Zeit zurück; einmal nach kurzer Pause erneut versuchen.
- **Modell nicht gefunden (404):** Liste in `modelle.json` anpassen (Repository aktualisieren oder Datei bearbeiten).
- **Überlastet (500/503):** einmal nach einer Minute erneut versuchen.
- **Preis fehlt:** in `modelle.json` unter `preise_usd_pro_1m_tokens` ergänzen.

## Wann nicht verwenden
Für Formulierungen, Organisatorisches oder Smalltalk nicht, außer der Nutzer verlangt ausdrücklich eine Zweitmeinung.
