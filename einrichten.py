#!/usr/bin/env python3
"""
Einrichtung für four-to-six-eyes. Läuft auf dem eigenen Rechner, nicht in Claude.

  python3 einrichten.py              Schlüssel verdeckt eingeben, testen, Skill-Paket bauen
  python3 einrichten.py --ohne-test  ohne Verbindungstest (z. B. ohne Internet)
  python3 einrichten.py --nur-paket  nur das Paket aus der bestehenden einstellungen.json neu bauen

Ergebnis:
  four-to-six-eyes/einstellungen.json   Schlüssel und Tarif (steht in .gitignore)
  dist/four-to-six-eyes.skill           zum Hochladen in Claude (Einstellungen > Skills)

Die Schlüssel verlassen diesen Rechner nur im Paket, das du selbst hochlädst.
Das Paket enthält deine Schlüssel: nicht weitergeben, nicht auf GitHub laden.
Nur Python-Standardbibliothek.
"""
import argparse
import getpass
import json
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "four-to-six-eyes"
SETTINGS = SKILL / "einstellungen.json"
DIST = ROOT / "dist"
PACKAGE = DIST / "four-to-six-eyes.skill"
SKIP = {"__pycache__", ".DS_Store", "einstellungen.beispiel.json"}

sys.path.insert(0, str(SKILL / "scripts"))


def ask_key(label: str, current: str, source: str) -> str:
    hint = " (Enter = bisherigen behalten)" if current else " (Enter = überspringen)"
    print(f"\n{label}-API-Schlüssel, erstellt unter {source}{hint}")
    value = getpass.getpass("Schlüssel (Eingabe bleibt unsichtbar): ").strip()
    return value or current


def ask_choice(question: str, options: list, default: str) -> str:
    while True:
        value = input(f"{question} [{'/'.join(options)}] (Enter = {default}): ").strip().lower() or default
        if value in options:
            return value
        print(f"Bitte eine der Optionen eingeben: {', '.join(options)}")


def load_settings() -> dict:
    if not SETTINGS.exists():
        return {}
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print("Hinweis: bestehende einstellungen.json ist beschädigt und wird neu angelegt.")
        return {}


def save_settings(data: dict) -> None:
    SETTINGS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(SETTINGS, 0o600)  # nur für den eigenen Benutzer lesbar
    except OSError:
        pass
    print(f"\nGespeichert: {SETTINGS.relative_to(ROOT)}")


def test(data: dict) -> None:
    """Kostenloser Test über die Modelllisten der Anbieter, mit den eben eingegebenen Schlüsseln."""
    import anbieter_gemini
    import anbieter_gpt
    print("\nVerbindungstest (kostenlos):")
    for mod in (anbieter_gpt, anbieter_gemini):
        key = (data.get(mod.KENNUNG) or {}).get("api_key", "")
        if not key:
            print(f"- {mod.ANZEIGE}: übersprungen (kein Schlüssel)")
            continue
        os.environ[mod.ENV_KEY] = key
        cfg = mod.load()
        if mod.KENNUNG == "gemini":
            cfg["tarif"] = data["gemini"].get("tarif", "free")
        print(f"- {mod.ANZEIGE}: {mod.test_connection(cfg)}")
        del os.environ[mod.ENV_KEY]


def build_package() -> None:
    DIST.mkdir(exist_ok=True)
    count = 0
    with zipfile.ZipFile(PACKAGE, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(SKILL.rglob("*")):
            if path.is_dir() or any(part in SKIP for part in path.parts) or path.suffix == ".pyc":
                continue
            z.write(path, Path("four-to-six-eyes") / path.relative_to(SKILL))
            count += 1
    print(f"Paket gebaut: {PACKAGE.relative_to(ROOT)} ({count} Dateien)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Schlüssel einrichten und Skill-Paket bauen")
    parser.add_argument("--ohne-test", action="store_true", help="keinen Verbindungstest durchführen")
    parser.add_argument("--nur-paket", action="store_true", help="nur das Paket neu bauen")
    args = parser.parse_args()

    if args.nur_paket:
        if not SETTINGS.exists():
            sys.exit("FEHLER: einstellungen.json fehlt. Erst ohne --nur-paket einrichten.")
        build_package()
        return

    print("four-to-six-eyes – Einrichtung\n"
          "Mindestens ein Schlüssel ist nötig. Für Sechs-Augen brauchst du beide.")
    data = load_settings()
    gpt = data.get("gpt") or {}
    gem = data.get("gemini") or {}
    clean = lambda k: "" if not k or k.upper().startswith("HIER-") else k  # noqa: E731

    gpt["api_key"] = ask_key("OpenAI (GPT)", clean(gpt.get("api_key", "")), "platform.openai.com > API keys")
    gem["api_key"] = ask_key("Google Gemini", clean(gem.get("api_key", "")), "aistudio.google.com > API keys")
    if not gpt["api_key"] and not gem["api_key"]:
        sys.exit("\nAbbruch: kein Schlüssel eingegeben.")
    if gem["api_key"]:
        print("\nGemini-Tarif: free = kostenlos, aber Google darf die Eingaben verwenden (nicht für Mandantendaten).\n"
              "               paid = Abrechnung nach Tokens, Eingaben werden nicht zum Training verwendet.")
        gem["tarif"] = ask_choice("Tarif", ["free", "paid"], gem.get("tarif") or "paid")

    options = [k for k, v in (("gpt", gpt), ("gemini", gem)) if v["api_key"]]
    if len(options) == 2:
        options.append("beide")
    default = data.get("standard_anbieter") if data.get("standard_anbieter") in options else options[0]
    data["standard_anbieter"] = ask_choice("\nStandard-Anbieter für Vier-Augen (beide = immer Sechs-Augen)",
                                           options, default)
    data["gpt"], data["gemini"] = gpt, gem
    data.pop("_info", None)

    if not args.ohne_test:
        test(data)
    save_settings(data)
    build_package()
    print("\nNächste Schritte:\n"
          "1. In Claude unter Einstellungen > Skills die Datei dist/four-to-six-eyes.skill hochladen.\n"
          "2. Domains für die Code-Ausführung freigeben (Einstellungen > Fähigkeiten):\n"
          "   api.openai.com und/oder generativelanguage.googleapis.com\n"
          "   Team/Enterprise: macht der Organisationsinhaber unter https://claude.ai/admin-settings/capabilities\n"
          "3. Neuen Chat starten und testen: „Vier Augen: Wie hoch ist der USt-Normalsteuersatz in Österreich?“\n"
          "\nWichtig: Das Paket enthält deine Schlüssel. Nicht weitergeben und nicht auf GitHub hochladen.")


if __name__ == "__main__":
    main()
