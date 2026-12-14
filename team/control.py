"""Windows lifecycle for a single, time-limited, loopback-only team worker."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ITR-Team"
BASE = HOME / hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:12]
STATE = BASE / "status.json"
LOG = BASE / "service.log"
BINARY = HOME / "bin/cloudflared-2026.12.0.exe"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def status():
    return json.loads(STATE.read_text()) if STATE.is_file() else {}


def running():
    import msvcrt
    with (BASE / "lock").open("a+b") as f:
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return True
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        return False


def wait_for(check, seconds, reason, stop=lambda: False):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if stop():
            raise RuntimeError("Stop requested.")
        try:
            result = check()
            if result:
                return result
        except httpx.HTTPError:
            pass
        time.sleep(.5)
    raise RuntimeError(reason)


def check_origin(url):
    with httpx.Client(timeout=6, trust_env=False) as client:
        page = client.get(url + "/")
        protected = client.get(url + "/api/health")
        return (page.status_code == 200 and 'action="/team/login"' in page.text
                and protected.status_code == 401)


def check_local(port):
    response = httpx.get(f"http://127.0.0.1:{port}/ready", timeout=6, trust_env=False)
    return response.status_code == 200 and response.json() == {
        "status": "ok", "ollama": True, "sqlite": True}


def preflight(args):
    if not shutil.which("ollama"):
        raise RuntimeError("Install Ollama for Windows first.")
    if not args.local:
        if not BINARY.is_file() and not shutil.which("cloudflared"):
            raise RuntimeError("Install cloudflared using the team guide.")
        if any((Path.home() / ".cloudflared" / f"config.{ext}").exists() for ext in ("yml", "yaml")):
            raise RuntimeError("An existing cloudflared config may override Quick Tunnel. See the guide.")
    for port in (args.port, args.model_port):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError(f"Port {port} already in use. Choose a different port.") from None


@contextmanager
def child(cmd, **kw):
    process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, creationflags=HIDDEN, **kw)
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def configure(folder, model_port):
    for key in list(os.environ):
        if key.upper().startswith(("LANGCHAIN", "LANGSMITH", "GROQ", "GEMINI", "GOOGLE_", "TUNNEL_",
                                   "OTEL_", "OLLAMA_ORIGINS", "VITE_")):
            os.environ.pop(key)
    os.environ.update(
        APP_MODE="team", ENV="production", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
        GROQ_API_KEY="", GOOGLE_API_KEY="", TEAM_OLLAMA_PORT=str(model_port),
        OLLAMA_HOST=f"127.0.0.1:{model_port}", OLLAMA_NO_CLOUD="1",
        OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_MAX_QUEUE="5",
        UPLOAD_DIR=str(folder / "uploads"), OUTPUT_DIR=str(folder / "outputs"),
        SESSIONS_DB=str(folder / "sessions.db"),
    )


@contextmanager
def models(args, stop):
    from config import settings, OLLAMA_ORIGIN
    # Keep a pre-existing desktop Ollama and its global configuration untouched.
    with child(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        def tags():
            if process.poll() is not None:
                raise RuntimeError("Dedicated Ollama failed to start. Check its port and installation.")
            return httpx.get(OLLAMA_ORIGIN + "/api/tags", timeout=3, trust_env=False).raise_for_status().json()
        available = wait_for(tags, 25, "Ollama did not respond.", stop)
        required = {settings.LOCAL_CLASSIFY_MODEL, settings.NUEXTRACT_MODEL}
        missing = required - {item["name"] for item in available["models"]}
        if missing:
            raise RuntimeError("Download missing models with ollama pull: " + ", ".join(sorted(missing)))
        print("[OK] Private Ollama catalog verified", ", ".join(sorted(required)), flush=True)
        try:
            yield process
        finally:
            if process.poll() is None:
                try:
                    with httpx.Client(timeout=4, trust_env=False) as client:
                        for loaded in client.get(OLLAMA_ORIGIN + "/api/ps").json()["models"]:
                            client.post(OLLAMA_ORIGIN + "/api/generate",
                                        json={"model": loaded["name"], "keep_alive": 0})
                except (httpx.HTTPError, ValueError, KeyError):
                    pass


@contextmanager
def application(args, codes, stop):
    import uvicorn
    from team.web import create_app
    host = f"127.0.0.1:{args.port}"
    server = create_app(host, codes, "http://" + host if args.local else None)
    worker = uvicorn.Server(uvicorn.Config(server, host="127.0.0.1", port=args.port,
                            access_log=False, proxy_headers=False, ws="none", log_level="critical",
                            limit_concurrency=32, timeout_keep_alive=5))
    thread = threading.Thread(target=worker.run, daemon=True)
    thread.start()
    try:
        wait_for(lambda: check_local(args.port), 30, "Database or app readiness check failed.", stop)
        print("[OK] SQLite checkpoint read and local health verified", flush=True)
        yield server.state.access, thread
    finally:
        worker.should_exit = True
        thread.join(30)


@contextmanager
def tunnel(args, access, stop):
    if args.local:
        yield None
        return
    binary = str(BINARY) if BINARY.is_file() else shutil.which("cloudflared")
    cmd = [binary, "tunnel", "--no-autoupdate", "--metrics", "127.0.0.1:0",
           "--url", f"http://127.0.0.1:{args.port}"]
    env = dict(os.environ)
    if any(v.startswith(("http://127.0.0.1", "http://localhost"))
           for k, v in env.items() if k.upper() in ("HTTP_PROXY", "HTTPS_PROXY")):
        for key in list(env):
            if key.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR"):
                env.pop(key, None)
    with child(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
               text=True, encoding="utf-8", errors="replace") as process:
        def read_log():
            for line in process.stdout:
                match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com\b", line)
                if match and not access.origin:
                    access.origin = match.group()
                is_err = (" ERR " in line or "level=error" in line
                          or (not access.origin and ("failed " in line.lower() or "x509:" in line.lower())))
                if is_err:
                    # Only startup/transport diagnostics. Never persist visitor URLs.
                    if not access.origin:
                        print(line[:360], flush=True)
                    else:
                        print("Cloudflare transport error. Check connectivity on port 7844.", flush=True)

        threading.Thread(target=read_log, daemon=True).start()

        def connected():
            if process.poll() is not None:
                raise RuntimeError("cloudflared exited during startup. See the service log.")
            return access.origin
        wait_for(connected, 60, "No Quick Tunnel URL. Check Cloudflare connectivity.", stop)
        yield process


def serve(args):
    import msvcrt
    with (BASE / "lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        folder = BASE / args.run
        folder.mkdir()
        credentials = folder / "access.txt"
        info = {"run": args.run, "port": args.port, "local": args.local}

        def publish(stage, **fields):
            temp = folder / "status.tmp"
            temp.write_text(json.dumps(dict(info, stage=stage, **fields)))
            temp.replace(STATE)

        def stop():
            return (folder / "stop").exists()

        publish("starting", step="Checking prerequisites...")
        try:
            preflight(args)
            configure(folder, args.model_port)
            codes = [secrets.token_urlsafe(24) for _ in range(args.slots)]
            publish("starting", step=f"Starting private Ollama on 127.0.0.1:{args.model_port}...")
            with models(args, stop) as engine:
                publish("starting", step=f"Starting team server on 127.0.0.1:{args.port}...")
                with application(args, codes, stop) as (access, thread):
                    if not args.local:
                        publish("starting", step="Opening Cloudflare Quick Tunnel...")
                    with tunnel(args, access, stop) as connector:
                        publish("starting", step=f"Verifying HTTPS endpoint ({access.origin})...")
                        wait_for(lambda: check_origin(access.origin), 75,
                                 "HTTPS sign-in or API protection check failed. Check DNS and Cloudflare.", stop)
                        credentials.write_text("".join(f"Tester {i+1}   {code}\n" for i, code in enumerate(codes)))
                        deadline = time.time() + 60 * args.minutes
                        publish("ready", url=access.origin, expires=deadline)
                        while time.time() < deadline and not stop():
                            if (not thread.is_alive() or engine.poll() is not None or
                                    (connector and connector.poll() is not None)):
                                raise RuntimeError("A team service exited. Restart the team session.")
                            time.sleep(.5)
                        publish("stopping")
            publish("stopped")
        except Exception as exc:
            message = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
            print("Startup or service failure:", message, flush=True)
            publish("failed", detail=message)
        finally:
            credentials.unlink(missing_ok=True)


def show(info):
    if info.get("stage") != "ready":
        raise RuntimeError(info.get("detail", "Team server is not ready."))
    print("[OK] Frontend sign-in and protected API checked. SQLite and Ollama model catalog verified.")
    print("Local URL:" if info["local"] else "Public HTTPS URL:", info["url"])
    print("Private codes:", BASE / info["run"] / "access.txt")
    print("Automatic stop:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(info["expires"])))
    print("Log:", LOG)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "health", "stop", "serve"])
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--model-port", default=11439, type=int)
    parser.add_argument("--slots", default=5, type=int)
    parser.add_argument("--minutes", default=120, type=int)
    parser.add_argument("--run", default=secrets.token_hex(12))
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{24}", args.run):
        parser.error("Invalid run ID")
    BASE.mkdir(parents=True, exist_ok=True)
    if args.action == "serve":
        return serve(args)
    if args.action == "start":
        if running():
            raise RuntimeError("A team session already exists. Use health-check.ps1 or stop-team-testing.ps1.")
        if not 1 <= args.slots <= 5 or not 1 <= args.minutes <= 480 or args.port == args.model_port:
            raise RuntimeError("Use 1-5 slots, 1-480 minutes, and distinct ports.")
        preflight(args)
        with LOG.open("a", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, "-m", "team.control", "serve",
                                        *sys.argv[2:], "--run", args.run],
                                       cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=log, creationflags=HIDDEN)
        last_step = [None]

        def started():
            info = status()
            if info.get("run") == args.run:
                step = info.get("step")
                if info.get("stage") == "starting" and step and step != last_step[0]:
                    last_step[0] = step
                    print(f"[..] {step}", flush=True)
                if info.get("stage") != "starting":
                    return info
            if process.poll() is not None:
                raise RuntimeError("Launcher stopped. See the service log.")
        try:
            show(wait_for(started, 235, "Timed out starting the team worker."))
        except BaseException:
            folder = BASE / args.run
            if folder.exists():
                (folder / "stop").touch()
            raise
    elif not running():
        if args.action == "health":
            raise RuntimeError("No active team session.")
        print("Team testing is already stopped.")
    elif args.action == "stop":
        info = status()
        (BASE / info["run"] / "stop").touch()
        wait_for(lambda: not running(), 120, "Still shutting down. Check the service log.")
        print("[OK] Team services stopped. Test data retained.")
    else:
        info = status()
        if info.get("stage") != "ready" or not check_local(info["port"]) or not check_origin(info["url"]):
            raise RuntimeError("Team checks failed or startup is still in progress.")
        show(info)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Team testing: {error}\nLog: {LOG}", file=sys.stderr)
        sys.exit(1)
