"""Confirm uncertain source fields before identity, classification or computation."""
import json
from functools import lru_cache

from langgraph.types import interrupt

from graph.nodes.n03_parse import DOC_ROUTING, TEMPLATE_DIR
from graph.nodes.n04_verify import is_valid_pan
from graph.state import ITRState
from ocr.confidence import CRITICAL_FIELDS
from tax.money import optional_amount


@lru_cache
def field_schema():
    fields = {}
    for filename, source, channel in DOC_ROUTING.values():
        template = json.loads((TEMPLATE_DIR / filename).read_text(encoding="utf-8"))
        for field, description in template.items():
            fields[f"{source}.{field}"] = (channel, field, description.split()[0])
    return fields


def validate_corrections(pending: dict, answer: dict) -> dict:
    if not isinstance(answer, dict) or set(answer) - set(pending["fields"]):
        raise ValueError("Choose only fields shown for review.")
    if any(key not in answer for key in pending.get("required_fields", [])):
        raise ValueError("Supply the missing required fields shown for review.")
    changes = {}
    for key, value in answer.items():
        _, field, kind = field_schema()[key]
        if kind == "number":
            value = optional_amount(value)
            if value is None or value < 0:
                raise ValueError("Enter a non-negative amount.")
        elif not isinstance(value, str) or not 0 < len(value.strip()) <= 160:
            raise ValueError("Enter a short text value.")
        elif field.endswith("pan") and not is_valid_pan(value):
            raise ValueError("Enter a valid PAN.")
        changes[key] = value
    return changes


def review_extraction(state: ITRState) -> dict:
    fields = [k for k in state.get("low_confidence_fields") or [] if k in field_schema()]
    if not fields:
        return {}
    values = {}
    kinds = {}
    for key in fields:
        channel, field, kind = field_schema()[key]
        document = state.get(channel)
        values[key] = document.get(field) if isinstance(document, dict) else None
        kinds[key] = kind
    required = []
    for key in fields:
        source, field = key.split(".", 1)
        if values[key] in (None, "") and field in CRITICAL_FIELDS.get(source, []):
            required.append(key)
    pending = {"required_fields": required,"type": "confidence_confirmation", "fields": fields, "values": values,
               "kinds": kinds, "message": "Check the source values before tax is calculated."}
    changes = validate_corrections(pending, interrupt(pending))
    updates = {}
    for key, value in changes.items():
        channel, field, _ = field_schema()[key]
        original = state.get(channel)
        document = updates.setdefault(channel, dict(original) if isinstance(original, dict) else {})
        document[field] = value
        document["field_flags"] = {**document.get("field_flags", {}), field: "confirmed"}
    return {**updates, "user_confirmed_low_confidence": True,
            "audit_trail": [*state["audit_trail"],
                            f"review_extraction: reviewed {len(fields)} fields, corrected {len(changes)}"]}
