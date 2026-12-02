"""Authentication, password verification (bcrypt), and signed session cookie helpers."""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import time
from typing import Any

import bcrypt
from fastapi import Depends, HTTPException, Request, status

from app.config import settings
from app.database.connection import fetch_one

SESSION_COOKIE_NAME = "simba_session"
SESSION_MAX_AGE_SEC = 60 * 60 * 12  # 12 hours


class LoginRequiredError(Exception):
    """Raised by require_user when visitor lacks an authenticated session."""


@dataclass(frozen=True)
class SessionUser:
    id_pengguna: int
    nama_lengkap: str
    email: str
    peran: str  # 'Operator' or 'Admin'

    @property
    def is_admin(self) -> bool:
        return self.peran == "Admin"


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _sign_payload(payload_b64: str) -> str:
    sig = hmac.new(
        settings.secret_key.encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig}"


def create_session_token(user: SessionUser) -> str:
    body = {
        "uid": user.id_pengguna,
        "nama": user.nama_lengkap,
        "email": user.email,
        "peran": user.peran,
        "exp": int(time.time()) + SESSION_MAX_AGE_SEC,
    }
    raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return _sign_payload(b64)


def decode_session_token(token: str | None) -> SessionUser | None:
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig = token.rsplit(".", 1)
        expected = hmac.new(
            settings.secret_key.encode("utf-8"),
            payload_b64.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload_b64.encode("ascii")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return SessionUser(
            id_pengguna=int(data["uid"]),
            nama_lengkap=str(data["nama"]),
            email=str(data["email"]),
            peran=str(data["peran"]),
        )
    except Exception:
        return None


def authenticate_user(email: str, password: str) -> SessionUser | None:
    row = fetch_one(
        "SELECT id_pengguna, nama_lengkap, email, password_hash, peran, status_aktif "
        "FROM pengguna WHERE LOWER(email) = LOWER(%s) LIMIT 1",
        (email.strip(),),
    )
    if not row or not int(row["status_aktif"]):
        return None
    if not verify_password(password, str(row["password_hash"])):
        return None
    return SessionUser(
        id_pengguna=int(row["id_pengguna"]),
        nama_lengkap=str(row["nama_lengkap"]),
        email=str(row["email"]),
        peran=str(row["peran"]),
    )


def get_current_user(request: Request) -> SessionUser | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return decode_session_token(token)


def require_user(user: SessionUser | None = Depends(get_current_user)) -> SessionUser:
    if user is None:
        raise LoginRequiredError()
    return user


def require_admin(user: SessionUser = Depends(require_user)) -> SessionUser:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak: menu ini khusus Pemilik / Admin (A-02).",
        )
    return user
