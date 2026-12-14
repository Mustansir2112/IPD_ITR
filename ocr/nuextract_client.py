import json
import re
from time import monotonic
from pathlib import Path

import httpx

from config import OLLAMA_ORIGIN, settings

OLLAMA_URL = OLLAMA_ORIGIN + "/api/generate"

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


def _read_extraction(lines, deadline: float) -> dict:
    """Finish a plain JSON response before NuExtract starts repeating it."""
    text = ""
    for line in lines:
        if monotonic() >= deadline:
            return {}
        if not line:
            continue
        chunk = json.loads(line)
        if chunk.get("error"):
            return {}
        token = chunk.get("response", "")
        text += token
        # Wait for the full response if there is a preamble, in particular
        # a reasoning block that may itself contain a JSON object.
        if "}" in token and text.lstrip().startswith("{"):
            fields = _parse_first_json_object(text)
            if fields:
                return fields
        if chunk.get("done"):
            return _parse_first_json_object(text)
    return {}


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
        deadline = monotonic() + 180
        with httpx.stream(
            "POST",
            OLLAMA_URL,
            json={
                "model": settings.NUEXTRACT_MODEL,
                "prompt": prompt,
                "stream": True,
                "raw": True,          # CRITICAL: prevents double template wrapping
                "keep_alive": "5m",   # stays loaded across the ingestion phase
                "options": {"temperature": 0},
            },
            timeout=180.0, trust_env=False,
        ) as resp:
            resp.raise_for_status()
            return _read_extraction(resp.iter_lines(), deadline)
    except Exception:
        return {}
