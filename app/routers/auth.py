"""Authentication router (Login / Logout, UC-11 & UC-12)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SEC,
    authenticate_user,
    create_session_token,
    get_current_user,
)

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
router = APIRouter()


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    user = get_current_user(request)
    if user is not None:
        return RedirectResponse("/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(request, "login.html", {"error": None, "email_val": ""})


@router.post("/login", response_class=HTMLResponse)
def login_submit(request: Request, email: str = Form(""), password: str = Form("")):
    cleaned = email.strip()
    if not cleaned or not password:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Email dan kata sandi wajib diisi.", "email_val": cleaned},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    user = authenticate_user(cleaned, password)
    if user is None:
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "error": "Email tidak terdaftar atau kata sandi salah. Silakan periksa kembali.",
                "email_val": cleaned,
            },
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    resp = RedirectResponse("/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(user),
        httponly=True,
        samesite="lax",
        max_age=SESSION_MAX_AGE_SEC,
    )
    return resp


@router.post("/logout")
@router.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp
