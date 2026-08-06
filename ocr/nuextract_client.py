import json
import re
from pathlib import Path

import httpx

from config import settings

OLLAMA_URL = "http://localhost:11434/api/generate"

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)


def _strip_fences(raw: str) -> str:
    if not raw.startswith("```"):
        return raw
    parts = raw.split("```")
    if len(parts) < 2:
        return raw
    body = parts[1]
    if body.startswith("json"):
        body = body[4:]
    return body.strip()


def _parse_first_json_object(raw: str) -> dict:
    """NuExtract3 is Qwen3.5-based, so its output is not a bare JSON document:
    it emits the object, then a <think></think> block, then repeats the object.
    A plain json.loads() fails on the trailing content. Strip the reasoning
    blocks and decode only the first complete object."""
    text = _THINK_BLOCK.sub("", _strip_fences(raw)).strip()

    start = text.find("{")
    if start == -1:
        return {}

    try:
        parsed, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return {}

    return parsed if isinstance(parsed, dict) else {}


def extract_with_nuextract(raw_text: str, template_path: Path) -> dict:
    """Calls NuExtract3 via the raw Ollama API.

    template_path: path to a .json file containing the extraction schema.
    Returns the extracted dict. Returns {} on any failure -- never raises.
    """
    try:
        template_str = Path(template_path).read_text(encoding="utf-8")
    except Exception:
        return {}

    prompt = (
        "<|input|>\n"
        "### Template:\n"
        f"{template_str}\n"
        "### Text:\n"
        f"{raw_text}\n"
        "<|output|>"
    )

    try:
        resp = httpx.post(
            OLLAMA_URL,
            json={
                "model": settings.NUEXTRACT_MODEL,
                "prompt": prompt,
                "stream": False,
                "raw": True,          # CRITICAL: prevents double template wrapping
                "keep_alive": "5m",   # stays loaded across the ingestion phase
                "options": {"temperature": 0},
            },
            timeout=180.0,
        )
        resp.raise_for_status()
        return _parse_first_json_object(resp.json()["response"])
    except Exception:
        return {}
