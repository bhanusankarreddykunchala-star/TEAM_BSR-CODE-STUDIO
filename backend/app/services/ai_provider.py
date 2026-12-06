"""Configurable AI provider abstraction supporting Google Gemini and explicit Demo Mode."""

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import AppSetting


logger = logging.getLogger("team_bsr_studio.ai")


@dataclass
class AIRuntimeConfig:
    provider: str  # auto | gemini | demo
    effective_mode: str  # gemini | demo
    api_key: str
    model: str
    has_api_key: bool


def get_ai_runtime_config(db: Optional[Session] = None) -> AIRuntimeConfig:
    """Resolve active AI configuration from DB overrides + environment variables."""
    settings = get_settings()
    provider = settings.ai_provider
    model = settings.gemini_model
    api_key = settings.gemini_api_key

    if db is not None:
        rows = {
            row.key: row.value
            for row in db.query(AppSetting)
            .filter(AppSetting.key.in_(["ai_provider", "gemini_model", "gemini_api_key"]))
            .all()
        }
        if rows.get("ai_provider"):
            provider = rows["ai_provider"]
        if rows.get("gemini_model"):
            model = rows["gemini_model"]
        if rows.get("gemini_api_key"):
            api_key = rows["gemini_api_key"]

    clean_key = (api_key or "").strip()
    effective = settings.effective_ai_mode(override_key=clean_key, override_provider=provider)
    return AIRuntimeConfig(
        provider=(provider or "auto").lower(),
        effective_mode=effective,
        api_key=clean_key,
        model=model or "gemini-2.5-flash",
        has_api_key=bool(clean_key),
    )


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    """Parse JSON from a model response, stripping markdown code fences if present."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {"items": parsed}
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def call_gemini_json(
    prompt: str,
    system_instruction: str,
    config: AIRuntimeConfig,
) -> Dict[str, Any]:
    """Call Google Gemini API and return parsed JSON along with metadata.

    Raises RuntimeError if Gemini is not configured or the request fails.
    """
    if config.effective_mode != "gemini" or not config.api_key:
        raise RuntimeError("Gemini API key is not configured or Demo Mode is active.")

    from google import genai
    from google.genai import types

    start = time.perf_counter()
    client = genai.Client(api_key=config.api_key)
    response = client.models.generate_content(
        model=config.model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    raw_text = getattr(response, "text", "") or ""
    parsed = _extract_json_block(raw_text)
    if parsed is None:
        raise RuntimeError("Gemini returned a response that could not be parsed as structured JSON.")
    return {
        "data": parsed,
        "duration_ms": elapsed_ms,
        "model_used": config.model,
    }


def test_gemini_connection(config: AIRuntimeConfig) -> Dict[str, Any]:
    """Verify Gemini API connectivity using a minimal prompt."""
    if not config.api_key:
        return {
            "connected": False,
            "mode": "demo",
            "model": config.model,
            "message": "No GEMINI_API_KEY configured. Running in explicit DEMO MODE.",
        }
    try:
        from google import genai

        start = time.perf_counter()
        client = genai.Client(api_key=config.api_key)
        resp = client.models.generate_content(
            model=config.model,
            contents="Reply with OK",
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        return {
            "connected": True,
            "mode": "gemini",
            "model": config.model,
            "latency_ms": latency_ms,
            "message": f"Connected to {config.model} ({(resp.text or 'OK').strip()[:40]}).",
        }
    except Exception as exc:
        logger.warning("Gemini connection test failed: %s", exc)
        return {
            "connected": False,
            "mode": "demo",
            "model": config.model,
            "message": f"Gemini connection failed: {str(exc)[:220]}",
        }
