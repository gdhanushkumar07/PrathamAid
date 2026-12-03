from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import User, UserSession

SESSION_COOKIE_NAME = "prathamaid_session"
SESSION_TTL_HOURS = 12
SESSION_REMEMBER_DAYS = 7


@dataclass
class AuthenticatedUser:
    id: str
    username: str
    email: str
    display_name: str
    department: str
    role: str


def hash_password(password: str, salt: str | None = None) -> str:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${s}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, expected_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except ValueError:
        return False


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_user_session(db: Session, user: User, remember_me: bool = False) -> tuple[str, datetime]:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + (timedelta(days=SESSION_REMEMBER_DAYS) if remember_me else timedelta(hours=SESSION_TTL_HOURS))
    sess = UserSession(
        token_hash=hash_session_token(raw_token),
        user_id=user.id,
        started_at=now,
        expires_at=expires_at,
    )
    db.add(sess)
    db.commit()
    return raw_token, expires_at


def _extract_token(
    cookie_token: str | None,
    authorization: str | None,
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return cookie_token


def get_current_user(
    db: Session = Depends(get_db),
    prathamaid_session: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> AuthenticatedUser:
    raw_token = _extract_token(prathamaid_session, authorization)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHENTICATED", "message": "Authentication required."},
        )

    token_h = hash_session_token(raw_token)
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == token_h))
    if not sess or sess.ended_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_INVALID", "message": "Session is invalid or signed out."},
        )

    now = datetime.now(timezone.utc)
    exp = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=timezone.utc)
    if exp <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_EXPIRED", "message": "Session expired. Please sign in again."},
        )

    user = sess.user
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "USER_INACTIVE", "message": "User account is disabled."},
        )

    return AuthenticatedUser(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        department=user.department,
        role=user.role.name,
    )


def require_roles(*allowed_roles: str):
    def _dep(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN",
                    "message": f"Role '{user.role}' is not authorized for this operation.",
                },
            )
        return user

    return _dep
