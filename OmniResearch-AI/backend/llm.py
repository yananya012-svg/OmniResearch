"""Gemini REST adapter. No keys are exposed to React."""
import json
import re
import time
from functools import lru_cache
import httpx
from config import GEMINI_API_KEY, GEMINI_MODEL

BASE = "https://generativelanguage.googleapis.com/v1beta"

class ServiceError(Exception):
    pass

def request_json(method, url, *, headers, body=None, params=None):
    last_error = None
    for attempt in range(3):
        try:
            response = httpx.request(method, url, headers=headers, json=body, params=params, timeout=90)
        except httpx.RequestError as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(1 + attempt)
                continue
            raise ServiceError("Network request failed. Check your internet connection.") from exc
        if response.status_code in (401, 403):
            raise ServiceError("API access denied. Check your API key and provider access.")
        if response.status_code == 429:
            if attempt < 2:
                time.sleep(2 + attempt * 2)
                continue
            raise ServiceError("API rate limit or quota reached. Wait and check your provider quota.")
        if response.status_code == 404:
            raise ServiceError("API model or endpoint not available. Update GEMINI_MODEL in backend/.env.")
        if response.status_code == 503:
            if attempt < 2:
                time.sleep(1 + attempt * 2)
                continue
            raise ServiceError("Provider returned HTTP 503. Check model, configuration and input.")
        if not response.is_success:
            raise ServiceError(f"Provider returned HTTP {response.status_code}. Check model, configuration and input.")
        try:
            return response.json()
        except ValueError as exc:
            raise ServiceError("Provider returned an invalid JSON response.") from exc
    raise ServiceError("Provider request failed after retries.")

def gemini_headers():
    if not GEMINI_API_KEY:
        raise ServiceError("Set GEMINI_API_KEY in backend/.env and restart the backend.")
    return {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}

@lru_cache(maxsize=1)
def model_name():
    if GEMINI_MODEL:
        name = GEMINI_MODEL.removeprefix("models/")
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
            raise ServiceError("GEMINI_MODEL has an invalid format.")
        return name
    data = request_json("GET", f"{BASE}/models", headers=gemini_headers(), params={"pageSize": 100})
    candidates = [x["name"].removeprefix("models/") for x in data.get("models", [])
                  if "generateContent" in x.get("supportedGenerationMethods", [])
                  and "flash" in x.get("name", "").lower()
                  and not any(s in x.get("name", "").lower() for s in ("image", "audio", "live", "tts", "preview", "experimental"))]
    if not candidates:
        raise ServiceError("No suitable Flash model listed. Set GEMINI_MODEL manually from Google AI Studio.")
    # Favor inexpensive Flash-Lite where available, but permit an explicit override.
    return sorted(candidates, key=lambda x: ("lite" in x, x), reverse=True)[0]

def generate_json(system, prompt):
    primary = model_name()
    candidates = [primary, "gemini-3.1-flash-lite", "gemini-flash-lite-latest"]
    candidates = list(dict.fromkeys(candidates))
    last_error = None
    result = None
    for model in candidates:
        try:
            result = request_json("POST", f"{BASE}/models/{model}:generateContent", headers=gemini_headers(),
                body={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                      "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2,
                                           "maxOutputTokens": 8192}})
            break
        except ServiceError as exc:
            last_error = exc
            if "503" in str(exc) or "404" in str(exc) or "not available" in str(exc):
                continue
            raise
    if result is None:
        raise last_error or ServiceError("Gemini returned no response.")
    candidates_list = result.get("candidates", [])
    parts = candidates_list[0].get("content", {}).get("parts", []) if candidates_list else []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    try:
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("Expected object")
        return parsed
    except ValueError as exc:
        raise ServiceError("Gemini returned an incomplete or invalid JSON response. Retry with a shorter topic.") from exc
