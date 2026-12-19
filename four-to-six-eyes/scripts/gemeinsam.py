"""
Gemeinsame Bausteine für four-to-six-eyes: Dateien, Anweisungen, Fehler, Kosten.
Nur Python-Standardbibliothek.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MODELLE_FILE = SKILL_DIR / "modelle.json"
EINSTELLUNGEN_FILE = SKILL_DIR / "einstellungen.json"

# Wo die Domain-Freigabe liegt. Pro/Max/Ultra: persönliche Einstellungen; Team/Enterprise: Organisation.
FREIGABE_PERSOENLICH = "claude.ai > Einstellungen > Fähigkeiten (Settings > Capabilities)"
FREIGABE_ORGANISATION = "https://claude.ai/admin-settings/capabilities"

SECOND_OPINION_INSTRUCTIONS = """Du bist ein unabhängiger Fachgutachter und gibst eine Zweitmeinung ab.
Beantworte die Frage eigenständig, präzise und fachlich fundiert.
- Nenne die Rechtsgrundlagen bzw. Quellen, auf die du dich stützt, und kennzeichne, wo du unsicher bist.
- Unterscheide klar zwischen gesicherten Aussagen und Einschätzungen.
- Weise auf Annahmen hin, die du treffen musstest, und auf Informationen, die für eine sichere Antwort fehlen.
- Platzhalter wie "Mandant A", "Gesellschaft B" oder "Stadt X" sind bewusste Pseudonyme: nicht durch erfundene Namen oder Orte ersetzen.
- Antworte in der Sprache der Frage."""

REVIEW_INSTRUCTIONS = """Du bist ein kritischer Prüfer (Vier-Augen-Prinzip). Du erhältst eine Frage und die Antwort eines anderen KI-Modells.
Prüfe die Antwort gründlich und unabhängig. Gliedere dein Ergebnis so:
1. Gesamturteil: "zutreffend", "überwiegend zutreffend, mit Einschränkungen" oder "in wesentlichen Punkten fehlerhaft".
2. Fehler: sachliche oder rechtliche Fehler, jeweils mit Begründung und Korrektur.
3. Lücken: wichtige Aspekte, Ausnahmen oder Risiken, die fehlen.
4. Abweichende Einschätzungen: Punkte, die man vertretbar anders sehen kann.
5. Was nachgeprüft werden sollte: konkrete Quellen oder Fakten, die ein Mensch verifizieren sollte.
Platzhalter wie "Mandant A" oder "Stadt X" sind bewusste Pseudonyme und kein Fehler der Antwort.
Bestätige nichts aus Höflichkeit. Wenn die Antwort korrekt ist, sag das kurz. Antworte in der Sprache der Frage."""


def fail(message: str, code: int = 1) -> None:
    print(f"FEHLER: {message}", file=sys.stderr)
    sys.exit(code)


def read_json(path: Path, required: bool = False) -> dict:
    if not path.exists():
        if required:
            fail(f"{path.name} fehlt im Skill-Ordner.")
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        fail(f"{path.name} ist kein gültiges JSON ({e}). Anführungszeichen und Kommas prüfen.")


def model_list(value) -> list:
    """Ein Modellname, eine kommagetrennte Liste oder eine JSON-Liste; leere Einträge fallen weg."""
    if isinstance(value, str):
        value = [v.strip() for v in value.split(",")]
    return [str(v).strip() for v in (value or []) if str(v).strip()]


def is_placeholder(key: str) -> bool:
    return not key or key.strip().upper().startswith("HIER-")


def provider_config(name: str, env_key: str, env_model: str, env_base: str, default_base: str) -> dict:
    """Führt modelle.json (Modelle, Preise, Standardwerte) und einstellungen.json (Schlüssel, Tarif,
    Überschreibungen) zusammen. Umgebungsvariablen haben Vorrang. Der Schlüssel wird nie ausgegeben."""
    modelle = read_json(MODELLE_FILE, required=True).get(name) or {}
    settings = read_json(EINSTELLUNGEN_FILE)
    own = settings.get(name) or {}
    merged = {**modelle, **{k: v for k, v in own.items() if k != "api_key"}}
    key = (os.environ.get(env_key) or own.get("api_key") or "").strip()
    return {
        "name": name,
        "api_key": "" if is_placeholder(key) else key,
        "modell": model_list(os.environ.get(env_model) or merged.get("modell")),
        "modell_komplex": str(merged.get("modell_komplex") or "").strip(),
        "base_url": (os.environ.get(env_base) or merged.get("base_url") or default_base).rstrip("/"),
        "timeout": int(merged.get("timeout_sekunden", 180)),
        "max_tokens": int(merged.get("max_output_tokens", 8000)),
        "preise": {k: v for k, v in (merged.get("preise_usd_pro_1m_tokens") or {}).items() if not k.startswith("_")},
        "preis_hinweis": (merged.get("preise_usd_pro_1m_tokens") or {}).get("_hinweis", ""),
        "raw": merged,
    }


def standard_anbieter() -> str:
    return str(read_json(EINSTELLUNGEN_FILE).get("standard_anbieter") or "").strip().lower()


def price_for(cfg: dict, model: str):
    """Preis für das Modell; bei datierten oder Varianten-Namen zählt der längste passende Präfix."""
    best = None
    for name, price in cfg["preise"].items():
        if model == name or model.startswith(name + "-"):
            if best is None or len(name) > len(best[0]):
                best = (name, price)
    return best[1] if best else None


def list_cost_usd(cfg: dict, result: dict):
    price = price_for(cfg, result["modell"])
    if not price or result.get("tokens_ein") is None or result.get("tokens_aus") is None:
        return None
    p_in, p_out = float(price[0]), float(price[1])
    p_cache = float(price[2]) if len(price) > 2 else p_in
    cached = result.get("tokens_cache") or 0
    return ((result["tokens_ein"] - cached) * p_in + cached * p_cache + result["tokens_aus"] * p_out) / 1_000_000


def format_usd(value: float) -> str:
    return f"$ {value:.4f}" if value < 0.01 else f"$ {value:.2f}"


class AufrufFehler(Exception):
    """Fehler eines einzelnen Aufrufs; der Text enthält bereits die Lösung."""

    def __init__(self, message: str, status: int = 0, model_problem: bool = False, detail: str = ""):
        super().__init__(message)
        self.status = status
        self.model_problem = model_problem  # nur dann lohnt das nächste Modell der Liste
        self.detail = detail


def network_hint(host: str) -> str:
    return (
        f"Die Arbeitsumgebung kann {host} nicht erreichen. Freigabe nötig: Domain {host} bei den erlaubten Domains "
        f"für die Code-Ausführung eintragen. Pro/Max/Ultra: {FREIGABE_PERSOENLICH}. "
        f"Team/Enterprise: Organisationsinhaber unter {FREIGABE_ORGANISATION} "
        "(„Allow network egress to package managers and specific domains“). Danach einen neuen Chat starten."
    )


def http_json(url: str, headers: dict, body: bytes = None, timeout: int = 60, host: str = "") -> dict:
    """POST (mit body) oder GET. Wandelt Netz- und Proxyfehler in eine Freigabe-Anleitung um.
    HTTP-Fehler der Anbieter werden als (status, detail) in AufrufFehler.detail weitergereicht."""
    req = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET",
                                 headers={"Accept": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        detail = raw[:300]
        try:
            detail = json.loads(raw).get("error", {}).get("message") or detail
        except (json.JSONDecodeError, AttributeError):
            pass
        if e.code == 407 or (e.code == 403 and ("proxy" in raw.lower() or "egress" in raw.lower())):
            raise AufrufFehler(network_hint(host), e.code, detail="netz")
        raise AufrufFehler(f"HTTP {e.code}", e.code, detail=detail)
    except urllib.error.URLError as e:
        raise AufrufFehler(f"{network_hint(host)} (Technische Meldung: {e.reason})", detail="netz")
    except TimeoutError:
        raise AufrufFehler(f"Keine Antwort innerhalb von {timeout} Sekunden. Frage kürzen oder erneut versuchen.")


def ask_with_fallback(provider, cfg: dict, instructions: str, user_input: str, models: list, opts: dict) -> dict:
    """Probiert die Modelle der Reihe nach. Weiter geht es nur bei Modellproblemen
    (abgekündigt, unbekannt, kein Zugriff), nicht bei Guthaben-, Schlüssel- oder Netzfehlern."""
    skipped = []
    for i, model in enumerate(models):
        try:
            result = provider.ask(cfg, instructions, user_input, model, opts)
            result["uebersprungen"] = skipped
            return result
        except AufrufFehler as e:
            if e.model_problem and i < len(models) - 1:
                skipped.append(f"{model} (HTTP {e.status})")
                continue
            if skipped:
                raise AufrufFehler(f"{e} – vorher erfolglos versucht: {', '.join(skipped)}", e.status, e.model_problem)
            raise


def format_result(title: str, result: dict) -> str:
    tokens = ""
    if result.get("tokens_ein") is not None and result.get("tokens_aus") is not None:
        tokens = f" · Tokens: {result['tokens_ein']} ein / {result['tokens_aus']} aus"
    note = ""
    if result.get("uebersprungen"):
        note = (f"\n_Hinweis: Ersatzmodell verwendet, nicht verfügbar waren: {', '.join(result['uebersprungen'])}. "
                "Liste in modelle.json aktualisieren._")
    return f"# {title}\n_Modell: {result['modell']}{tokens}_{note}\n\n{result['text']}"
