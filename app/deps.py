"""Dependency FastAPI: sesi pengguna dan penjagaan peran."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .db import get_db
from .models import Role, User
from .security import read_session


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    data = read_session(request.cookies.get("inv_session"))
    if not data:
        raise HTTPException(401, "Silakan login.")
    user_id, _role, issued_ms = data
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Sesi tidak valid.")
    changed = user.password_changed_at
    if changed is not None and issued_ms < int(changed.timestamp() * 1000):
        raise HTTPException(401, "Sesi tidak valid.")
    request.state.user = user
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != Role.admin:
        raise HTTPException(403, "Hanya admin.")
    return user
