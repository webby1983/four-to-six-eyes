"""Anbieter Google Gemini über generateContent."""
import json

from gemeinsam import AufrufFehler, http_json, list_cost_usd, format_usd, model_list, provider_config

KENNUNG = "gemini"
ANZEIGE = "Gemini"
HOST = "generativelanguage.googleapis.com"
ENV_KEY = "GEMINI_API_KEY"
SCHLUESSEL_QUELLE = "aistudio.google.com > API keys"


def load():
    cfg = provider_config(KENNUNG, ENV_KEY, "GEMINI_MODEL", "GEMINI_BASE_URL", f"https://{HOST}/v1beta")
    raw = cfg["raw"]
    cfg["tarif"] = str(raw.get("tarif") or "free").strip().lower()
    cfg["denktiefe"] = str(raw.get("denktiefe") or "high").strip().lower()
    cfg["nur_paid"] = model_list(raw.get("nur_paid_tier") or [])
    return cfg


def only_paid(cfg: dict, model: str) -> bool:
    return any(model == m or model.startswith(m + "-") for m in cfg["nur_paid"])


def is_free(cfg: dict, model: str) -> bool:
    return cfg["tarif"] == "free" and not only_paid(cfg, model)


def _message(cfg: dict, status: int, detail: str, model: str) -> str:
    if status == 400 and "api key" in detail.lower():
        return "Google hat den API-Schlüssel abgelehnt. Schlüssel neu mit einrichten.py hinterlegen (aistudio.google.com > API keys)."
    if status == 400:
        return f"Google hat die Anfrage abgelehnt (400). Modellname '{model}' prüfen. Details: {detail}"
    if status in (401, 403):
        return f"Kein Zugriff ({status}): Schlüssel ungültig, API im Projekt nicht aktiviert oder Region gesperrt. Details: {detail}"
    if status == 404:
        return f"Modell '{model}' nicht gefunden (404). In modelle.json die Liste unter gemini.modell anpassen. Details: {detail}"
    if status == 429:
        if cfg["tarif"] == "free" and only_paid(cfg, model):
            return (f"'{model}' gibt es im Free Tier nicht (429). Abrechnung in Google AI Studio verknüpfen und "
                    "den Tarif mit einrichten.py auf paid setzen.")
        return ("Gemini-Limit erreicht (429): Minuten- oder Tageskontingent (Free Tier) oder Ausgabenlimit erschöpft. "
                "Free Tier setzt um Mitternacht pazifischer Zeit zurück (9 Uhr Wien).")
    if status in (500, 503):
        return f"Gemini ist gerade überlastet ({status}). In ein paar Minuten erneut versuchen."
    return f"Google hat HTTP {status} zurückgegeben. Details: {detail}"


def _body(cfg, instructions, user_input, level, grounding, with_thinking) -> bytes:
    gen = {"maxOutputTokens": cfg["max_tokens"]}
    if with_thinking and level:
        gen["thinkingConfig"] = {"thinkingLevel": level}
    body = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": user_input}]}],
        "generationConfig": gen,
    }
    if grounding:
        body["tools"] = [{"google_search": {}}]
    return json.dumps(body).encode("utf-8")


def _post(cfg, model, body) -> dict:
    try:
        return http_json(f"{cfg['base_url']}/models/{model}:generateContent",
                         {"x-goog-api-key": cfg["api_key"], "Content-Type": "application/json"},
                         body, cfg["timeout"], HOST)
    except AufrufFehler as e:
        if e.detail == "netz" or not e.status:
            raise
        low = e.detail.lower()
        raise AufrufFehler(_message(cfg, e.status, e.detail, model), e.status,
                           e.status == 404 or (e.status in (400, 403) and "model" in low), e.detail)


def ask(cfg: dict, instructions: str, user_input: str, model: str, opts: dict) -> dict:
    level = opts.get("denktiefe") or cfg["denktiefe"]
    grounding = bool(opts.get("recherche"))
    try:
        data = _post(cfg, model, _body(cfg, instructions, user_input, level, grounding, True))
    except AufrufFehler as e:
        # Ältere Modelle kennen thinkingLevel nicht: einmal ohne Denk-Einstellung wiederholen.
        if e.status == 400 and "think" in (e.detail or "").lower():
            data = _post(cfg, model, _body(cfg, instructions, user_input, level, grounding, False))
        else:
            raise

    if (data.get("promptFeedback") or {}).get("blockReason"):
        raise AufrufFehler(f"Gemini hat die Anfrage blockiert ({data['promptFeedback']['blockReason']}). "
                           "Frage sachlicher formulieren oder ein anderes Modell verwenden.")
    cands = data.get("candidates") or []
    cand = cands[0] if cands else {}
    parts = (cand.get("content") or {}).get("parts") or []
    text = "\n".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
    finish = cand.get("finishReason", "unbekannt")
    if not text:
        hint = ""
        if finish == "MAX_TOKENS":
            hint = " Antwort abgeschnitten: max_output_tokens unter gemini in modelle.json erhöhen oder denktiefe senken."
        elif finish in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST"):
            hint = " Von Googles Filter gestoppt; Frage umformulieren."
        raise AufrufFehler(f"Gemini hat keinen Text geliefert (finishReason: {finish}).{hint}")
    if finish == "MAX_TOKENS":
        text += "\n\n_[Hinweis: Antwort wegen max_output_tokens abgeschnitten.]_"

    sources = [f"- {(c.get('web') or {}).get('title') or c['web']['uri']}: {c['web']['uri']}"
               for c in (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
               if (c.get("web") or {}).get("uri")]
    if sources:
        text += "\n\n**Quellen der Google-Suche:**\n" + "\n".join(dict.fromkeys(sources))

    usage = data.get("usageMetadata") or {}
    thoughts = usage.get("thoughtsTokenCount") or 0
    out_tokens = usage.get("candidatesTokenCount")
    return {
        "text": text,
        "modell": data.get("modelVersion") or model,
        "tokens_ein": usage.get("promptTokenCount"),
        "tokens_aus": (out_tokens or 0) + thoughts if out_tokens is not None or thoughts else None,
        "tokens_denken": thoughts,
        "tokens_cache": usage.get("cachedContentTokenCount"),
    }


def test_connection(cfg: dict) -> str:
    """Kostenloser Test: listet die verfügbaren Modelle. Gibt eine Statuszeile zurück."""
    try:
        data = http_json(f"{cfg['base_url']}/models?pageSize=1000", {"x-goog-api-key": cfg["api_key"]}, None, 30, HOST)
    except AufrufFehler as e:
        if e.detail == "netz" or not e.status:
            return f"NICHT ERREICHBAR – {e}"
        return f"FEHLER – {_message(cfg, e.status, e.detail, '-')}"
    ids = {str(m.get("name", "")).removeprefix("models/") for m in data.get("models", [])}
    missing = [m for m in cfg["modell"] if m not in ids]
    note = f" · nicht gelistet: {', '.join(missing)}" if ids and missing else ""
    return f"OK – Schlüssel gültig, {HOST} erreichbar, Tarif {cfg['tarif']}{note}"


def cost_lines(cfg: dict, parts: list, grounding: bool = False):
    lines, total, missing, listed = [], 0.0, [], 0.0
    for title, r in parts:
        tok = f"{r.get('tokens_ein')} ein / {r.get('tokens_aus')} aus (davon {r.get('tokens_denken') or 0} Denk-Tokens)"
        usd = list_cost_usd(cfg, r)
        if is_free(cfg, r["modell"]):
            ref = f" (Listenpreis wäre {format_usd(usd)})" if usd is not None else ""
            lines.append(f"- {title}: {tok} · $ 0.00 Free Tier{ref}")
            listed += usd or 0
            continue
        if usd is None:
            missing.append(r["modell"])
            lines.append(f"- {title}: {tok} · Preis für '{r['modell']}' nicht hinterlegt")
            continue
        total += usd
        lines.append(f"- {title}: {tok} · {format_usd(usd)}")
    notes = ["_Google-Listenpreise in USD, netto; Ausgabe inkl. Denk-Tokens. Maßgeblich ist die Abrechnung in Google AI Studio._"]
    if listed:
        notes.append(f"_Zum Vergleich Listenpreis der Free-Tier-Teile: {format_usd(listed)}._")
    if grounding:
        notes.append("_Google-Suche war aktiv: Suchanfragen können zusätzlich berechnet werden und sind oben nicht enthalten._")
    if cfg["tarif"] == "free":
        notes.append("_Free Tier: Google darf diese Eingaben zur Produktverbesserung verwenden._")
    return lines, total, missing, notes


def price_overview(cfg: dict) -> list:
    m = cfg["modell"]
    tarif_text = "Free Tier, 0 USD, Google darf Eingaben verwenden" if cfg["tarif"] == "free" else "Paid Tier"
    mk = cfg["modell_komplex"] or "— nicht eingetragen —"
    out = [
        f"Schlüssel hinterlegt: {'ja' if cfg['api_key'] else 'NEIN'}",
        f"Tarif: {cfg['tarif']} ({tarif_text})",
        f"Modellliste (Standard, Ersatz in dieser Reihenfolge): {', '.join(m) or '— leer —'}",
        f"Zwei-Modelle-Modus: A = {m[0] if m else '—'}, B = {m[1] if len(m) > 1 else '— fehlt —'}",
        f"Modell für komplexe Fragen: {mk}" + (" (nur Paid Tier)" if only_paid(cfg, mk) else ""),
        f"Denktiefe: {cfg['denktiefe']}",
        "Paid-Tier-Preise in USD je 1 Mio. Tokens (Eingabe / Ausgabe inkl. Denk-Tokens):",
    ]
    out += [f"- {n}: " + " / ".join(f"{float(x):g}" for x in p) + (" (nur Paid Tier)" if only_paid(cfg, n) else "")
            for n, p in cfg["preise"].items()]
    if cfg["preis_hinweis"]:
        out.append(f"Hinweis: {cfg['preis_hinweis']}")
    return out
