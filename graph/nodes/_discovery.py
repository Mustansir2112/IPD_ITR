"""Shared machinery for the two deduction-discovery conversations.

n06 (salaried) and nb05 (business) run the identical loop -- ask one question
via Gemini Flash, interrupt for the answer, repeat until the model emits a
completion token -- and differ only in the questions they ask. Keeping the
control flow in one place means a fix to the interrupt handling, the question
cap or the failure path applies to both tracks automatically.
"""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt
from tax.policies import for_state

from agents.models import gemini_flash, groq_large, invoke_with_retry, local_interview, response_text
from graph.state import ITRState

COMPLETION_TOKEN = "DISCOVERY_COMPLETE"

# Hard ceiling on questions. The model decides when it has enough, but a
# conversation that never emits the completion token would otherwise loop
# forever and trap the user in an endless interrupt cycle.
MAX_QUESTIONS = 8


def run_discovery_turn(
    state: ITRState,
    *,
    system_prompt: str,
    known_data: str,
    interrupt_type: str,
    node_label: str,
) -> dict:
    """Runs one turn of a discovery conversation.

    Returns either a completion result (deduction_discovery_complete=True) or,
    after interrupting for the user's answer, the two new messages to append.
    The caller's conditional edge routes back into the node while the flag is
    still False.
    """
    audit = list(state.get("audit_trail") or [])
    errors = list(state.get("errors") or [])
    history = list(state.get("messages") or [])

    questions_asked = sum(1 for m in history if isinstance(m, AIMessage))

    if questions_asked >= MAX_QUESTIONS:
        audit.append(f"{node_label}: reached the {MAX_QUESTIONS} question limit, moving on")
        return {
            "deduction_discovery_complete": True,
            "audit_trail": audit,
            "current_phase": "deductions_discovered",
        }

    policy = for_state(state)
    prompt = [
        SystemMessage(content=f"{policy.label}, {policy.law}. Ask only for facts. Never supply tax advice."),
        SystemMessage(content=system_prompt.format(token=COMPLETION_TOKEN)),
        SystemMessage(content=f"KNOWN FINANCIAL DATA:\n{known_data}"),
        *history,
    ]
    if not history:
        prompt.append(HumanMessage(content="Please ask me your first question."))

    # Gemini is primary per the architecture, but its free tier allows only a
    # handful of requests per day -- fewer than one filing session needs. Groq
    # has a far larger allowance and handles a short multi-turn Q&A just as
    # well, so it takes over rather than letting the whole discovery
    # conversation be skipped. Abandoning discovery is the last resort, because
    # every unasked question is a deduction the taxpayer never gets to claim.
    text = None
    failures = []
    if state.get("demo_mode"):
        text = (COMPLETION_TOKEN if history else
                "Demo interview: how many rupees of eligible education loan interest did you pay? Enter 0 for none.")
    elif local_interview is not None:
        if history and response_text(history[-1]).strip().lower().rstrip(".!") in {"done", "i am done"}:
            text = COMPLETION_TOKEN
        else:
            try:
                text = response_text(local_interview.invoke(prompt))
            except Exception as exc:
                failures.append(f"local interview: {type(exc).__name__}")
    else:
        for model, name in ((gemini_flash, "gemini flash"), (groq_large, "groq")):
            try:
                text = response_text(invoke_with_retry(model, prompt, max_attempts=2))
                if text:
                    if name != "gemini flash":
                        audit.append(f"{node_label}: gemini unavailable, continuing on {name}")
                    break
            except Exception as e:
                failures.append(f"{name}: {type(e).__name__}")

    if not text:
        errors.append("Deduction discovery unavailable (" + "; ".join(failures) + ")")
        audit.append(f"{node_label}: no discovery model available, skipping discovery")
        return {
            "deduction_discovery_complete": True,
            "errors": errors,
            "validation_flags": [*(state.get("validation_flags") or []),
                                 {"field": "discovery", "severity": "error",
                                  "issue": "The deduction interview was unavailable."}],
            "audit_trail": audit,
            "current_phase": "deductions_discovered",
        }

    if COMPLETION_TOKEN in text.upper():
        audit.append(f"{node_label}: complete after {questions_asked} question(s)")
        return {
            "deduction_discovery_complete": True,
            "audit_trail": audit,
            "current_phase": "deductions_discovered",
        }

    answer = interrupt({
        "type": interrupt_type,
        "question": text,
        "demo_amount": state.get("demo_mode", False),
        "question_number": questions_asked + 1,
        "max_questions": MAX_QUESTIONS,
    })

    audit.append(f"{node_label}: Q{questions_asked + 1} asked and answered")

    return {
        "messages": [AIMessage(content=text), HumanMessage(content=str(answer))],
        "deduction_discovery_complete": False,
        "audit_trail": audit,
        "current_phase": "discovery_in_progress",
    }
