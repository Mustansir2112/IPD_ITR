"""Per-run capabilities and a small, bounded HTTP surface."""
from collections import defaultdict, deque
from hashlib import sha256
from pathlib import Path
import secrets
import time
from urllib.parse import parse_qs

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse

LOGIN = Path(__file__).with_name("login.html").read_text(encoding="utf-8")
HEADERS = {
    "Cache-Control": "private, no-store",
    "Cloudflare-CDN-Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "X-Robots-Tag": "noindex, nofollow",
    "Content-Security-Policy": ("default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                                "object-src 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'; "
                                "img-src 'self' data: blob:"),
}


def denied(status, detail):
    return JSONResponse({"detail": detail}, status_code=status)


class Access:
    def __init__(self, origin, codes):
        self.origin = origin
        self.codes = {sha256(code.encode()).digest(): slot for slot, code in enumerate(codes)}
        self.sessions = {}
        self.owners = {}
        self.busy = set()
        self.windows = defaultdict(deque)

    def allow(self, key, maximum, period=60):
        now = time.monotonic()
        window = self.windows[key]
        while window and now - window[0] >= period:
            window.popleft()
        if len(window) >= maximum:
            return False
        window.append(now)
        return True


class Gate(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await self.check(request, call_next)
        response.headers.update(HEADERS)
        return response

    async def check(self, request, call_next):
        state = request.app.state
        auth = state.access
        path = request.url.path
        host = request.headers.get("host", "")
        if path == "/ready" and host == state.local_host and request.method == "GET":
            return await call_next(request)
        if not auth.origin or host != auth.origin.split("://")[1]:
            return denied(400, "Unknown host.")
        if request.method not in ("GET", "POST"):
            return denied(405, "Unsupported request.")
        secure = auth.origin.startswith("https://")
        cookie = "__Host-itr" if secure else "itr-loopback"
        ticket = request.cookies.get(cookie)
        slot = auth.sessions.get(ticket)
        if request.method == "POST":
            if request.headers.get("origin") != auth.origin:
                return denied(403, "Use this site's form.")
            # No streaming uploads. Reject oversized bodies before multipart parsing.
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 9 or "transfer-encoding" in request.headers:
                return denied(411, "A known request length is required.")
            limit = 1024 * 1024 if path == "/api/sessions/start" else 16384
            if int(size) > limit:
                return denied(413, "Use the supplied synthetic samples only.")
        if path == "/team/login" and request.method == "POST":
            if not auth.allow("login", 30):
                return denied(429, "Too many sign-in attempts. Wait one minute.")
            values = parse_qs((await request.body()).decode("utf-8", "replace"))
            digest = sha256(values.get("code", [""])[0].strip().encode()).digest()
            owner = auth.codes.get(digest)
            if owner is None:
                return HTMLResponse(LOGIN.replace("<!--error-->", "<p role='alert'>Invalid access code.</p>"), 401)
            # One active browser per slot. The same code can reconnect to its own work.
            auth.sessions = {key: user for key, user in auth.sessions.items() if user != owner}
            token = secrets.token_urlsafe(32)
            auth.sessions[token] = owner
            response = RedirectResponse("/", status_code=303)
            response.set_cookie(cookie, token, httponly=True, secure=secure, samesite="strict", path="/")
            return response
        if slot is None:
            if request.method == "GET" and path == "/":
                return HTMLResponse(LOGIN)
            return denied(401, "Sign in again at the home page.")
        if path == "/team/logout" and request.method == "POST":
            auth.sessions.pop(ticket, None)
            response = RedirectResponse("/", status_code=303)
            response.delete_cookie(cookie, secure=secure, httponly=True, samesite="strict")
            return response
        if not auth.allow(("requests", slot), 150):
            return denied(429, "Slow down and retry in a minute.")
        request.state.slot = slot
        if request.method == "POST":
            from api.routes import _running_tasks
            if slot in auth.busy or any(auth.owners.get(sid) == slot for sid in _running_tasks):
                return denied(429, "Your previous step is still running. Wait for it to finish.")
            if not auth.allow(("actions", slot), 20):
                return denied(429, "Too many changes. Retry in one minute.")
            if path == "/api/sessions/start" and not auth.allow(("uploads", slot), 8, 3600):
                return denied(429, "Eight upload attempts per hour. Please try later.")
            auth.busy.add(slot)
            try:
                return await call_next(request)
            finally:
                auth.busy.discard(slot)
        return await call_next(request)
