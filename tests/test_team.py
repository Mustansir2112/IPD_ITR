"""Automated tests for team-testing authentication, isolation, limits, and lifecycle."""
import asyncio
from types import SimpleNamespace
import zipfile

import httpx
import pytest
import pytest_asyncio

from api import routes
from config import settings
from demo.fixtures import SAMPLES, extracted_fields
from graph.builder import get_graph
from storage.checkpointer import close_checkpointer
from team import web

ORIGIN = "https://team-test.trycloudflare.com"
LOCAL_HOST = "127.0.0.1:8765"
CODES = ["alpha-code-1", "beta-code-2"]


def _build_team_assets(monkeypatch, tmp_path):
    """Create isolated built frontend assets and synthetic pack inside tmp_path."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "samples").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><html><head></head><body>ok</body></html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (dist / "assets" / "app.css").write_text("body{}", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (dist / "samples" / "salaried_form16.pdf").write_bytes((SAMPLES / "salaried_form16.pdf").read_bytes())

    pdf_dir = tmp_path / "output" / "pdf"
    high_value = pdf_dir / "high-value"
    high_value.mkdir(parents=True)
    pack = pdf_dir / "ITR-high-value-tests.zip"
    with zipfile.ZipFile(pack, "w") as zf:
        for name in web.PDF_NAMES:
            content = f"%PDF-1.4\n% synthetic {name}\n".encode()
            (high_value / f"{name}.pdf").write_bytes(content)
            zf.writestr(f"PDFs/{name}.pdf", content)

    monkeypatch.setattr(web, "DIST", dist)
    monkeypatch.setattr(web, "PACK", pack)


@pytest_asyncio.fixture
async def team_app(monkeypatch, tmp_path):
    """Build an isolated team FastAPI app backed by temporary SQLite storage."""
    get_graph.cache_clear()
    await close_checkpointer()
    routes._running_tasks.clear()
    routes._run_failures.clear()

    monkeypatch.setattr(settings, "APP_MODE", "team")
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(settings, "OUTPUT_DIR", tmp_path / "outputs")
    monkeypatch.setattr(settings, "SESSIONS_DB", tmp_path / "sessions.db")
    _build_team_assets(monkeypatch, tmp_path)

    async def fake_ready():
        await routes.get_graph().aget_state(routes._config("team-health"))
        return {"status": "ok", "ollama": True, "sqlite": True}

    monkeypatch.setattr(web, "ready", fake_ready)

    app = web.create_app(LOCAL_HOST, CODES, ORIGIN)
    yield app

    for task in list(routes._running_tasks.values()):
        if not task.done():
            task.cancel()
    await asyncio.gather(*routes._running_tasks.values(), return_exceptions=True)
    routes._running_tasks.clear()
    routes._run_failures.clear()
    get_graph.cache_clear()
    await close_checkpointer()


def _client(app, origin=ORIGIN):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=origin,
        headers={"Host": origin.split("://")[1], "Origin": origin},
    )


async def _login(client, code):
    return await client.post("/team/login", data={"code": code}, follow_redirects=False)


def test_create_app_requires_team_production_mode(monkeypatch):
    monkeypatch.setattr(settings, "APP_MODE", "live")
    monkeypatch.setattr(settings, "ENV", "production")
    with pytest.raises(RuntimeError):
        web.create_app(LOCAL_HOST, CODES, ORIGIN)

    monkeypatch.setattr(settings, "APP_MODE", "team")
    monkeypatch.setattr(settings, "ENV", "development")
    with pytest.raises(RuntimeError):
        web.create_app(LOCAL_HOST, CODES, ORIGIN)


@pytest.mark.asyncio
async def test_host_validation_and_ready_probe(team_app):
    async with _client(team_app) as client:
        bad_host = await client.get("/", headers={"Host": "evil.example.com"})
        assert bad_host.status_code == 400

        # /ready is only served on the loopback local_host, not the public origin.
        public_ready = await client.get("/ready")
        assert public_ready.status_code == 401

        local_ready = await client.get("/ready", headers={"Host": LOCAL_HOST})
        assert local_ready.status_code == 200
        assert local_ready.json() == {"status": "ok", "ollama": True, "sqlite": True}


@pytest.mark.asyncio
async def test_auth_cookies_headers_and_restricted_surface(team_app):
    async with _client(team_app) as client:
        home = await client.get("/")
        assert home.status_code == 200
        assert 'action="/team/login"' in home.text
        assert home.headers["x-frame-options"] == "DENY"
        assert home.headers["referrer-policy"] == "same-origin"
        assert home.headers["cache-control"] == "private, no-store"
        assert home.headers["cloudflare-cdn-cache-control"] == "no-store"
        assert home.headers["x-robots-tag"] == "noindex, nofollow"

        assert (await client.get("/api/health")).status_code == 401
        assert (await client.get("/team/samples.zip")).status_code == 401
        assert (await client.get("/processing/some-id")).status_code == 401

        bad_login = await _login(client, "wrong-code")
        assert bad_login.status_code == 401
        assert "Invalid access code." in bad_login.text

        ok_login = await _login(client, CODES[0])
        assert ok_login.status_code == 303
        set_cookie = ok_login.headers["set-cookie"]
        assert "__Host-itr=" in set_cookie
        assert "HttpOnly" in set_cookie
        assert "SameSite=strict" in set_cookie
        assert "Secure" in set_cookie

        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["ollama"] is True
        assert health.json()["groq"] is False
        assert health.json()["gemini"] is False

        # Swagger, OpenAPI, SSE stream, and arbitrary paths stay disabled.
        for path in ("/docs", "/redoc", "/openapi.json", "/api/tags", "/api/sessions/x/events", "/samples/../secret.pdf"):
            assert (await client.get(path)).status_code == 404

        assert (await client.get("/team/samples.zip")).status_code == 200

        # Logging out revokes the session token immediately.
        logout = await client.post("/team/logout", follow_redirects=False)
        assert logout.status_code == 303
        assert (await client.get("/api/health")).status_code == 401


@pytest.mark.asyncio
async def test_origin_and_payload_limits(team_app):
    async with _client(team_app) as client:
        assert (await _login(client, CODES[0])).status_code == 303

        bad_origin = await client.post(
            "/api/sessions/start",
            headers={"Origin": "https://attacker.example"},
            content=b"x",
        )
        assert bad_origin.status_code == 403

        no_length = await client.post(
            "/api/sessions/start",
            headers={"Transfer-Encoding": "chunked"},
            content=b"x",
        )
        assert no_length.status_code == 411

        too_large_action = await client.post(
            "/api/sessions/missing/resume",
            headers={"Content-Length": str(20000)},
            content=b"{}",
        )
        assert too_large_action.status_code == 413

        too_large_upload = await client.post(
            "/api/sessions/start",
            headers={"Content-Length": str(2 * 1024 * 1024)},
            content=b"x",
        )
        assert too_large_upload.status_code == 413

        non_sample = await client.post(
            "/api/sessions/start",
            files=[("files", ("real.pdf", b"%PDF-1.4 real-taxpayer-data", "application/pdf"))],
        )
        assert non_sample.status_code == 400

        sample_bytes = (SAMPLES / "salaried_form16.pdf").read_bytes()
        too_many = [("files", (f"f{i}.pdf", sample_bytes, "application/pdf")) for i in range(4)]
        assert (await client.post("/api/sessions/start", files=too_many)).status_code == 400


@pytest.mark.asyncio
async def test_session_isolation_queueing_and_team_workflow(team_app, monkeypatch):
    import graph.nodes.n03_parse as n03_parse
    import graph.nodes._discovery as discovery

    monkeypatch.setattr(n03_parse, "extract_with_nuextract", extracted_fields)

    class FakeModel:
        def invoke(self, prompt):
            return SimpleNamespace(content=discovery.COMPLETION_TOKEN)

    monkeypatch.setattr(discovery, "local_interview", FakeModel())
    monkeypatch.setattr("graph.nodes.n07_build_deduction_profile.profile_reader", FakeModel())

    async with _client(team_app) as alice, _client(team_app) as bob:
        assert (await _login(alice, CODES[0])).status_code == 303
        assert (await _login(bob, CODES[1])).status_code == 303

        sample_bytes = (SAMPLES / "salaried_form16.pdf").read_bytes()
        start = await alice.post(
            "/api/sessions/start", data={"tax_period": "FY2024-25"},
            files=[("files", ("salaried_form16.pdf", sample_bytes, "application/pdf"))],
        )
        assert start.status_code == 200, start.text
        sid = start.json()["session_id"]

        # While Alice's run is active, Alice cannot start a second concurrent run,
        # while Bob can still access his own session space and queue work.
        if sid in routes._running_tasks:
            busy = await alice.post(
                "/api/sessions/start",
                files=[("files", ("salaried_form16.pdf", sample_bytes, "application/pdf"))],
            )
            assert busy.status_code == 429

        # Bob cannot view or mutate Alice's session or artifacts.
        for path in (
            f"/processing/{sid}",
            f"/results/{sid}",
            f"/api/sessions/{sid}/progress",
            f"/api/sessions/{sid}/results",
            f"/api/sessions/{sid}/download/json",
            f"/api/sessions/{sid}/download/pdf",
        ):
            assert (await bob.get(path)).status_code == 404
        assert (await bob.post(f"/api/sessions/{sid}/resume", json={"user_input": "x", "interrupt_id": "1"})).status_code == 404

        # Poll progress and answer interrupts until complete.
        for _ in range(20):
            task = routes._running_tasks.get(sid)
            if task:
                await asyncio.wait_for(asyncio.shield(task), 10)
            prog = await alice.get(f"/api/sessions/{sid}/progress")
            assert prog.status_code == 200
            event = prog.json()
            if event["status"] == "complete":
                break
            assert event["status"] == "waiting_for_input", event
            qtype = event["interrupt_data"]["type"]
            ans = {"chosen_regime": "new", "accepted_suggestions": []} if qtype == "regime_selection" else "done"
            res = await alice.post(
                f"/api/sessions/{sid}/resume",
                json={"user_input": ans, "interrupt_id": event["interrupt_id"]},
            )
            assert res.status_code == 200, res.text
        else:
            pytest.fail("Team session did not complete in time")

        results = await alice.get(f"/api/sessions/{sid}/results")
        assert results.status_code == 200
        assert results.json()["final_outputs_ready"] is True

        for artifact in ("json", "pdf"):
            assert (await bob.get(f"/api/sessions/{sid}/download/{artifact}")).status_code == 404
            dl = await alice.get(f"/api/sessions/{sid}/download/{artifact}")
            assert dl.status_code == 200
            assert len(dl.content) > 0

        # Re-logging in with Alice's code invalidates her old cookie while retaining her session ownership.
        async with _client(team_app) as alice_new:
            assert (await _login(alice_new, CODES[0])).status_code == 303
            assert (await alice.get("/api/health")).status_code == 401
            assert (await alice_new.get(f"/api/sessions/{sid}/results")).status_code == 200
