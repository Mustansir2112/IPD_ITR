# ITR Agent — Remote Team Testing Guide

This guide documents how to temporarily expose **ITR Agent** from your Windows laptop for remote testing by 1–5 teammates using **Cloudflare Quick Tunnel**, while keeping all computation (local LLM inference, PDF extraction, SQLite session state, and tax computation) on your laptop.

---

## 1. Actual Application Architecture

In normal local development (`APP_MODE=live` or `APP_MODE=demo`, `ENV=development` or `ENV=production`):

- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind + Zustand SPA. In dev mode (`npm.cmd --prefix frontend run dev`), Vite serves port `5173` and proxies `/api/*` to `http://127.0.0.1:8000` (`frontend/vite.config.ts`).
- **Backend (`main.py`, `api/routes.py`, `graph/builder.py`)**: FastAPI + LangGraph workflow served on `127.0.0.1:8000`.
- **Progress Streaming**: `GET /sessions/{session_id}/events` holds a Server-Sent Events (SSE) stream open across LangGraph interrupts (`frontend/src/hooks/useSessionEvents.ts`).
- **Persistence (`storage/checkpointer.py`)**:
  - `ENV=development`: in-memory `MemorySaver` (lost on restart).
  - `ENV=production`: SQLite `AsyncSqliteSaver` (`aiosqlite`) at `settings.SESSIONS_DB`.
- **PDF & OCR (`ocr/extractor.py`)**: Native text/table extraction via `pdfplumber`, with `PyMuPDF` + `EasyOCR` fallback for scanned PDFs.
- **LLM Providers (`config.py`, `agents/models.py`, `ocr/nuextract_client.py`)**:
  - **Local Ollama (`http://localhost:11434`)**: `llama3.2:3b` (document classification in `n02_classify.py`) and `numind/nuextract3:Q4_K_M` (structured JSON extraction in `ocr/nuextract_client.py`).
  - **Cloud LLMs (`live` mode only)**: Groq (`GROQ_LARGE_MODEL`, `GROQ_FAST_MODEL`) and Google Gemini (`GEMINI_FLASH_MODEL`) for deduction discovery (`graph/nodes/_discovery.py`), deduction profile parsing (`n07_build_deduction_profile.py`), business activity classification (`nb01_classify_business.py`), optimization (`n10_optimize.py`), and narrative explanation (`n14_generate_outputs.py`).
  - **`demo` mode**: Uses deterministic synthetic fixture outputs (`demo/fixtures.py`) and keyword classification without calling Ollama or cloud APIs.

---

## 2. Temporary Hosting Architecture (`APP_MODE=team`)

```text
Teammates' Browsers
        |
        | HTTPS (https://<random>.trycloudflare.com)
        v
Cloudflare Quick Tunnel (cloudflared)
        |
        | HTTP (loopback only: 127.0.0.1:8765)
        v
team.web FastAPI + Production SPA Server (single Uvicorn worker)
        |
        +---- Static SPA (frontend/dist) + /team/login + /team/logout + /team/samples.zip
        |
        +---- Authenticated /api/* routes (Gate middleware + session ownership checks)
                  |
                  +---- LangGraph + SQLite Checkpointer (per-run sessions.db)
                  +---- Serialized GPU Queue (_team_slot = asyncio.Semaphore(1))
                  +---- Private Ollama (127.0.0.1:11439, OLLAMA_NO_CLOUD=1)
                            |
                            +---- llama3.2:3b (classify, interview, profile, business activity)
                            +---- numind/nuextract3:Q4_K_M (PDF field extraction)
```

### Why this design fits this repository

1. **Single public URL and same-origin API**: `team/web.py` serves the built `frontend/dist` bundle alongside `/api/*` on `127.0.0.1:8765`. The browser calls relative `/api/...` paths (`frontend/src/api/client.ts`), avoiding CORS preflight issues and HTTP/HTTPS mixed-content errors.
2. **Polling instead of SSE over Quick Tunnel**: Cloudflare Quick Tunnels buffer or drop long-lived idle SSE streams (`EventSource`). When `team/web.py` serves `index.html`, it injects `<meta name="itr-team" content="poll">`. The frontend detects `teamMode` and switches `useSessionEvents.ts` from `EventSource` to short-lived `GET /api/sessions/{session_id}/progress` requests every 2+ seconds with exponential backoff. Normal local `dev`/`demo` modes keep SSE untouched.
3. **100% local LLM inference without touching `.env` or desktop Ollama**:
   - `config.py` loads `Settings(_env_file=None)` when `APP_MODE=team`, preventing `.env` cloud keys (`GROQ_API_KEY`, `GOOGLE_API_KEY`) from being read.
   - `agents/models.py`, `graph/nodes/_discovery.py`, `n07_build_deduction_profile.py`, `n10_optimize.py`, `n14_generate_outputs.py`, and `nb01_classify_business.py` route team inference to local Ollama (`llama3.2:3b` and `numind/nuextract3:Q4_K_M`) and compute explanations locally.
   - `team/control.py` starts a separate, isolated `ollama serve` bound to `127.0.0.1:11439` (`OLLAMA_NO_CLOUD=1`), leaving your existing desktop Ollama process on port `11434` untouched.
4. **Why Cloudflare Quick Tunnel is sufficient (and when to switch)**:
   - With SSE replaced by short `/progress` polls, 1 MiB upload caps (`1–3` synthetic PDFs), and serialized inference, all requests are standard short HTTP/HTTPS calls that work reliably over a Cloudflare Quick Tunnel (`cloudflared tunnel --url http://127.0.0.1:8765`) with zero Cloudflare account setup or port forwarding.
   - Switch to a **Named Cloudflare Tunnel** (with a custom domain + Cloudflare Access email OTP) only if you later need a persistent URL across restarts, multi-day testing, or edge-level email authentication before traffic reaches your laptop.

---

## 3. Prerequisites and Installation Commands

Run all commands from the repository root (`c:\Users\Mustansir\Desktop\Programs\ITR`) unless noted otherwise.

### 3.1 Python 3.11, `uv`, and backend packages

```powershell
uv venv --python 3.11
uv pip install -r requirements.txt
uv pip install -r requirements-dev.txt
```

`scripts/start-team-testing.ps1` verifies at startup that `.venv\Scripts\python.exe` can import:
`langgraph`, `fastapi`, `pymupdf`, `pdfplumber`, `reportlab`, `httpx`, `uvicorn`, `langchain_ollama`, `langgraph.checkpoint.sqlite.aio`.

### 3.2 Node.js and frontend dependencies

```powershell
npm.cmd --prefix frontend ci
```

### 3.3 Ollama for Windows and required models

Install Ollama for Windows, then pull both local models used by team mode:

```powershell
ollama pull llama3.2:3b
ollama pull numind/nuextract3:Q4_K_M
ollama list
```

Expected sizes on disk: `llama3.2:3b` (~2.0 GB) and `numind/nuextract3:Q4_K_M` (~3.4 GB).

### 3.4 `cloudflared` for Windows

`team/control.py` looks for either:
1. `%LOCALAPPDATA%\ITR-Team\bin\cloudflared-2026.12.0.exe` (currently installed and verified on this machine: `cloudflared version 2026.12.0`), or
2. `cloudflared` on `PATH` (e.g., via `winget install --id Cloudflare.cloudflared`).

To install or restore the pinned binary manually into `%LOCALAPPDATA%\ITR-Team\bin\`:

```powershell
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\ITR-Team\bin" | Out-Null
Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/download/2026.12.0/cloudflared-windows-amd64.exe" `
  -OutFile "$env:LOCALAPPDATA\ITR-Team\bin\cloudflared-2026.12.0.exe"
& "$env:LOCALAPPDATA\ITR-Team\bin\cloudflared-2026.12.0.exe" --version
```

### 3.5 Synthetic test document pack

`team/web.py` requires `output/pdf/ITR-high-value-tests.zip` and `output/pdf/high-value/*.pdf` to exist. If missing, generate them with:

```powershell
.\.venv\Scripts\python.exe scripts/make_stress_documents.py
```

---

## 4. Environment Variables

### Team testing mode (managed automatically)

You do **not** edit `.env` for team testing. `team/control.py` injects an isolated environment into the team worker process and explicitly strips `LANGCHAIN*`, `LANGSMITH*`, `GROQ*`, `GEMINI*`, `GOOGLE_*`, `TUNNEL_*`, `OTEL_*`, `OLLAMA_ORIGINS`, and `VITE_*`:

| Variable | Team Value | Purpose |
|---|---|---|
| `APP_MODE` | `team` | Enables team mode; causes `config.py` to ignore `.env` |
| `ENV` | `production` | Enables SQLite LangGraph checkpointing |
| `TEAM_OLLAMA_PORT` | `11439` (default) | Directs `OLLAMA_ORIGIN` to the private loopback Ollama |
| `OLLAMA_HOST` | `127.0.0.1:11439` | Binds the private Ollama worker strictly to loopback |
| `OLLAMA_NO_CLOUD` | `1` | Disables Ollama cloud offloading |
| `OLLAMA_NUM_PARALLEL` | `1` | Processes one LLM request at a time inside Ollama |
| `OLLAMA_MAX_LOADED_MODELS` | `1` | Prevents loading two models simultaneously into 6 GB VRAM |
| `OLLAMA_MAX_QUEUE` | `5` | Caps Ollama's internal queue |
| `GROQ_API_KEY` / `GOOGLE_API_KEY` | `""` | Cleared so no cloud LLM calls are possible |
| `LANGSMITH_TRACING` / `LANGCHAIN_TRACING_V2` | `false` | Disables external tracing |
| `UPLOAD_DIR` / `OUTPUT_DIR` / `SESSIONS_DB` | `%LOCALAPPDATA%\ITR-Team\<repo-hash>\<run>\...` | Isolates team test files from your local `data/` directory |

### Local development `.env` (reference only)

See `.env.example` for normal local development (`APP_MODE=live` or `demo`, `ENV=development`, `GROQ_API_KEY`, `GOOGLE_API_KEY`, `UPLOAD_DIR`, `OUTPUT_DIR`, `SESSIONS_DB`). Never commit `.env`.

---

## 5. One-Time Setup Checklist

1. Complete Section 3 (`.venv`, `frontend/node_modules`, Ollama models `llama3.2:3b` and `numind/nuextract3:Q4_K_M`, `cloudflared`, and `output/pdf/ITR-high-value-tests.zip`).
2. Confirm no global `~/.cloudflared/config.yml` or `config.yaml` exists (`team/control.py` refuses to start Quick Tunnel if one exists, because a named-tunnel config file can override Quick Tunnel flags):
   ```powershell
   Get-ChildItem "$env:USERPROFILE\.cloudflared\config.y*ml" -ErrorAction SilentlyContinue
   ```
3. Set Windows power settings on AC power so your laptop does **not** go to sleep while teammates are testing (sleeping drops the tunnel and causes Cloudflare `Error 1033`).
4. Review your pre-existing desktop Ollama firewall exposure (see Section 14).

---

## 6. Daily Startup Instructions

From the repository root, run:

```powershell
.\scripts\start-team-testing.ps1
```

Optional parameters:
- `-Slots <1..5>` (default `5`): number of unique teammate access codes to generate.
- `-Minutes <1..480>` (default `120`): auto-shutdown deadline in minutes.
- `-Port <1024..65535>` (default `8765`): local loopback port for the FastAPI/SPA server.
- `-ModelPort <1024..65535>` (default `11439`): local loopback port for the private Ollama instance.
- `-LocalOnly`: starts the authenticated team server on `http://127.0.0.1:8765` without opening a Cloudflare Tunnel (useful for local smoke testing).

### What the startup script checks and prints

1. Verifies `.venv`, `frontend/node_modules`, required Python packages, `ollama`, `cloudflared`, free ports, and absence of conflicting `~/.cloudflared/config.yml`.
2. Builds `frontend/dist` (`npm.cmd --prefix frontend run build`).
3. Starts private `ollama serve` on `127.0.0.1:11439` and verifies `llama3.2:3b` and `numind/nuextract3:Q4_K_M`.
4. Starts `team.web` on `127.0.0.1:8765` and verifies `/ready` (Ollama + SQLite).
5. Starts `cloudflared`, waits for the `https://*.trycloudflare.com` URL, and verifies through the public HTTPS tunnel that `GET /` returns the sign-in page and `GET /api/health` returns `401`.

Healthy output looks like:

```text
[OK] Frontend sign-in and protected API checked. SQLite and Ollama model catalog verified.
Public HTTPS URL: https://<random-words>.trycloudflare.com
Private codes: C:\Users\Mustansir\AppData\Local\ITR-Team\<repo-hash>\<run-id>\access.txt
Automatic stop: YYYY-MM-DD HH:MM:SS
Log: C:\Users\Mustansir\AppData\Local\ITR-Team\<repo-hash>\service.log
```

---

## 7. How to Obtain the Public URL

The URL is printed at the end of `.\scripts\start-team-testing.ps1`. If you clear your terminal or open a new window, run:

```powershell
.\scripts\health-check.ps1
```

This re-verifies local readiness + public HTTPS availability and prints the active URL, private codes path, automatic stop timestamp, and log file path.

---

## 8. How to Authorize Teammates

1. Open the `access.txt` path printed by `start-team-testing.ps1` or `health-check.ps1`:
   ```powershell
   $status = Get-Content "$env:LOCALAPPDATA\ITR-Team\*\status.json" | ConvertFrom-Json
   Get-Content "$env:LOCALAPPDATA\ITR-Team\*\$($status.run)\access.txt"
   ```
2. It contains up to 5 lines (`Tester 1   <24-byte-urlsafe-token>`, ..., `Tester 5   <token>`).
3. Send **one distinct code** privately to each teammate along with the `https://*.trycloudflare.com` URL.
4. **Do not share the same code between two people**: `team/access.py` enforces one active browser cookie per slot. If a second person signs in with the same code, the first person's session cookie is immediately invalidated (allowing a teammate to reconnect from a refreshed browser while preventing code sharing).
5. **To revoke all codes early**: run `.\scripts\stop-team-testing.ps1` (which deletes `access.txt`) and run `.\scripts\start-team-testing.ps1` to mint fresh codes.

---

## 9. Instructions to Share With Teammates

Send your teammates these steps alongside their individual access code:

1. Open the HTTPS link in your browser (`https://...trycloudflare.com`).
2. Enter your personal **Access code** and click **Sign in**. Keep your code private.
3. **Use synthetic PDFs only** (real tax PDFs are blocked):
   - Either click one of the bundled example buttons (**Salaried example**, **Business example**, **Extraction review**) on the upload page, **or**
   - Click **Download test PDFs and expected results** in the top banner (`/team/samples.zip`), extract it, and upload 1–3 PDFs from that pack.
4. Click **Start preparing return** and keep the tab open.
   - All document parsing and AI steps run on the host laptop, one step at a time. If multiple teammates submit at once, your screen will wait in the queue (`Your step is queued or running on the host laptop...`) and automatically advance.
5. Answer any interactive questions (confidence confirmation, presumptive opt-in, deduction interview, regime choice) using fictional figures. Note: in the deduction interview, you can type `done` when finished.
6. On the results page, verify the figures and test downloading **Computation JSON** and **Summary PDF**.
7. Click **Sign out** in the top bar when finished.

---

## 10. How to Monitor Logs

- **Team service log**:
  ```powershell
  Get-Content "$env:LOCALAPPDATA\ITR-Team\*\service.log" -Wait -Tail 30
  ```
- **Live health check** (tests both `http://127.0.0.1:8765/ready` and the public `trycloudflare.com` origin):
  ```powershell
  .\scripts\health-check.ps1
  ```
- **Current run state**:
  ```powershell
  Get-Content "$env:LOCALAPPDATA\ITR-Team\*\status.json"
  ```

Note: `team/web.py` disables `uvicorn` access logging (`access_log=False`) and `team/control.py` avoids logging visitor URLs or session tokens.

---

## 11. How to Monitor CPU, RAM, and GPU Utilization

Target hardware profile: **ASUS TUF Gaming F16, NVIDIA RTX 4050 (6 GB VRAM), Intel Core i5, 16 GB RAM**.

### GPU and VRAM monitoring

```powershell
nvidia-smi --query-gpu=timestamp,utilization.gpu,utilization.memory,memory.used,memory.total,temperature.gpu --format=csv -l 2
```

### Currently loaded model in private Ollama (`11439`)

```powershell
Invoke-RestMethod http://127.0.0.1:11439/api/ps | Select-Object -ExpandProperty models | Format-Table name, size_vram, context_length
```

### CPU and RAM monitoring

```powershell
Get-Process -Name python, ollama, cloudflared* -ErrorAction SilentlyContinue |
  Select-Object ProcessName, Id, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}}, CPU |
  Format-Table -AutoSize
```

### Concurrency behavior for 3–5 teammates

- On 6 GB VRAM + 16 GB RAM, `numind/nuextract3:Q4_K_M` (~3.7 GB VRAM) and `llama3.2:3b` (~2.0 GB VRAM) **cannot** safely run concurrently at high parallelism without VRAM spilling to system RAM or OOM.
- Therefore:
  - `api/routes.py` uses `_team_slot = asyncio.Semaphore(1)` so only one teammate graph invocation uses the LLM/GPU at a time; interrupts immediately release `_team_slot` while waiting for human input.
  - Private Ollama runs with `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_MAX_QUEUE=5`.
  - `team/access.py` prevents any single teammate from queuing multiple simultaneous actions (`429 Your previous step is still running. Wait for it to finish.`).
  - Read-only requests (`/progress`, `/results`, `/download/{artifact}`) do not acquire `_team_slot` and stay responsive while another teammate's inference runs.

---

## 12. How to Stop Remote Access

To stop the Cloudflare Tunnel, FastAPI server, and private Ollama instance cleanly:

```powershell
.\scripts\stop-team-testing.ps1
```

What shutdown does:
- Signals the run's `stop` file so `team/control.py` tears down the tunnel, Uvicorn server, unloads Ollama models (`keep_alive: 0`), and stops the private `11439` `ollama serve` process.
- Deletes `access.txt` so access codes are purged.
- Preserves uploaded/output test artifacts and `sessions.db` under `%LOCALAPPDATA%\ITR-Team\`.
- Leaves any unrelated processes (including your normal desktop Ollama on port `11434`) untouched.

Verify ports `8765` and `11439` are closed:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8765,11439,11434 -ErrorAction SilentlyContinue |
  Format-Table LocalAddress, LocalPort, OwningProcess
```

---

## 13. Common Errors and Troubleshooting

| Symptom / Error | Cause | Fix |
|---|---|---|
| `cloudflared exited during startup` / `x509: certificate signed by unknown authority` | A local proxy env var (`HTTP_PROXY`/`HTTPS_PROXY` on `127.0.0.1`) + `SSL_CERT_FILE` overrides Windows root CAs for `cloudflared` | `team/control.py` automatically strips loopback proxy + `SSL_CERT_FILE` overrides when launching `cloudflared`. If behind a corporate proxy, verify `api.trycloudflare.com:443` and UDP/TCP port `7844` are reachable. |
| `An existing cloudflared config may override Quick Tunnel` | `~/.cloudflared/config.yml` or `config.yaml` exists | Rename or move `~/.cloudflared/config.yml` before running `start-team-testing.ps1`. |
| `Port 8765 already in use` or `Port 11439 already in use` | Another service or stale process holds the port | Run `.\scripts\stop-team-testing.ps1` or pass `-Port 8766 -ModelPort 11440`. |
| `Download missing models with ollama pull` | `llama3.2:3b` or `numind/nuextract3:Q4_K_M` is not pulled | Run `ollama pull llama3.2:3b` and `ollama pull numind/nuextract3:Q4_K_M`. |
| `Build the frontend and generate the test pack first` | `frontend/dist` or `output/pdf/ITR-high-value-tests.zip` missing | Run `npm.cmd --prefix frontend run build` and `.\.venv\Scripts\python.exe scripts/make_stress_documents.py`. |
| Browser shows `Error 1033` (`Cloudflare Tunnel error`) | Tunnel stopped, deadline expired (`-Minutes`), or laptop slept | Check `.\scripts\health-check.ps1`, disable AC sleep on the laptop, and restart with `.\scripts\start-team-testing.ps1`. |
| `400 Team testing accepts only the supplied synthetic PDFs` | Uploaded PDF is not in the SHA-256 allowlist | Use the bundled UI sample buttons or PDFs inside `/team/samples.zip`. |
| `429 Your previous step is still running` | User clicked twice while their own graph turn is running/queued | Wait for the active step to finish before submitting again. |
| `401 Sign in again at the home page` | Session expired, signed out, or another browser signed in with the same code | Re-open `/` and sign in with your unique access code. |

---

## 14. Security Considerations

1. **Access control & isolation**:
   - All `/api/*`, `/processing/{id}`, `/results/{id}`, and `/team/samples.zip` endpoints require a valid session cookie (`__Host-itr` over HTTPS, `HttpOnly`, `SameSite=Strict`, `Secure`).
   - Every session ID is bound to the creator's `slot` (`access.owners[session_id]`). Cross-user access returns `404 Unknown session.`.
   - `POST` requests require matching `Origin`, valid `Content-Length` (rejecting chunked transfer encoding), and strict size caps (`1 MiB` for `/api/sessions/start`, `16 KiB` for all other POSTs).
   - Rate limits (`team/access.py`): 30 logins/min globally; 150 requests/min, 20 POST actions/min, and 8 uploads/hour per slot.
   - Swagger/OpenAPI (`/docs`, `/redoc`, `/openapi.json`) and SSE (`/api/sessions/{id}/events`) are disabled in team mode.
   - Security headers applied to all responses: `Cache-Control: private, no-store`, `Cloudflare-CDN-Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `X-Robots-Tag: noindex, nofollow`, and strict `Content-Security-Policy`.
2. **Data & credential safety**:
   - Team uploads accept only the 17 SHA-256-verified synthetic PDFs (8 bundled samples + 9 high-value test PDFs).
   - `.env` is ignored in `APP_MODE=team`; `GROQ_API_KEY` and `GOOGLE_API_KEY` are cleared.
3. **Important host exposure note (pre-existing desktop Ollama on port `11434`)**:
   - Inspection of this laptop found your pre-existing desktop Ollama process listening on all interfaces (`::` on port `11434`) and two enabled Windows Firewall inbound `Allow` rules for `ollama.exe` on the `Public` profile.
   - The team-testing setup does **not** use or modify port `11434` (it runs its own private Ollama strictly on `127.0.0.1:11439`).
   - If you do not need LAN/external access to your desktop Ollama on `11434`, inspect and restrict it with an elevated PowerShell prompt:
     ```powershell
     Get-NetTCPConnection -State Listen -LocalPort 11434 | Format-Table LocalAddress, LocalPort, OwningProcess
     Get-NetFirewallRule -Direction Inbound -Enabled True | Where-Object DisplayName -Match 'Ollama' | Format-Table Name, DisplayName, Profile, Action
     # Optional: disable the Public inbound allow rules and bind desktop Ollama to 127.0.0.1:11434
     # Disable-NetFirewallRule -DisplayName "ollama.exe"
     # [Environment]::SetEnvironmentVariable("OLLAMA_HOST", "127.0.0.1:11434", "User")
     ```

---

## 15. Known Limitations

- **Ephemeral URL and in-memory auth state**: Restarting `start-team-testing.ps1` generates a new `*.trycloudflare.com` URL and new access codes. While SQLite checkpoints (`sessions.db`) persist on disk, in-memory `Access.sessions` and `Access.owners` reset on server restart.
- **Sequential LLM execution**: Teammates share one RTX 4050 GPU (`_team_slot = Semaphore(1)`). Under 3–5 concurrent users, requests queue cleanly rather than crashing VRAM, at the cost of waiting ~10–45 seconds per active inference turn.
- **Quick Tunnel SLA**: `trycloudflare.com` tunnels have no uptime SLA and are intended strictly for temporary testing.
- **Synthetic PDFs only**: Teammates cannot upload arbitrary external PDFs in `team` mode; use `APP_MODE=live` locally for custom documents.

---

## 16. Modified and Added Files

| File | Change | Reason |
|---|---|---|
| `team/__init__.py`, `team/access.py`, `team/login.html`, `team/web.py`, `team/control.py` | Added | Isolated team ASGI server, access-code login/logout, session ownership, rate/size/host/origin/CSP controls, synthetic PDF allowlist, private `127.0.0.1:11439` Ollama + `cloudflared` lifecycle manager (including IDE proxy/TLS sanitization and startup error logging) |
| `scripts/start-team-testing.ps1`, `scripts/stop-team-testing.ps1`, `scripts/health-check.ps1` | Added | One-command startup, health inspection, and graceful shutdown automation |
| `config.py` | Modified | Added `APP_MODE="team"`, `TEAM_OLLAMA_PORT`, `OLLAMA_ORIGIN`, and skipped `.env` loading when `APP_MODE == "team"` |
| `agents/models.py`, `ocr/nuextract_client.py` | Modified | Routed `team` mode models (`local_interview`, `profile_reader`, `activity_reader`) to `OLLAMA_ORIGIN` with `trust_env=False` and `keep_alive="5m"` |
| `api/routes.py` | Modified | Added `_team_slot = asyncio.Semaphore(1)` to serialize GPU/LLM work across concurrent team users without blocking read endpoints or interrupts |
| `graph/nodes/_discovery.py`, `n07_build_deduction_profile.py`, `n10_optimize.py`, `n14_generate_outputs.py`, `business/nb01_classify_business.py` | Modified | Enabled local Ollama fallbacks/paths and computed explanations in `team` mode so no Groq/Gemini calls are needed |
| `frontend/src/api/client.ts`, `hooks/useSessionEvents.ts`, `pages/ProcessingPage.tsx`, `components/layout/Navbar.tsx`, `components/layout/SystemStatus.tsx` | Modified | Added `teamMode` detection via `<meta name="itr-team" content="poll">`, switched progress updates to HTTP `/progress` polling, added Sign out button, `/team/samples.zip` banner, and busy/queue messaging |
| `tests/test_team.py` | Added | Automated test suite verifying auth, cookies, host/origin/size limits, restricted routes, synthetic upload allowlist, cross-user isolation, queue/busy handling, and full team workflow |
| `docs/TEAM_TESTING_GUIDE.md` | Added | Complete operator and teammate guide |
