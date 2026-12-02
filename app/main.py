"""FastAPI entrypoint for SIMBA-GURAME web application."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth import LoginRequiredError, get_current_user
from app.config import settings
from app.routers import auth, dashboard, kolam, laporan, monitoring, pakan, panen, pengguna, siklus, tengkulak

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

app = FastAPI(title=settings.app_name)
app.state.features = {"monitoring": True, "panen": True}
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


@app.exception_handler(LoginRequiredError)
async def _login_redirect(_request: Request, _exc: LoginRequiredError):
    return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)


@app.exception_handler(StarletteHTTPException)
async def _http_error_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == status.HTTP_403_FORBIDDEN:
        user = get_current_user(request)
        return templates.TemplateResponse(
            request,
            "403.html",
            {"user": user, "active_nav": "", "detail": str(exc.detail)},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return HTMLResponse(f"<h3>Error {exc.status_code}</h3><p>{exc.detail}</p>", status_code=exc.status_code)


@app.get("/")
def root(request: Request):
    user = get_current_user(request)
    return RedirectResponse("/dashboard" if user else "/login", status_code=status.HTTP_303_SEE_OTHER)


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(kolam.router)
app.include_router(siklus.router)
app.include_router(pakan.router)
app.include_router(monitoring.router)
app.include_router(tengkulak.router)
app.include_router(panen.router)
app.include_router(pengguna.router)
app.include_router(laporan.router)
