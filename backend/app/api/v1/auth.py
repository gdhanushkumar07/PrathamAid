from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import (
    SESSION_COOKIE_NAME,
    AuthenticatedUser,
    create_user_session,
    get_current_user,
    hash_session_token,
    require_roles,
    verify_password,
)
from app.db.database import get_db
from app.db.models import User, UserSession
from app.services.audit import record_audit_event

auth_router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, description="Email or username")
    password: str = Field(..., min_length=1)
    remember_me: bool = False


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    display_name: str
    department: str
    role: str
    is_active: bool = True


class LoginResponse(BaseModel):
    user: UserOut
    token: str
    expires_at: datetime


@auth_router.post("/login", response_model=LoginResponse)
def login(req: LoginRequest, response: Response, db: Session = Depends(get_db)):
    ident = req.identifier.strip().lower()
    user = db.scalar(
        select(User).where(or_(User.email == ident, User.username == ident))
    )
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email/username or password."},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCOUNT_DISABLED", "message": "This account has been deactivated."},
        )

    raw_token, expires_at = create_user_session(db, user, remember_me=req.remember_me)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        expires=expires_at,
        path="/",
    )

    record_audit_event(
        db,
        actor_name=user.display_name,
        actor_role=user.role.name,
        event_type="user_login",
        entity_type="user",
        entity_id=user.id,
        payload={"username": user.username, "role": user.role.name},
    )
    db.commit()

    return LoginResponse(
        user=UserOut(
            id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            department=user.department,
            role=user.role.name,
            is_active=user.is_active,
        ),
        token=raw_token,
        expires_at=expires_at,
    )


@auth_router.post("/logout")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    prathamaid_session: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
):
    raw_token = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    elif prathamaid_session:
        raw_token = prathamaid_session

    if raw_token:
        sess = db.scalar(select(UserSession).where(UserSession.token_hash == hash_session_token(raw_token)))
        if sess and sess.ended_at is None:
            sess.ended_at = datetime.now(timezone.utc)
            db.commit()

    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"status": "signed_out"}


@auth_router.get("/me", response_model=UserOut)
def me(user: AuthenticatedUser = Depends(get_current_user)):
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        department=user.department,
        role=user.role,
    )


@auth_router.get("/users")
def list_users(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User)).all()
    return {
        "items": [
            UserOut(
                id=u.id,
                username=u.username,
                email=u.email,
                display_name=u.display_name,
                department=u.department,
                role=u.role.name,
                is_active=u.is_active,
            )
            for u in users
        ]
    }


@auth_router.post("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: str,
    admin_user: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail={"code": "USER_NOT_FOUND", "message": "User not found"})
    if target.id == admin_user.id:
        raise HTTPException(status_code=400, detail={"code": "SELF_DISABLE", "message": "Cannot disable your own active admin account."})
    target.is_active = not target.is_active
    record_audit_event(
        db,
        actor_name=admin_user.display_name,
        actor_role=admin_user.role,
        event_type="user_status_changed",
        entity_type="user",
        entity_id=target.id,
        payload={"target_username": target.username, "is_active": target.is_active},
    )
    db.commit()
    return {"id": target.id, "is_active": target.is_active}
