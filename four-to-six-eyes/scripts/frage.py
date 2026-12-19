#!/usr/bin/env python3
"""
four-to-six-eyes: Claude holt Zweitmeinungen von GPT und/oder Gemini ein.

  Vier Augen  = Claude + GPT   oder   Claude + Gemini
  Sechs Augen = Claude + GPT + Gemini   (--anbieter beide)

Aufruf:
  python3 frage.py --eingabe anfrage.json                         # Vier-Augen mit Standard-Anbieter
  python3 frage.py --eingabe anfrage.json --anbieter gemini       # Vier-Augen mit Gemini
  python3 frage.py --eingabe anfrage.json --anbieter beide        # Sechs-Augen mit GPT und Gemini
  python3 frage.py gegencheck --eingabe anfrage.json              # Modell antwortet, Claude prüft danach
  python3 frage.py zweitmeinung|pruefen --eingabe anfrage.json    # nur Teil 1 bzw. nur Teil 2
  python3 frage.py preise                                         # Modelle, Tarif, Preise (ohne Schlüssel)
  python3 frage.py verbindungstest                                # Schlüssel und Domain-Freigabe prüfen (kostenlos)

  Zusätzlich: --zwei-modelle (zwei Modelle desselben Anbieters), --komplex (Komplex-Modell zuerst),
              --recherche (nur Gemini: Google-Suche mit Quellen)

anfrage.json:
  {"frage": "...", "antwort": "... (Claudes Entwurf)", "kontext": "... (optional)",
   "modell_gpt": "... (optional)", "modell_gemini": "... (optional)", "denktiefe": "low|medium|high (optional)"}

Schlüssel: einstellungen.json (angelegt mit einrichten.py) oder OPENAI_API_KEY / GEMINI_API_KEY.
Nur Python-Standardbibliothek.
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import anbieter_gemini  # noqa: E402
import anbieter_gpt  # noqa: E402
from gemeinsam import (AufrufFehler, REVIEW_INSTRUCTIONS, SECOND_OPINION_INSTRUCTIONS,  # noqa: E402
                       ask_with_fallback, fail, format_result, format_usd, model_list, standard_anbieter)

PROVIDERS = {"gpt": anbieter_gpt, "gemini": anbieter_gemini}
KEIN_SCHLUESSEL = ("Kein {anzeige}-Schlüssel hinterlegt. Der Nutzer richtet ihn auf dem eigenen Rechner mit "
                   "einrichten.py ein (Schlüssel aus {quelle}) und lädt den Skill neu hoch. "
                   "Den Schlüssel NIEMALS im Chat erfragen.")


def load_all() -> dict:
    return {k: mod.load() for k, mod in PROVIDERS.items()}


def choose_providers(wanted: str, cfgs: dict) -> tuple:
    """Gibt (Liste der Anbieter, Hinweis) zurück. Bei 'beide' mit nur einem Schlüssel läuft es mit diesem weiter."""
    available = [k for k in PROVIDERS if cfgs[k]["api_key"]]
    if not available:
        fail("Kein API-Schlüssel hinterlegt (weder GPT noch Gemini). Der Nutzer führt auf dem eigenen Rechner "
             "einrichten.py aus und lädt den Skill neu hoch. Den Schlüssel NIEMALS im Chat erfragen.")
    if wanted == "beide":
        if len(available) == 2:
            return ["gpt", "gemini"], ""
        missing = [p for p in PROVIDERS if p not in available][0]
        return available, (f"_Hinweis: Nur vier Augen geprüft. Für {PROVIDERS[missing].ANZEIGE} ist kein Schlüssel "
                           "hinterlegt; Sechs-Augen braucht beide._")
    if wanted in PROVIDERS:
        if not cfgs[wanted]["api_key"]:
            m = PROVIDERS[wanted]
            fail(KEIN_SCHLUESSEL.format(anzeige=m.ANZEIGE, quelle=m.SCHLUESSEL_QUELLE))
        return [wanted], ""
    default = standard_anbieter()
    if default == "beide" and len(available) == 2:
        return ["gpt", "gemini"], ""
    if default in available:
        return [default], ""
    return [available[0]], ""


def show_prices(cfgs: dict) -> None:
    print(f"Standard-Anbieter: {standard_anbieter() or 'erster mit Schlüssel (gpt vor gemini)'}")
    for key, mod in PROVIDERS.items():
        print(f"\n## {mod.ANZEIGE}")
        print("\n".join(mod.price_overview(cfgs[key])))


def connection_test(cfgs: dict) -> int:
    print("# Verbindungstest (kostenlos, es werden nur Modelllisten abgefragt)")
    problems = 0
    for key, mod in PROVIDERS.items():
        cfg = cfgs[key]
        if not cfg["api_key"]:
            print(f"- {mod.ANZEIGE}: kein Schlüssel hinterlegt (übersprungen)")
            continue
        status = mod.test_connection(cfg)
        problems += not status.startswith("OK")
        print(f"- {mod.ANZEIGE}: {status}")
    if not any(c["api_key"] for c in cfgs.values()):
        print("Kein Schlüssel hinterlegt. Auf dem eigenen Rechner einrichten.py ausführen und den Skill neu hochladen.")
        return 1
    return 1 if problems else 0


def cost_summary(sections: list, cfgs: dict, grounding: bool) -> str:
    """sections: [(Anbieter, Titel, result)]. Kosten je Anbieter und gesamt."""
    out, total, priced, all_parts = ["# Kosten dieses Aufrufs"], 0.0, False, 0
    notes = []
    for key, mod in PROVIDERS.items():
        parts = [(t, r) for p, t, r in sections if p == key]
        if not parts:
            continue
        all_parts += len(parts)
        if key == "gemini":
            lines, sub, missing, n = mod.cost_lines(cfgs[key], parts, grounding)
        else:
            lines, sub, missing, n = mod.cost_lines(cfgs[key], parts)
        out += lines
        notes += n
        if len(missing) < len(parts):
            priced = True
            total += sub
        if missing:
            notes.append(f"_Fehlende Preise für {', '.join(missing)} in modelle.json unter {key}.preise_usd_pro_1m_tokens ergänzen._")
    tok_in = sum(r.get("tokens_ein") or 0 for _, _, r in sections)
    tok_out = sum(r.get("tokens_aus") or 0 for _, _, r in sections)
    if priced:
        out.append(f"- **Gesamt: {format_usd(total)}** · Tokens gesamt: {tok_in} ein / {tok_out} aus")
    return "\n".join(out + notes)


def main() -> None:
    parser = argparse.ArgumentParser(description="four-to-six-eyes: Zweitmeinung und Prüfung durch GPT und/oder Gemini")
    parser.add_argument("modus", nargs="?", default="komplett",
                        choices=["komplett", "zweitmeinung", "pruefen", "gegencheck", "preise", "verbindungstest"])
    parser.add_argument("--eingabe", help="JSON-Datei mit frage, antwort, kontext, modell_gpt, modell_gemini, denktiefe")
    parser.add_argument("--anbieter", choices=["gpt", "gemini", "beide"],
                        help="gpt, gemini oder beide (= Sechs-Augen). Ohne Angabe: standard_anbieter aus einstellungen.json")
    parser.add_argument("--zwei-modelle", action="store_true",
                        help="je Anbieter das erste UND zweite Modell der Liste (doppelter Tokenverbrauch)")
    parser.add_argument("--komplex", action="store_true", help="modell_komplex als erstes Modell (Mehrkosten)")
    parser.add_argument("--recherche", action="store_true", help="nur Gemini: Google-Suche mit Quellenliste")
    args = parser.parse_args()

    cfgs = load_all()
    if args.modus == "preise":
        show_prices(cfgs)
        return
    if args.modus == "verbindungstest":
        sys.exit(connection_test(cfgs))
    if not args.eingabe:
        fail("Parameter --eingabe fehlt.")
    try:
        req = json.loads(Path(args.eingabe).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        fail(f"Eingabedatei nicht lesbar: {e}")

    frage = (req.get("frage") or "").strip()
    if len(frage) < 5:
        fail("Feld 'frage' fehlt oder ist zu kurz.")
    kontext = (req.get("kontext") or "").strip()
    antwort = (req.get("antwort") or "").strip()
    if args.modus == "pruefen" and len(antwort) < 5:
        fail("Im Modus 'pruefen' wird das Feld 'antwort' benötigt.")
    level = str(req.get("denktiefe") or "").strip().lower()
    if level and level not in ("low", "medium", "high", "minimal"):
        fail("denktiefe muss low, medium oder high sein.")

    providers, provider_note = choose_providers(args.anbieter or "", cfgs)
    notes = [provider_note] if provider_note else []
    if args.recherche and "gemini" not in providers:
        notes.append("_Hinweis: --recherche gibt es nur bei Gemini; bei GPT wurde ohne Websuche geantwortet._")

    question_input = f"Kontext: {kontext}\n\nFrage: {frage}" if kontext else frage
    review_input = "\n\n".join(p for p in [f"Kontext: {kontext}" if kontext else "", f"Frage:\n{frage}",
                                           f"Zu prüfende Antwort:\n{antwort}"] if p)
    opts = {"denktiefe": level, "recherche": args.recherche}

    jobs = []  # (Anbieter, Titel, Kurzlabel, Anweisungen, Eingabe, Modellliste)
    for key in providers:
        mod, cfg = PROVIDERS[key], cfgs[key]
        models = model_list(req.get(f"modell_{key}")) or cfg["modell"]
        if not models:
            fail(f"Keine Modelle für {mod.ANZEIGE}: in modelle.json die Liste {key}.modell füllen.")
        if args.komplex:
            if not cfg["modell_komplex"]:
                fail(f"In modelle.json ist für {mod.ANZEIGE} kein modell_komplex eingetragen.")
            models = [cfg["modell_komplex"]] + [m for m in models if m != cfg["modell_komplex"]]
        if args.zwei_modelle:
            if len(models) < 2:
                fail(f"--zwei-modelle braucht für {mod.ANZEIGE} zwei Modelle in modelle.json.")
            # Jedes Modell arbeitet für sich, ohne Ersatz: fällt eines aus, läuft das andere weiter.
            sets = [("A", [models[0]]), ("B", [models[1]])]
        else:
            sets = [("", models)]
        for tag, mset in sets:
            name = f" (Modell {tag}: {mset[0]})" if tag else ""
            short = f"{mod.ANZEIGE}{' ' + tag if tag else ''}"
            if args.modus == "gegencheck":
                jobs.append((key, f"{mod.ANZEIGE}-Antwort zur Prüfung durch Claude{name}", f"{short} · Gegencheck",
                             SECOND_OPINION_INSTRUCTIONS, question_input, mset))
                continue
            if args.modus in ("komplett", "zweitmeinung"):
                # Unabhängig: das Modell sieht Claudes Antwort hier bewusst NICHT
                jobs.append((key, f"Teil 1 – Unabhängige Zweitmeinung von {mod.ANZEIGE}{name}", f"{short} · Teil 1",
                             SECOND_OPINION_INSTRUCTIONS, question_input, mset))
            if args.modus == "pruefen" or (args.modus == "komplett" and len(antwort) >= 5):
                jobs.append((key, f"Teil 2 – Prüfung der Antwort durch {mod.ANZEIGE}{name}", f"{short} · Teil 2",
                             REVIEW_INSTRUCTIONS, review_input, mset))

    augen = 2 + 2 * len(providers) * (2 if args.zwei_modelle else 1)
    print(f"_{augen} Augen: Claude + " + " + ".join(PROVIDERS[p].ANZEIGE for p in providers)
          + (" (je zwei Modelle)" if args.zwei_modelle else "") + "_\n")

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = [(key, title, label, pool.submit(ask_with_fallback, PROVIDERS[key], cfgs[key], instr, inp, models,
                                                   {**opts, "recherche": args.recherche and key == "gemini"}))
                   for key, title, label, instr, inp, models in jobs]

    sections, done, errors = [], [], 0
    for key, title, label, fut in futures:
        try:
            result = fut.result()
            sections.append(format_result(title, result))
            done.append((key, label, result))
        except AufrufFehler as e:
            errors += 1
            sections.append(f"# {title}\nFEHLER: {e}")
    if done:
        sections.append(cost_summary(done, cfgs, args.recherche))
    print("\n\n---\n\n".join(sections))
    if args.modus == "komplett" and len(antwort) < 5:
        notes.append("_Hinweis: Ohne Feld 'antwort' wurde nur die Zweitmeinung eingeholt, keine Prüfung._")
    if notes:
        print("\n" + "\n".join(notes))
    if errors == len(jobs):
        sys.exit(1)


if __name__ == "__main__":
    main()
