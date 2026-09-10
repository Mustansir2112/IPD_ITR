import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from langchain_core.runnables import RunnableConfig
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
from graph.builder import graph
from graph.state import make_initial_state
from storage.checkpointer import close_checkpointer

MAX_FILES = 10
POLL_INTERVAL = 0.3

# Keeps a reference to every in-flight graph run. Without this, asyncio only
# holds a weak reference to the task and it can be garbage collected mid-run.
_running_tasks: dict[str, asyncio.Task] = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    for task in _running_tasks.values():
        if not task.done():
            task.cancel()
    # aiosqlite runs a worker thread that outlives the event loop unless the
    # connection is closed here, which surfaces as "Event loop is closed".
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
                identifier = getattr(item, "interrupt_id", None) or getattr(item, "id", None)
                return value, (str(identifier) if identifier else None)
    return None, None


def _interrupt_payload(snapshot) -> dict | None:
    return _pending_interrupt(snapshot)[0]


def _derive_status(values: dict, interrupt_data: dict | None) -> str:
    if interrupt_data:
        return "waiting_for_input"
    if values.get("final_outputs_ready"):
        return "complete"
    if values.get("current_phase") == "complete":
        return "complete"
    return "processing"


def _build_event(snapshot) -> dict:
    values = snapshot.values or {}
    interrupt_data, interrupt_id = _pending_interrupt(snapshot)
    phase = values.get("current_phase", "initialized")
    return {
        "phase": phase,
        "percent": percent_for(phase),
        "status": _derive_status(values, interrupt_data),
        # Only the tail is streamed; the full trail is available from /results.
        "audit_trail": (values.get("audit_trail") or [])[-3:],
        "errors": values.get("errors") or [],
        "interrupt_data": interrupt_data,
        "interrupt_id": interrupt_id,
    }


@app.post("/sessions/start", response_model=StartSessionResponse)
async def start_session(files: list[UploadFile] = File(...)):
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
    session_dir = Path(settings.UPLOAD_DIR) / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    saved_paths: list[str] = []
    for upload in files:
        name = Path(upload.filename or "document.pdf").name
        if not name.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"{name} is not a PDF.")
        destination = session_dir / name
        destination.write_bytes(await upload.read())
        saved_paths.append(str(destination))

    initial_state = make_initial_state(session_id, saved_paths)
    config = _config(session_id)

    # Persist the initial state before returning so the event stream has
    # something to report the moment the frontend connects.
    await graph.aupdate_state(config, initial_state)

    async def _run():
        try:
            await graph.ainvoke(initial_state, config=config)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            # Surface the failure through state so the event stream reports it
            # instead of the run appearing to hang forever.
            try:
                snapshot = await graph.aget_state(config)
                existing = list((snapshot.values or {}).get("errors") or [])
            except Exception:
                existing = []
            await graph.aupdate_state(
                config,
                {"errors": existing + [f"Processing failed: {e}"], "current_phase": "error"},
            )

    _running_tasks[session_id] = asyncio.create_task(_run())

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

    async def generator():
        last_signature = None
        try:
            while True:
                try:
                    snapshot = await graph.aget_state(config)
                except Exception as e:
                    yield f"data: {json.dumps({'status': 'error', 'errors': [str(e)], 'phase': 'error', 'percent': 0, 'audit_trail': [], 'interrupt_data': None})}\n\n"
                    return

                event = _build_event(snapshot)
                # Re-send whenever the phase, status or pending question changes
                # -- phase alone would miss a second discovery question, which
                # leaves the same phase in place.
                signature = (
                    event["phase"],
                    event["status"],
                    json.dumps(event["interrupt_data"], sort_keys=True, default=str),
                    len(event["errors"]),
                )
                if signature != last_signature:
                    yield f"data: {json.dumps(event, default=str)}\n\n"
                    last_signature = signature
                    if event["status"] in ("complete", "error"):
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
    snapshot = await graph.aget_state(config)
    if not (snapshot.values or {}):
        raise HTTPException(status_code=404, detail="Unknown session.")

    pending, pending_id = _pending_interrupt(snapshot)
    if not pending:
        raise HTTPException(
            status_code=409, detail="This session is not currently waiting for input."
        )

    # Reject an answer aimed at a question that has already been answered.
    # /resume returns as soon as the background task is created, so a client
    # that reconnects in that window sees the old interrupt again; without this
    # check the stale answer would be consumed by the *next* question instead.
    if body.interrupt_id and pending_id and body.interrupt_id != pending_id:
        raise HTTPException(
            status_code=409,
            detail="This answer refers to a question that has already been answered.",
        )

    async def _resume():
        try:
            await graph.ainvoke(Command(resume=body.user_input), config=config)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            try:
                current = await graph.aget_state(config)
                existing = list((current.values or {}).get("errors") or [])
            except Exception:
                existing = []
            await graph.aupdate_state(
                config,
                {"errors": existing + [f"Resume failed: {e}"], "current_phase": "error"},
            )

    _running_tasks[session_id] = asyncio.create_task(_resume())
    return ResumeResponse(session_id=session_id, status="resumed")


@app.get("/sessions/{session_id}/results", response_model=ResultsResponse)
async def get_results(session_id: str):
    snapshot = await graph.aget_state(_config(session_id))
    values = snapshot.values or {}
    if not values:
        raise HTTPException(status_code=404, detail="Unknown session.")

    return ResultsResponse(
        session_id=session_id,
        final_outputs_ready=bool(values.get("final_outputs_ready")),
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
        itr_json_payload=values.get("itr_json_payload"),
        audit_trail=values.get("audit_trail") or [],
        payment_amount=values.get("payment_amount"),
        errors=values.get("errors") or [],
    )


@app.get("/sessions/{session_id}/download/{artifact}")
async def download_artifact(session_id: str, artifact: str):
    artifacts = {
        "json": (f"{session_id}_ITR.json", "application/json"),
        "pdf": (f"{session_id}_Summary.pdf", "application/pdf"),
    }
    if artifact not in artifacts:
        raise HTTPException(status_code=400, detail="Artifact must be 'json' or 'pdf'.")

    filename, media_type = artifacts[artifact]
    path = Path(settings.OUTPUT_DIR) / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{filename} has not been generated yet.")

    return FileResponse(path=str(path), media_type=media_type, filename=filename)


@app.get("/health", response_model=HealthResponse)
async def health():
    import httpx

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
                    elif response.status_code in (401, 403):
                        # A rejected key is a different failure from a retired
                        # model, and must not be reported as one.
                        groq_ok = False
                        break
        except Exception:
            # Network trouble is not evidence that a model was decommissioned,
            # so leave both lists alone rather than raising a false alarm.
            pass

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
