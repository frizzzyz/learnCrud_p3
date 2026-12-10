"""Batas keamanan request: CSRF, header, dan penjagaan halaman."""
from __future__ import annotations

import hmac
import logging
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .config import CSRF_COOKIE
from .security import read_session

logger = logging.getLogger(__name__)

DEFAULT_PORTS = {"http": 80, "https": 443}
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; connect-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}

PUBLIC_PATHS = {"/login", "/register", "/healthz", "/favicon.ico"}


def csrf_ok(request: Request, sent: str) -> bool:
    cookie = request.cookies.get(CSRF_COOKIE, "")
    return bool(cookie) and hmac.compare_digest(sent or "", cookie)


def _port(url) -> int | None:
    return url.port or DEFAULT_PORTS.get(url.scheme)


def origin_ok(request: Request, origin: str) -> bool:
    """Origin harus sejalan dengan URL request.

    Proxy atau port-forward lokal kadang menulis Host sebagai localhost saat
    browser mengirim Origin 127.0.0.1 (atau sebaliknya). Untuk host loopback
    dengan port sama keduanya diterima; domain biasa harus sama persis.
    Browser di lingkungan tertentu (mis. panel pratinjau) mengirim Origin
    "null"; itu hanya diterima untuk host loopback. Lapisan CSRF token tetap
    wajib, jadi ini tidak membuka POST lintas situs.
    """
    target = request.url
    target_host = (target.hostname or "").lower()
    if origin == "null":
        return target_host in LOOPBACK_HOSTS
    parsed = urlparse(origin)
    if parsed.scheme not in DEFAULT_PORTS or not parsed.hostname:
        return False
    if _port(parsed) != _port(target):
        return False
    source_host = parsed.hostname.lower()
    if source_host == target_host:
        return True
    return source_host in LOOPBACK_HOSTS and target_host in LOOPBACK_HOSTS


class Guard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and not origin_ok(request, origin):
                logger.warning("Origin ditolak: %r, Host: %r",
                               origin, request.headers.get("host", ""))
                return JSONResponse({"detail": "Origin tidak dikenal."}, status_code=403)
            # API JSON harus membawa header; form HTML dicek di route lewat csrf_ok.
            if path.startswith("/api/") and not csrf_ok(
                request, request.headers.get("x-csrf-token", "")
            ):
                return JSONResponse({"detail": "Token CSRF tidak valid."}, status_code=403)

        public = path in PUBLIC_PATHS or path.startswith("/static/")
        if not public and not read_session(request.cookies.get("inv_session")):
            if path.startswith("/api/"):
                return JSONResponse({"detail": "Sesi tidak valid."}, status_code=401)
            return RedirectResponse("/login", status_code=303)

        response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if not path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
