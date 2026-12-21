"""Mode local strict + jeton Bearer pour tout accès distant (tunnel) et /mcp. Rate limiting mémoire."""
from __future__ import annotations
import hmac, time
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from .config import get_settings

_hits: dict[str, deque] = defaultdict(deque)
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1"}
PROXY_HEADERS = ("x-forwarded-for", "cf-connecting-ip", "x-forwarded-host", "cf-ray", "tailscale-user-login")


def is_remote(request: Request) -> bool:
    host = (request.headers.get("host") or "").split(":")[0].lower()
    if any(h in request.headers for h in PROXY_HEADERS):
        return True
    return host not in LOCAL_HOSTS


def token_ok(request: Request) -> bool:
    expected = get_settings().api_token
    got = request.headers.get("authorization", "")
    if not expected or not got.lower().startswith("bearer "):
        return False
    return hmac.compare_digest(got[7:].strip(), expected)


class GuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        remote = is_remote(request)
        needs_token = remote or path.startswith("/mcp")
        if needs_token:
            if not get_settings().api_token:
                return JSONResponse({"detail": "Accès distant désactivé : définir LOCUS_API_TOKEN dans .env"}, status_code=403)
            if not token_ok(request):
                return JSONResponse({"detail": "Jeton Bearer invalide ou manquant"}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
            if remote and not (path.startswith("/mcp") or path.startswith("/api") or path in ("/openapi.json", "/docs")):
                return JSONResponse({"detail": "Seuls /mcp et /api sont exposés"}, status_code=403)
            ip = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")
            q, now = _hits[ip], time.time()
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= get_settings().rate_limit:
                return JSONResponse({"detail": "Trop de requêtes"}, status_code=429)
            q.append(now)
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        return resp
