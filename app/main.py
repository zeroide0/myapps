"""FastAPI entrypoint for SIMBA-GURAME web application."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.auth import LoginRequiredError, get_current_user
from app.config import settings
from app.routers import auth, dashboard, kolam, monitoring, pakan, panen, siklus, tengkulak

APP_DIR = Path(__file__).resolve().parent

app = FastAPI(title=settings.app_name)
app.state.features = {"monitoring": True, "panen": True}
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")


@app.exception_handler(LoginRequiredError)
async def _login_redirect(_request: Request, _exc: LoginRequiredError):
    return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)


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
