# four-to-six-eyes

![Claude Skill](https://img.shields.io/badge/Claude-Skill-D97757) ![GPT](https://img.shields.io/badge/OpenAI-GPT-412991) ![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4) ![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB) ![Abhängigkeiten](https://img.shields.io/badge/Abh%C3%A4ngigkeiten-keine-success) ![Lizenz](https://img.shields.io/badge/Lizenz-MIT-green)

**Das Vier-Augen-Prinzip für KI-Antworten.** Claude beantwortet eine Fachfrage, GPT und/oder Gemini geben eine unabhängige Zweitmeinung ab und prüfen Claudes Antwort. Vier Augen reichen meist, sechs, wenn es um Haftung geht.

Entwickelt für Fachfragen in Steuer, Recht, Rechnungswesen und Compliance, mit Pseudonymisierung, Kostenausweis je Aufruf und einer Abgleichstabelle, die Widersprüche offenlegt.

*English summary below · Slovenské zhrnutie nižšie.*

---

## Warum

Ein einzelnes Sprachmodell klingt immer überzeugt, auch wenn es irrt. In der Beratung ist genau das das Haftungsrisiko. Banken und Kanzleien lösen das seit Jahrzehnten mit dem Vier-Augen-Prinzip. Dieser Skill überträgt es auf KI:

- **Unabhängig:** Das zweite Modell beantwortet die Frage zuerst, ohne Claudes Antwort zu sehen. Erst danach prüft es Claudes Entwurf.
- **Nachvollziehbar:** Jede Abweichung landet in einer Tabelle mit ✅ ⚠️ ❌ und der Entscheidung, wem gefolgt wird und warum.
- **Mandantentauglich:** Pseudonymisierung vor jedem Aufruf, keine Speicherung bei OpenAI, Hinweis auf den Gemini-Tarif.
- **Kostentransparent:** Jede Antwort endet mit den Kosten in USD. Ein typischer Sechs-Augen-Durchgang kostet einige Cent.

### Aus der Praxis

Eine Umsatzsteuerfrage zur pauschalierten Land- und Forstwirtschaft (§ 22 UStG, 10 % an Private, 13 % an Unternehmer), geprüft mit sechs Augen:

| Punkt | Claude | GPT | Gemini | Ergebnis |
|---|---|---|---|---|
| 10 % / 13 % nach § 22 UStG | korrekt | korrekt | „unzulässig“ | ❌ Gemini irrt; § 22 Abs 1 sieht genau diese Teilung vor |
| Rücktrittsausnahme FAGG | § 18 Abs 1 Z 4 | **Z 5** | **Z 5** | ❌ Claude korrigiert seinen Zitierfehler |
| Liebhaberei-Risiko | nicht erwähnt | am Rande | **ausgearbeitet** | ✅ berechtigte Ergänzung übernommen |

Jedes der drei Modelle hat mindestens einmal danebengelegen, und jedes hat etwas gefunden, das die anderen übersehen hatten. Genau dafür ist der Skill da.

## Wie es sich von anderen Multi-Modell-Projekten unterscheidet

Projekte wie *LLM Council* lassen Modelle über Architektur- oder Code-Fragen debattieren. four-to-six-eyes ist für **fachliche Absicherung** gebaut: Rechtsgrundlagen statt Meinungen, Pseudonymisierung statt Rohdaten, Prüfliste für den Menschen statt Mehrheitsentscheid. Es läuft direkt als Claude-Skill, ohne eigenen Server, ohne Abhängigkeiten, nur mit der Python-Standardbibliothek.

---

## Was der Skill macht

| Modus | Wer prüft | Wofür |
|---|---|---|
| **Vier-Augen** | Claude + GPT *oder* Claude + Gemini | Standard für Fachfragen |
| **Sechs-Augen** | Claude + GPT + Gemini | kritische Fragen, hoher Streitwert, Haftungsrisiko |
| **Gegencheck** | GPT/Gemini antworten allein, Claude prüft | wenn Claude nicht vorgreifen soll |
| **Zwei Modelle** | zwei Modelle desselben Anbieters | Vergleich innerhalb eines Anbieters |
| **Komplex** | stärkstes Modell je Anbieter | mehrere Rechtsgebiete, Gestaltungsfragen |
| **Recherche** | Gemini mit Google-Suche | neue Rechtslage, mit Quellenliste |

Jede Ausgabe endet mit den Kosten des Aufrufs in USD, je Teil und gesamt.

## Voraussetzungen

- Claude mit aktivierter Code-Ausführung (Pro, Max, Ultra, Team oder Enterprise)
- mindestens ein API-Schlüssel, für Sechs-Augen beide:
  - OpenAI: [platform.openai.com › API keys](https://platform.openai.com/api-keys)
  - Google Gemini: [aistudio.google.com › API keys](https://aistudio.google.com/apikey)
- Python 3.9 oder neuer auf dem eigenen Rechner (nur für die Einrichtung)

## Einrichtung in drei Schritten

### 1. Schlüssel hinterlegen und Paket bauen

```bash
git clone https://github.com/webby1983/four-to-six-eyes.git
cd four-to-six-eyes
python3 einrichten.py
```

Das Skript fragt die Schlüssel verdeckt ab, testet sie kostenlos, legt `four-to-six-eyes/einstellungen.json` an und baut `dist/four-to-six-eyes.skill`.

> ⚠️ Das Paket enthält deine Schlüssel. Nicht weitergeben, nicht auf GitHub laden. `.gitignore` schließt es automatisch aus.

### 2. Skill hochladen

In Claude unter **Einstellungen › Skills** die Datei `dist/four-to-six-eyes.skill` hochladen.

### 3. Domains freigeben

Claudes Arbeitsumgebung erreicht nur freigegebene Domains. Eintragen:

| Anbieter | Domain |
|---|---|
| OpenAI | `api.openai.com` |
| Google Gemini | `generativelanguage.googleapis.com` |

- **Pro, Max, Ultra:** claude.ai › Einstellungen › Fähigkeiten › Code-Ausführung › erlaubte Domains
- **Team, Enterprise:** der Organisationsinhaber unter [Organisationseinstellungen › Fähigkeiten](https://claude.ai/admin-settings/capabilities), Option „Allow network egress to package managers and specific domains“

Danach einen **neuen Chat** starten. Fehlt die Freigabe, meldet der Skill beim ersten Aufruf genau, welche Domain wo einzutragen ist.

**Testen:** „Vier Augen: Wie hoch ist der Normalsteuersatz der Umsatzsteuer in Österreich?“

### Alternative: Claude Code

Skill-Ordner nach `~/.claude/skills/four-to-six-eyes` kopieren und die Schlüssel als Umgebungsvariablen setzen. Eine `einstellungen.json` ist dann nicht nötig:

```bash
export OPENAI_API_KEY="..."
export GEMINI_API_KEY="..."
```

## Anwendung

- „Vier Augen: …“ – Standard-Anbieter aus der Einrichtung
- „Frag Gemini: …“ oder „Vier Augen mit GPT: …“
- „Sechs Augen: …“ – GPT und Gemini
- „Gegencheck mit beiden: …“

Claude pseudonymisiert den Sachverhalt vor jedem Aufruf (Mandant A, Gesellschaft B, Stadt X) und fragt nach, wenn das nicht ohne Informationsverlust geht.

## Datenschutz und Verschwiegenheit

- **Pseudonymisierung ist Pflicht** und im Skill fest verankert. Prüfe trotzdem selbst, was du eingibst.
- **Gemini Free Tier:** Google darf die Eingaben zur Produktverbesserung verwenden. Für Mandanten- oder Kundendaten den **Paid Tier** verwenden.
- **OpenAI:** Anfragen werden mit `store: false` gesendet, also nicht im OpenAI-Konto gespeichert.
- Berufsrechtliche Verschwiegenheitspflichten (z. B. WTBG, RAO, DSGVO) liegen beim Anwender.

## Modelle und Preise

`four-to-six-eyes/modelle.json` enthält Modelllisten, Ersatzmodelle und Listenpreise. Die Datei enthält keine Schlüssel und kann jederzeit aktualisiert werden. In Claude zeigt „Zeig mir die Preise von four-to-six-eyes“ den aktuellen Stand.

## Struktur

```
four-to-six-eyes/
├── einrichten.py                  Einrichtung auf dem eigenen Rechner
├── four-to-six-eyes/              der Skill
│   ├── SKILL.md
│   ├── modelle.json               Modelle und Preise (ohne Schlüssel)
│   ├── einstellungen.beispiel.json
│   └── scripts/
│       ├── frage.py               Einstieg für alle Modi
│       ├── anbieter_gpt.py
│       ├── anbieter_gemini.py
│       └── gemeinsam.py
└── tests/test_frage.py            Tests mit Attrappen-Server, ohne echte API-Aufrufe
```

Tests ausführen: `python3 -m unittest discover tests`

## Weiterentwicklung

Geplant bzw. willkommen als Beitrag:
- Skill-Texte auf Englisch und Slowakisch
- weitere Anbieter (z. B. Mistral als europäische Option)
- Vorlagen für typische Prüffragen (USt, Lohnverrechnung, EU AI Act)

Fehler und Ideen gern als [Issue](https://github.com/webby1983/four-to-six-eyes/issues). Sicherheitsrelevantes bitte nach [SECURITY.md](SECURITY.md).

## Haftungsausschluss

Die Zweitmeinung ist eine Plausibilitätsprüfung durch KI-Modelle und **ersetzt keine Steuer- oder Rechtsberatung** durch einen Berufsträger. Übereinstimmende Modelle sind ein Hinweis, kein Beweis. Ergebnisse vor Verwendung anhand der Primärquellen (RIS, Findok, Richtlinien, Judikatur) prüfen.

## Lizenz

MIT, © 2026 MMag. Georg M. Zajko, AXIOMENTIS

---

## English summary

**four-to-six-eyes** brings the four-eyes principle to AI answers. Claude answers an expert question; GPT and/or Gemini give an independent second opinion and review Claude's answer. Use four eyes (Claude + one model) by default and six eyes (Claude + GPT + Gemini) when liability is at stake.

**Setup:** run `python3 einrichten.py` on your own machine. It asks for your API keys without echoing them, tests them for free, and builds `dist/four-to-six-eyes.skill` for upload under Settings › Skills. Then allow `api.openai.com` and/or `generativelanguage.googleapis.com` for code execution under Settings › Capabilities (Team/Enterprise: organization owner) and start a new chat. Your keys never go to GitHub: `einstellungen.json`, `dist/` and `*.skill` are excluded via `.gitignore`.

The skill and its instructions are in German. Not legal or tax advice. MIT license.

---

## Slovenské zhrnutie

**four-to-six-eyes** prenáša princíp štyroch očí na odpovede umelej inteligencie. Claude odpovie na odbornú otázku, GPT a/alebo Gemini poskytnú nezávislý druhý názor a skontrolujú Claudovu odpoveď. Štyri oči stačia väčšinou, šesť vtedy, keď ide o zodpovednosť.

**Inštalácia:** na vlastnom počítači spustite `python3 einrichten.py`. Skript si vyžiada API kľúče (neviditeľne), bezplatne ich otestuje a vytvorí súbor `dist/four-to-six-eyes.skill` na nahratie v Claude (Nastavenia › Skills). Potom povoľte domény `api.openai.com` a/alebo `generativelanguage.googleapis.com` v Nastavenia › Schopnosti a otvorte nový chat. Kľúče sa nikdy nedostanú na GitHub.

Nejde o daňové ani právne poradenstvo. Licencia MIT.
