import os

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import APP_NAME, BASE_DIR, CSRF_COOKIE
from .middleware import Guard
from .routers import api, pages
from .security import new_csrf_token
from .templates import render

app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Guard)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
app.include_router(pages.router)
app.include_router(api.router)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/"):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    if exc.status_code == 401:
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/login", status_code=303)
    return _error_page(request, exc.status_code, str(exc.detail))


def _error_page(request: Request, status: int, message: str):
    from fastapi.responses import HTMLResponse
    user = getattr(request.state, "user", None)
    body = render("error.html", {"app_name": APP_NAME, "user": user,
                                 "csrf": getattr(request.state, "csrf", ""),
                                 "status": status, "message": message})
    return HTMLResponse(body, status_code=status)


@app.middleware("http")
async def csrf_cookie(request: Request, call_next):
    # Set token untuk halaman yang belum punya, agar form bisa membacanya.
    request.state.csrf = request.cookies.get(CSRF_COOKIE, "") or new_csrf_token()
    response = await call_next(request)
    if not request.url.path.startswith("/static/") and CSRF_COOKIE not in request.cookies:
        secure = os.environ.get("FORCE_HTTPS", "").lower() in ("1", "true", "yes") \
            or request.url.scheme == "https"
        response.set_cookie(CSRF_COOKIE, request.state.csrf, httponly=True,
                            samesite="strict", secure=secure, path="/")
    return response


@app.get("/healthz")
async def healthz():
    return {"ok": True}
