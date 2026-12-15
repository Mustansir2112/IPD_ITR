"""Serve a production SPA and an explicit subset of FastAPI in one ASGI worker."""
from pathlib import Path
from hashlib import sha256
import re

from tax.policies import DEFAULT
from fastapi import Form, Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
import httpx

from api import routes
from config import OLLAMA_ORIGIN, settings
from demo.fixtures import sample_digests
from team.access import Access, Gate

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend/dist"
PACK = ROOT / "output/pdf/ITR-high-value-tests.zip"
PDF_NAMES = ("salary-5085", "salary-nil", "salary-review", "credits-matched", "credits-short",
             "trader-limit", "trader-over", "profession-limit", "equity-split")


async def ready():
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            data = (await client.get(OLLAMA_ORIGIN + "/api/tags")).raise_for_status().json()
        installed = {item["name"] for item in data["models"]}
        if not {settings.LOCAL_CLASSIFY_MODEL, settings.NUEXTRACT_MODEL} <= installed:
            raise RuntimeError("Required models missing")
        await routes.get_graph().aget_state(routes._config("team-health"))
    except Exception:
        raise HTTPException(503, "Check the local models and session database.") from None
    return {"status": "ok", "ollama": True, "sqlite": True}


def owned(request: Request, session_id: str):
    if request.app.state.access.owners.get(session_id) != request.state.slot:
        raise HTTPException(404, "Unknown session.")


async def progress(session_id: str):
    snapshot = await routes.get_graph().aget_state(routes._config(session_id))
    if not snapshot.values:
        raise HTTPException(404, "Unknown session.")
    return routes._build_event(snapshot)


def create_app(local_host, codes, origin=None):
    if settings.APP_MODE != "team" or settings.ENV != "production":
        raise RuntimeError("Use the isolated team launcher.")
    server = FastAPI(lifespan=routes.lifespan, docs_url=None, redoc_url=None,
                     openapi_url=None, redirect_slashes=False)
    server.state.local_host = local_host
    access = server.state.access = Access(origin, codes)
    server.add_middleware(Gate)
    server.get("/ready")(ready)
    index = (DIST / "index.html").read_text(encoding="utf-8").replace(
        "</head>", '<meta name="itr-team" content="poll"></head>')
    allowed = sample_digests() | {
        sha256((PACK.parent / "high-value" / (name + ".pdf")).read_bytes()).digest()
        for name in PDF_NAMES
    }
    assets = {f.name: f for f in (DIST / "assets").iterdir()
              if f.suffix in (".css", ".js") and f.is_file() and not f.is_symlink()}
    if not assets or not PACK.is_file():
        raise RuntimeError("Build the frontend and generate the test pack first.")

    @server.get("/api/health")
    async def health():
        await ready()
        return {"status": "ok", "ollama": True, "groq": False, "gemini": False}

    server.get("/api/policies")(routes.policies)

    @server.post("/api/sessions/start")
    async def start(request: Request, files: list[UploadFile] = File(...),
                    tax_period: str = Form(DEFAULT), resident: bool = Form(True),
                    age_group: str = Form("below_60"), government_employer: bool = Form(False)):
        if not 1 <= len(files) <= 3:
            raise HTTPException(400, "Use one to three supplied PDFs for a team case.")
        for upload in files:
            if sha256(await upload.read()).digest() not in allowed:
                raise HTTPException(400, "Team testing accepts only the supplied synthetic PDFs.")
            await upload.seek(0)
        result = await routes.start_session(files, tax_period, resident, age_group, government_employer)
        access.owners[result.session_id] = request.state.slot
        return result

    prefix = "/api/sessions/{session_id}/"
    for method, path, endpoint in (
        ("GET", "progress", progress), ("GET", "results", routes.get_results),
        ("POST", "resume", routes.resume_session),
        ("POST", "review-donation", routes.reopen_donation_review),
        ("GET", "download/{artifact}", routes.download_artifact),
    ):
        server.add_api_route(prefix + path, endpoint, methods=[method], dependencies=[Depends(owned)])

    @server.get("/")
    @server.get("/results/{session_id}", dependencies=[Depends(owned)])
    @server.get("/processing/{session_id}", dependencies=[Depends(owned)])
    async def home():
        return HTMLResponse(index)

    @server.get("/assets/{name}")
    async def asset(name: str):
        if name not in assets:
            raise HTTPException(404)
        return FileResponse(assets[name])

    @server.get("/samples/{name}")
    async def sample(name: str):
        if not re.fullmatch(r"[a-z0-9_]+\.pdf", name):
            raise HTTPException(404)
        file = DIST / "samples" / name
        if not file.is_file() or file.is_symlink() or sha256(file.read_bytes()).digest() not in allowed:
            raise HTTPException(404)
        return FileResponse(file)

    @server.get("/team/samples.zip")
    async def samples():
        return FileResponse(PACK, filename=PACK.name)

    @server.get("/favicon.svg")
    async def icon():
        return FileResponse(DIST / "favicon.svg")
    return server
