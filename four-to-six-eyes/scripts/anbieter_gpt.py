"""Anbieter OpenAI (GPT) über die Responses API."""
from gemeinsam import AufrufFehler, http_json, list_cost_usd, format_usd, network_hint, provider_config

KENNUNG = "gpt"
ANZEIGE = "GPT"
HOST = "api.openai.com"
ENV_KEY = "OPENAI_API_KEY"
SCHLUESSEL_QUELLE = "platform.openai.com > API keys"


def load():
    return provider_config(KENNUNG, ENV_KEY, "OPENAI_MODEL", "OPENAI_BASE_URL", f"https://{HOST}/v1")


def _message(status: int, detail: str, model: str) -> str:
    if status == 400:
        return f"OpenAI hat die Anfrage abgelehnt (400). Modellname '{model}' prüfen. Details: {detail}"
    if status == 401:
        return "OpenAI hat den API-Schlüssel abgelehnt (401). Schlüssel neu mit einrichten.py hinterlegen."
    if status == 403:
        return f"Kein Zugriff (403): Der Schlüssel darf dieses Modell nicht nutzen, oder die Region ist gesperrt. Details: {detail}"
    if status == 404:
        return f"Modell '{model}' nicht gefunden (404). In modelle.json die Liste unter gpt.modell anpassen. Details: {detail}"
    if status == 429:
        return "OpenAI-Limit erreicht (429): Rate-Limit oder Guthaben erschöpft. platform.openai.com > Settings > Billing prüfen."
    return f"OpenAI hat HTTP {status} zurückgegeben. Details: {detail}"


def ask(cfg: dict, instructions: str, user_input: str, model: str, opts: dict) -> dict:
    import json
    body = json.dumps({
        "model": model,
        "instructions": instructions,
        "input": user_input,
        "max_output_tokens": cfg["max_tokens"],
        "store": False,  # Datensparsamkeit: nicht bei OpenAI speichern
    }).encode("utf-8")
    try:
        data = http_json(f"{cfg['base_url']}/responses", {"Authorization": f"Bearer {cfg['api_key']}",
                         "Content-Type": "application/json"}, body, cfg["timeout"], HOST)
    except AufrufFehler as e:
        if e.detail == "netz" or not e.status:
            raise
        low = e.detail.lower()
        raise AufrufFehler(_message(e.status, e.detail, model), e.status,
                           e.status == 404 or (e.status in (400, 403) and "model" in low))

    texts = [part["text"] for item in data.get("output", []) if item.get("type") == "message"
             for part in item.get("content", []) or [] if part.get("type") == "output_text" and part.get("text")]
    text = "\n".join(texts).strip()
    if not text:
        hint = " Antwort abgeschnitten: max_output_tokens unter gpt in modelle.json erhöhen." if data.get("status") == "incomplete" else ""
        raise AufrufFehler(f"GPT hat keinen Text geliefert (Status: {data.get('status', 'unbekannt')}).{hint}")
    if data.get("status") == "incomplete":
        text += "\n\n_[Hinweis: Antwort wegen max_output_tokens abgeschnitten.]_"
    usage = data.get("usage") or {}
    return {
        "text": text,
        "modell": data.get("model", model),
        "tokens_ein": usage.get("input_tokens"),
        "tokens_aus": usage.get("output_tokens"),
        "tokens_cache": (usage.get("input_tokens_details") or {}).get("cached_tokens"),
    }


def test_connection(cfg: dict) -> str:
    """Kostenloser Test: listet die Modelle des Kontos. Gibt eine Statuszeile zurück."""
    try:
        data = http_json(f"{cfg['base_url']}/models", {"Authorization": f"Bearer {cfg['api_key']}"}, None, 30, HOST)
    except AufrufFehler as e:
        if e.detail == "netz" or not e.status:
            return f"NICHT ERREICHBAR – {e}"
        return f"FEHLER – {_message(e.status, e.detail, '-')}"
    ids = {m.get("id") for m in data.get("data", [])}
    missing = [m for m in cfg["modell"] if m not in ids]
    note = f" · in diesem Konto nicht gelistet: {', '.join(missing)}" if ids and missing else ""
    return f"OK – Schlüssel gültig, {HOST} erreichbar{note}"


def cost_lines(cfg: dict, parts: list):
    """parts: [(Titel, result)]. Gibt (Zeilen, Summe, fehlende Preise, Fußnoten) zurück."""
    lines, total, missing = [], 0.0, []
    for title, r in parts:
        usd = list_cost_usd(cfg, r)
        tok = f"{r.get('tokens_ein')} ein / {r.get('tokens_aus')} aus"
        if usd is None:
            missing.append(r["modell"])
            lines.append(f"- {title}: {tok} · Preis für '{r['modell']}' nicht hinterlegt")
            continue
        total += usd
        lines.append(f"- {title}: {tok} · {format_usd(usd)}")
    notes = ["_OpenAI-Listenpreise in USD, netto. Maßgeblich ist die Abrechnung im OpenAI-Konto._"]
    return lines, total, missing, notes


def price_overview(cfg: dict) -> list:
    m = cfg["modell"]
    out = [
        f"Schlüssel hinterlegt: {'ja' if cfg['api_key'] else 'NEIN'}",
        f"Modellliste (Standard, Ersatz in dieser Reihenfolge): {', '.join(m) or '— leer —'}",
        f"Zwei-Modelle-Modus: A = {m[0] if m else '—'}, B = {m[1] if len(m) > 1 else '— fehlt —'}",
        f"Modell für komplexe Fragen: {cfg['modell_komplex'] or '— nicht eingetragen —'}",
        "Preise in USD je 1 Mio. Tokens (Eingabe / Ausgabe / gecachte Eingabe):",
    ]
    out += [f"- {n}: " + " / ".join(f"{float(x):g}" for x in p) for n, p in cfg["preise"].items()]
    if cfg["preis_hinweis"]:
        out.append(f"Hinweis: {cfg['preis_hinweis']}")
    return out
