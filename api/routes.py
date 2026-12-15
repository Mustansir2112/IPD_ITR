import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from weakref import WeakValueDictionary

from api.answers import validate_answer
from api.uploads import save_uploads

from typing import Annotated
from tax.policies import DEFAULT, for_state, REGISTRY
from fastapi import Form, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from langchain_core.runnables import RunnableConfig
from langgraph.graph import START
from langgraph.types import Command

from api.schemas import (
    HealthResponse,
    ResultsResponse,
    ResumeRequest,
    ResumeResponse,
    StartSessionResponse,
    percent_for,
)
from config import settings
from graph.builder import get_graph
from graph.state import make_initial_state
from storage.checkpointer import close_checkpointer

MAX_FILES = 10
POLL_INTERVAL = 0.3

# Keeps a reference to every in-flight graph run. Without this, asyncio only
# holds a weak reference to the task and it can be garbage collected mid-run.
_running_tasks: dict[str, asyncio.Task] = {}


_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
_run_failures: dict[str, str] = {}
# Team runs release the slot at every human interrupt. Reading a checkpoint
# and downloading a completed draft never compete for the GPU.
_team_slot = asyncio.Semaphore(1)


def _schedule(session_id, command):
    config = _config(session_id)

    async def run():
        try:
            if settings.APP_MODE == "team":
                async with _team_slot:
                    await get_graph().ainvoke(command, config=config)
            else:
                await get_graph().ainvoke(command, config=config)
        except ValueError as exc:
            # Never present a partial computation when input validation failed.
            detail = str(exc)
            if not detail.startswith(("Pension salary", "Employee pension", "Amounts must", "Exempt allowances",
                                      "Deduction amounts", "Amount exceeds", "Enter a rupee", "Unsupported tax period")):
                detail = "An amount or document could not be verified. Review the inputs and start again."
            await get_graph().aupdate_state(config, {
                "current_phase": "validation_blocked", "final_outputs_ready": False,
                "validation_flags": [{"field": "inputs", "severity": "error", "issue": detail}]},
                as_node="n14_generate_outputs")
        except Exception:
            message = "Processing stopped. Check the documents and start a new session."
            _run_failures[session_id] = message
            await get_graph().aupdate_state(config, {"errors": [message], "current_phase": "error"},
                                      as_node="n14_generate_outputs")
            _run_failures.pop(session_id, None)
        finally:
            _running_tasks.pop(session_id, None)

    _running_tasks[session_id] = asyncio.create_task(run())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    tasks = list(_running_tasks.values())
    for task in tasks:
        if not task.done():
            task.cancel()
    # aiosqlite runs a worker thread that outlives the event loop unless the
    # connection is closed here, which surfaces as "Event loop is closed".
    await asyncio.gather(*tasks, return_exceptions=True)
    get_graph.cache_clear()
    await close_checkpointer()


app = FastAPI(title="ITR Agent", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _config(session_id: str) -> RunnableConfig:
    """Every checkpointer call is keyed by thread_id, which is the session id."""
    return {"configurable": {"thread_id": session_id}}


def _pending_interrupt(snapshot) -> tuple[dict | None, str | None]:
    """Returns the pending interrupt value and its id, if the graph is paused.

    The id matters: /resume returns as soon as the background task is created,
    so a client that reconnects immediately afterwards can still observe the
    old interrupt and answer it a second time. Carrying the id lets both sides
    tell one question from the next.
    """
    for task in getattr(snapshot, "tasks", ()) or ():
        for item in getattr(task, "interrupts", ()) or ():
            value = getattr(item, "value", None)
            if isinstance(value, dict):
                identifier = getattr(item, "id", None)
                return value, (str(identifier) if identifier else None)
    return None, None


def _interrupt_payload(snapshot) -> dict | None:
    return _pending_interrupt(snapshot)[0]


def _derive_status(values: dict, interrupt_data: dict | None) -> str:
    if values.get("current_phase") == "error":
        return "error"
    if values.get("current_phase") == "validation_blocked":
        return "blocked"
    if interrupt_data:
        return "waiting_for_input"
    if values.get("final_outputs_ready"):
        return "complete"
    if values.get("current_phase") == "complete":
        return "complete"
    return "processing"


def _build_event(snapshot) -> dict:
    values: dict = snapshot.values or {}
    interrupt_data, interrupt_id = _pending_interrupt(snapshot)
    session_id = values.get("session_id")
    try:
        metadata = for_state(values).metadata()
    except ValueError:
        metadata = {}
    if session_id in _run_failures or not metadata:
        values = {**values, "current_phase": "error", "errors": ["Unsupported saved period or failed run."]}
    if session_id in _running_tasks or values.get("current_phase") in ("error", "validation_blocked"):
        interrupt_data, interrupt_id = None, None
    phase = values.get("current_phase", "initialized")
    if (_derive_status(values, interrupt_data) == "processing" and session_id not in _running_tasks):
        values = {**values, "current_phase": "error"}
        phase = "error"
    return {
        "policy": metadata,
        "phase": phase,
        "percent": percent_for(phase),
        "status": _derive_status(values, interrupt_data),
        "audit_trail": values.get("audit_trail") or [],
        "errors": (["Processing stopped. Check the documents and start a new session."]
                   if phase == "error" else []),
        "interrupt_data": interrupt_data,
        "interrupt_id": interrupt_id,
    }


@app.get("/policies")
async def policies():
    return {"default": DEFAULT, "policies": [p.metadata() for p in REGISTRY.values()]}


@app.post("/sessions/start", response_model=StartSessionResponse)
async def start_session(files: list[UploadFile] = File(...),
                        tax_period: Annotated[str, Form()] = DEFAULT,
                        resident: Annotated[bool, Form()] = True,
                        age_group: Annotated[str, Form()] = "below_60",
                        government_employer: Annotated[bool, Form()] = False):
    """Saves the uploaded PDFs and starts the graph in the background.

    This must return in milliseconds. Awaiting graph.ainvoke() here would hold
    the HTTP response open until the first interrupt, which is 10-30 seconds,
    and the frontend could not open its event stream until then.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files were uploaded.")
    if len(files) > MAX_FILES:
        raise HTTPException(
            status_code=400, detail=f"At most {MAX_FILES} files can be uploaded at once."
        )

    session_id = str(uuid.uuid4())
    try:
        initial_state = make_initial_state(session_id, [], tax_period, resident, age_group, government_employer)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    session_dir = Path(settings.UPLOAD_DIR) / session_id
    saved_paths = await save_uploads(files, session_dir)

    initial_state["uploaded_file_paths"] = saved_paths
    initial_state["demo_mode"] = settings.APP_MODE == "demo"
    config = _config(session_id)

    # Persist the initial state before returning so the event stream has
    # something to report the moment the frontend connects.
    await get_graph().aupdate_state(config, initial_state, as_node=START)

    _schedule(session_id, None)

    return StartSessionResponse(
        session_id=session_id, status="started", files_received=len(saved_paths)
    )


@app.get("/sessions/{session_id}/events")
async def stream_events(session_id: str):
    """Server-Sent Events stream of graph progress.

    The stream is deliberately held open while the graph waits for user input
    rather than closed. EventSource reconnects automatically on close, so
    closing at an interrupt would produce a reconnect every few seconds for as
    long as the user takes to answer. Staying open also means the events that
    follow a resume arrive on the same connection.
    """
    config = _config(session_id)

    if not (await get_graph().aget_state(config)).values:
        raise HTTPException(404, "Unknown session.")

    async def generator():
        last_signature = None
        try:
            while True:
                try:
                    snapshot = await get_graph().aget_state(config)
                except Exception:
                    yield f"data: {json.dumps({'status': 'error', 'errors': ['Session storage unavailable.'], 'phase': 'error', 'percent': 0, 'audit_trail': [], 'interrupt_data': None, 'interrupt_id': None})}\n\n"
                    return

                event = _build_event(snapshot)
                # Re-send whenever the phase, status or pending question changes
                # -- phase alone would miss a second discovery question, which
                # leaves the same phase in place.
                signature = (
                    event["interrupt_id"],
                    event["phase"],
                    event["status"],
                    json.dumps(event["interrupt_data"], sort_keys=True, default=str),
                    len(event["errors"]),
                    len(event["audit_trail"]),
                )
                if signature != last_signature:
                    yield f"data: {json.dumps(event, default=str)}\n\n"
                    last_signature = signature
                    if event["status"] in ("complete", "blocked", "error"):
                        return

                await asyncio.sleep(POLL_INTERVAL)
        except asyncio.CancelledError:
            return

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # stops nginx buffering the stream
        },
    )


@app.post("/sessions/{session_id}/resume", response_model=ResumeResponse)
async def resume_session(session_id: str, body: ResumeRequest):
    """Feeds the user's answer back into the paused graph.

    Like /start this returns immediately; the resumed run continues in the
    background and its progress arrives over the event stream.
    """
    config = _config(session_id)
    lock = _locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        snapshot = await get_graph().aget_state(config)
        if not snapshot.values:
            raise HTTPException(404, "Unknown session.")
        event = _build_event(snapshot)
        if event["status"] != "waiting_for_input" or body.interrupt_id != event["interrupt_id"]:
            raise HTTPException(409, "This question is no longer waiting for an answer.")
        try:
            answer = validate_answer(event["interrupt_data"], body.user_input)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        _schedule(session_id, Command(resume={body.interrupt_id: answer}))
    return ResumeResponse(session_id=session_id, status="resumed")


def _valid_period(values: dict) -> bool:
    try:
        for_state(values)
    except ValueError:
        return False
    return True


def _can_review_donation(values: dict) -> bool:
    errors = {flag.get("field") for flag in values.get("validation_flags", [])
              if flag.get("severity") == "error"}
    return (values.get("current_phase") == "validation_blocked"
            and _valid_period(values) and errors == {"80G"}
            and bool((values.get("deduction_profile") or {}).get("donations_80g")))


@app.post("/sessions/{session_id}/review-donation", response_model=ResumeResponse)
async def reopen_donation_review(session_id: str):
    """Resume a previously blocked draft from its reconciled sources."""
    config = _config(session_id)
    async with _locks.setdefault(session_id, asyncio.Lock()):
        snapshot = await get_graph().aget_state(config)
        values = snapshot.values
        if not values:
            raise HTTPException(404, "Unknown session.")
        if session_id in _running_tasks or not _can_review_donation(values):
            raise HTTPException(409, "This draft is unavailable for donation review.")
        await get_graph().aupdate_state(config, {
            "validation_flags": [f for f in values["validation_flags"] if f.get("field") != "80G"],
            "old_regime": None, "new_regime": None, "final_tax_breakdown": None,
            "recommended_regime": None, "recommendation_reason": None, "user_chosen_regime": None,
            "optimization_suggestions": [], "user_accepted_suggestions": [],
            "itr_json_payload": None, "payment_amount": None, "final_outputs_ready": False,
            "current_phase": "reconciliation_done",
        }, as_node="n08_reconcile_tds")
        _schedule(session_id, None)
    return ResumeResponse(session_id=session_id)


@app.get("/sessions/{session_id}/results", response_model=ResultsResponse)
async def get_results(session_id: str):
    snapshot = await get_graph().aget_state(_config(session_id))
    values = snapshot.values or {}
    if not values:
        raise HTTPException(status_code=404, detail="Unknown session.")

    status = _build_event(snapshot)["status"]
    return ResultsResponse(
        policy=_build_event(snapshot)["policy"], rule_sources=values.get("rule_sources") or [],
        evidence=values.get("evidence") or [],
        can_review_donation=_can_review_donation(values),
        session_id=session_id,
        status=status,
        final_outputs_ready=status == "complete" and bool(values.get("final_outputs_ready")),
        itr_form_type=values.get("itr_form_type"),
        taxpayer_type=values.get("taxpayer_type"),
        user_pan=values.get("user_pan"),
        recommended_regime=values.get("recommended_regime"),
        recommendation_reason=values.get("recommendation_reason"),
        user_chosen_regime=values.get("user_chosen_regime"),
        old_regime=values.get("old_regime"),
        new_regime=values.get("new_regime"),
        final_tax_breakdown=values.get("final_tax_breakdown"),
        optimization_suggestions=values.get("optimization_suggestions") or [],
        user_accepted_suggestions=values.get("user_accepted_suggestions") or [],
        validation_flags=values.get("validation_flags") or [],
        itr_json_payload=values.get("itr_json_payload") if status == "complete" else None,
        audit_trail=values.get("audit_trail") or [],
        payment_amount=values.get("payment_amount"),
        errors=_build_event(snapshot)["errors"],
    )


@app.get("/sessions/{session_id}/download/{artifact}")
async def download_artifact(session_id: str, artifact: str):
    artifacts = {
        "json": (f"{session_id}_ITR.json", "application/json"),
        "pdf": (f"{session_id}_Summary.pdf", "application/pdf"),
    }
    if artifact not in artifacts:
        raise HTTPException(status_code=400, detail="Artifact must be 'json' or 'pdf'.")

    snapshot = await get_graph().aget_state(_config(session_id))
    if not snapshot.values:
        raise HTTPException(404, "Unknown session.")
    if _build_event(snapshot)["status"] != "complete" or not snapshot.values.get("final_outputs_ready"):
        raise HTTPException(409, "Draft artifacts are unavailable for this session.")
    filename, media_type = artifacts[artifact]
    path = Path(settings.OUTPUT_DIR) / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{filename} has not been generated yet.")

    return FileResponse(path=str(path), media_type=media_type, filename=filename)


@app.get("/health", response_model=HealthResponse)
async def health():
    import httpx

    if settings.APP_MODE == "demo":
        return HealthResponse(status="demo", groq=False, gemini=False, ollama=False)

    ollama_up = False
    models: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get("http://localhost:11434/api/tags")
            if response.status_code == 200:
                ollama_up = True
                models = [m.get("name", "") for m in response.json().get("models", [])]
    except Exception:
        ollama_up = False

    # A key being present says nothing about whether the models it addresses
    # still exist. Groq retired the whole Llama family on a published date, and
    # because this check only tested for a non-empty key it kept reporting "ok"
    # while nb01, n06, n10 and n11 all failed with 404 model_not_found. Asking
    # the platform about each configured model costs no tokens and no quota.
    if settings.APP_MODE == "local":
        available = ollama_up and {settings.NUEXTRACT_MODEL, settings.LOCAL_CLASSIFY_MODEL} <= set(models)
        return HealthResponse(status="ok" if available else "degraded", groq=False, gemini=False,
                              ollama=available, models=models)

    groq_models = sorted({settings.GROQ_LARGE_MODEL, settings.GROQ_FAST_MODEL})
    retired: list[str] = []
    groq_ok = bool(settings.GROQ_API_KEY)

    if groq_ok:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                for model in groq_models:
                    response = await client.get(
                        f"https://api.groq.com/openai/v1/models/{model}",
                        headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                    )
                    if response.status_code == 404:
                        retired.append(model)
                    elif not response.is_success:
                        # A rejected key is a different failure from a retired
                        # model, and must not be reported as one.
                        groq_ok = False
                        break
        except Exception:
            # Network trouble is not evidence that a model was decommissioned,
            # so leave both lists alone rather than raising a false alarm.
            groq_ok = False

    if retired:
        groq_ok = False

    gemini_ok = bool(settings.GOOGLE_API_KEY)

    return HealthResponse(
        status="ok" if (groq_ok and gemini_ok and ollama_up) else "degraded",
        groq=groq_ok,
        gemini=gemini_ok,
        ollama=ollama_up,
        models=models,
        groq_models=groq_models,
        retired_models=retired,
    )
