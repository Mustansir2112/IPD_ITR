from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# Maps the current_phase string each node writes to a progress percentage the
# frontend can render directly. Keys must stay in sync with the values written
# by graph/nodes/*.py -- an unknown phase falls back to the last known percent.
PHASE_TO_PERCENT: dict[str, int] = {
    "initialized": 0,
    "ingestion_complete": 10,
    "classification_complete": 20,
    "parsing_complete": 30,
    "identity_verified": 35,
    "form_selected": 40,
    "discovery_in_progress": 50,
    "deductions_discovered": 60,
    "reconciliation_done": 65,
    "computation_done": 75,
    "optimization_done": 80,
    "user_decided": 85,
    "json_generated": 90,
    "validated": 95,
    "complete": 100,
}

SessionStatus = Literal["processing", "waiting_for_input", "complete", "error"]

InterruptType = Literal[
    "deduction_discovery",
    "regime_selection",
    "confidence_confirmation",
    "presumptive_opt_in",
]


class StartSessionResponse(BaseModel):
    session_id: str
    status: str = "started"
    files_received: int = 0


class ResumeRequest(BaseModel):
    """The body of POST /sessions/{id}/resume.

    user_input is deliberately untyped: it carries a plain string for a
    discovery answer, {"chosen_regime": ..., "accepted_suggestions": [...]} for
    a regime decision, {"opt_in": bool} for presumptive taxation, and a mapping
    of corrected values for a confidence confirmation.

    interrupt_id should be echoed back from the event that asked the question.
    It is optional for convenience, but sending it is strongly recommended: it
    is what stops a reconnecting client from answering the same question twice
    and having the duplicate consumed by the following question.
    """

    user_input: Any = None
    interrupt_id: Optional[str] = None


class ResumeResponse(BaseModel):
    session_id: str
    status: str = "resumed"


class StatusEvent(BaseModel):
    """Shape of each Server-Sent Event pushed on /sessions/{id}/events."""

    phase: str
    percent: int
    status: SessionStatus
    audit_trail: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    interrupt_data: Optional[dict] = None
    # Echo this back on /resume so a duplicate answer can be rejected.
    interrupt_id: Optional[str] = None


class ValidationFlag(BaseModel):
    field: str
    issue: str
    severity: str


class ResultsResponse(BaseModel):
    session_id: str
    final_outputs_ready: bool
    itr_form_type: Optional[str] = None
    taxpayer_type: Optional[str] = None
    user_pan: Optional[str] = None
    recommended_regime: Optional[str] = None
    recommendation_reason: Optional[str] = None
    user_chosen_regime: Optional[str] = None
    old_regime: Optional[dict] = None
    new_regime: Optional[dict] = None
    final_tax_breakdown: Optional[dict] = None
    optimization_suggestions: list[dict] = Field(default_factory=list)
    user_accepted_suggestions: list[str] = Field(default_factory=list)
    validation_flags: list[dict] = Field(default_factory=list)
    itr_json_payload: Optional[dict] = None
    audit_trail: list[str] = Field(default_factory=list)
    payment_amount: Optional[float] = None
    errors: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    groq: bool
    gemini: bool
    ollama: bool
    models: list[str] = Field(default_factory=list)
    # Names the Groq models actually being requested, and any that the platform
    # no longer serves. Providers retire models on a published schedule, and a
    # health check that only proved a key was present reported "ok" while every
    # cloud call in the graph came back 404 model_not_found.
    groq_models: list[str] = Field(default_factory=list)
    retired_models: list[str] = Field(default_factory=list)


def percent_for(phase: str, fallback: int = 0) -> int:
    return PHASE_TO_PERCENT.get(phase, fallback)
