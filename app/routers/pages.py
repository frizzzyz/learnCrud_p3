"""Halaman HTML server-rendered."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..config import APP_NAME, CSRF_COOKIE, SESSION_COOKIE, SESSION_TTL
from ..db import commit_or_conflict, get_db
from ..deps import current_user
from ..models import Category, Item, Loan, LoanDetail, LoanStatus, Role, User
from ..templates import render
from .. import ratelimit, security, services

router = APIRouter()

# Dua hash berat sekaligus sudah memakan hampir 800 MiB. Batasi agar endpoint
# publik tidak bisa menghabiskan memori server.
_hash_slots = asyncio.Semaphore(2)


async def _hash_password(password: str) -> str:
    async with _hash_slots:
        return await asyncio.to_thread(security.hash_password, password)


async def _verify_password(password: str, stored: str) -> bool:
    async with _hash_slots:
        return await asyncio.to_thread(security.verify_password, password, stored)


async def _verify_dummy(password: str) -> bool:
    async with _hash_slots:
        return await asyncio.to_thread(security.verify_dummy, password)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _ctx(request: Request, **extra):
    user = getattr(request.state, "user", None)
    return {
        "app_name": APP_NAME,
        "user": user,
        "csrf": getattr(request.state, "csrf", ""),
        **extra,
    }


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    if security.read_session(request.cookies.get(SESSION_COOKIE)):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(render("register.html", {"app_name": APP_NAME,
                                                 "csrf": request.state.csrf}))


@router.post("/register")
async def register_submit(request: Request, name: str = Form(...),
                          email: str = Form(...), password: str = Form(...),
                          csrf: str = Form(...), db: Session = Depends(get_db)):
    from fastapi import HTTPException
    from ..middleware import csrf_ok
    from ..schemas import RegisterIn

    if not csrf_ok(request, csrf):
        return HTMLResponse(render("register.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf, "name": name,
            "email": email, "error": "Token kedaluwarsa, muat ulang."}),
            status_code=403)
    if not ratelimit.register_limiter.allow(f"register:{_client_ip(request)}"):
        return HTMLResponse(render("register.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf, "name": name,
            "email": email,
            "error": "Terlalu banyak pendaftaran dari alamat ini. Coba lagi nanti."}),
            status_code=429, headers={"Retry-After": "300"})
    try:
        data = RegisterIn(name=name, email=email, password=password)
    except ValueError:
        return HTMLResponse(render("register.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf, "name": name,
            "email": email,
            "error": "Isi nama, email valid, dan kata sandi minimal 8 karakter."}),
            status_code=400)
    try:
        password_hash = await _hash_password(data.password)
        user = services.register(db, data.name, str(data.email), data.password,
                                 password_hash=password_hash)
        commit_or_conflict(db)
    except HTTPException as exc:
        db.rollback()
        return HTMLResponse(render("register.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf, "name": name,
            "email": email, "error": str(exc.detail)}), status_code=exc.status_code)
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(SESSION_COOKIE, security.make_session(user.id, Role.member.value),
                        max_age=SESSION_TTL, httponly=True, samesite="strict",
                        secure=_secure(request), path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if security.read_session(request.cookies.get(SESSION_COOKIE)):
        return RedirectResponse("/", status_code=303)
    token = request.state.csrf
    return HTMLResponse(render("login.html", {"app_name": APP_NAME, "csrf": token}))


def _secure(request: Request) -> bool:
    import os
    if os.environ.get("FORCE_HTTPS", "").lower() in ("1", "true", "yes"):
        return True
    return request.url.scheme == "https"


@router.post("/login")
async def login_submit(request: Request, email: str = Form(...), password: str = Form(...),
                       csrf: str = Form(...), db: Session = Depends(get_db)):
    from ..middleware import csrf_ok
    if not csrf_ok(request, csrf):
        return HTMLResponse(render("login.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf,
            "error": "Token kedaluwarsa, muat ulang."}), status_code=403)

    email = email.strip().lower()
    keys = [f"login:ip:{_client_ip(request)}", f"login:email:{email}"]
    if any(ratelimit.login_limiter.blocked(key) for key in keys):
        return HTMLResponse(render("login.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf,
            "error": "Terlalu banyak percobaan. Coba lagi beberapa menit."}),
            status_code=429, headers={"Retry-After": "300"})

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        await _verify_dummy(password)
        valid = False
    else:
        valid = await _verify_password(password, user.password_hash) and user.is_active
    if not valid:
        for key in keys:
            ratelimit.login_limiter.record(key)
        return HTMLResponse(render("login.html", {
            "app_name": APP_NAME, "csrf": request.state.csrf,
            "error": "Email atau kata sandi salah."}), status_code=401)

    response = RedirectResponse("/", status_code=303)
    role_value = user.role.value if hasattr(user.role, "value") else user.role
    response.set_cookie(SESSION_COOKIE, security.make_session(user.id, role_value),
                        max_age=SESSION_TTL, httponly=True, samesite="strict",
                        secure=_secure(request), path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@router.post("/logout")
async def logout(request: Request, csrf: str = Form(...)):
    from ..middleware import csrf_ok
    from fastapi import HTTPException
    if not csrf_ok(request, csrf):
        raise HTTPException(403, "Token CSRF tidak valid.")
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    is_admin = user.role == Role.admin
    base = select(Loan) if is_admin else select(Loan).where(Loan.user_id == user.id)
    counts = {s.value: 0 for s in LoanStatus}
    for status in db.execute(base.with_only_columns(Loan.status)).scalars().all():
        counts[status] = counts.get(status, 0) + 1
    total_items = db.execute(select(func.count()).select_from(Item)
                             .where(Item.deleted_at.is_(None))).scalar() or 0
    active = counts.get("approved", 0) + counts.get("borrowed", 0)
    recent = db.execute(base.options(selectinload(Loan.user))
                        .order_by(Loan.created_at.desc()).limit(8)
                        ).scalars().all()
    return HTMLResponse(render("dashboard.html", _ctx(
        request, is_admin=is_admin, counts=counts, active=active,
        total_items=total_items, recent=recent,
        pending=counts.get("pending", 0), active_page="home")))


@router.get("/barang", response_class=HTMLResponse)
async def items_page(request: Request, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    items = db.execute(select(Item).options(selectinload(Item.category))
                       .where(Item.deleted_at.is_(None))
                       .order_by(Item.name)).scalars().all()
    held = services.borrowed_quantities(db, [i.id for i in items])
    rows = [{"item": i, "available": services.available_stock(i, held.get(i.id, 0)),
             "held": held.get(i.id, 0)} for i in items]
    categories = db.execute(select(Category).order_by(Category.name)).scalars().all()
    return HTMLResponse(render("items.html", _ctx(
        request, rows=rows, categories=categories, active_page="items",
        is_admin=user.role == Role.admin)))


@router.get("/kategori", response_class=HTMLResponse)
async def categories_page(request: Request, user: User = Depends(current_user),
                          db: Session = Depends(get_db)):
    from fastapi import HTTPException
    if user.role != Role.admin:
        raise HTTPException(403, "Hanya admin.")
    categories = db.execute(select(Category).order_by(Category.name)).scalars().all()
    return HTMLResponse(render("categories.html", _ctx(
        request, categories=categories, active_page="categories", is_admin=True)))


@router.get("/peminjaman", response_class=HTMLResponse)
async def loans_page(request: Request, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    stmt = select(Loan).options(selectinload(Loan.user)).order_by(Loan.created_at.desc())
    if user.role != Role.admin:
        stmt = stmt.where(Loan.user_id == user.id)
    status_filter = request.query_params.get("status")
    if status_filter in {s.value for s in LoanStatus}:
        stmt = stmt.where(Loan.status == status_filter)
    loans = db.execute(stmt).scalars().all()
    items = db.execute(select(Item).where(Item.deleted_at.is_(None))
                       .order_by(Item.name)).scalars().all()
    items_data = [{"id": i.id, "name": i.name, "stock_total": i.stock_total}
                  for i in items]
    return HTMLResponse(render("loans.html", _ctx(
        request, loans=loans, status_filter=status_filter or "",
        active_page="loans", is_admin=user.role == Role.admin,
        statuses=[s.value for s in LoanStatus], items_data=items_data)))


@router.get("/peminjaman/{loan_id}", response_class=HTMLResponse)
async def loan_detail(loan_id: int, request: Request, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    from fastapi import HTTPException
    loan = db.execute(
        select(Loan).options(
            selectinload(Loan.user),
            selectinload(Loan.details).selectinload(LoanDetail.item),
        ).where(Loan.id == loan_id)
    ).scalar_one_or_none()
    if not loan or (user.role != Role.admin and loan.user_id != user.id):
        raise HTTPException(404, "Tidak ditemukan.")
    held = services.borrowed_quantities(db, [d.item_id for d in loan.details])
    return HTMLResponse(render("loan_detail.html", _ctx(
        request, loan=loan, held=held, active_page="loans",
        is_admin=user.role == Role.admin)))


@router.get("/pengguna", response_class=HTMLResponse)
async def users_page(request: Request, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    from fastapi import HTTPException
    if user.role != Role.admin:
        raise HTTPException(403, "Hanya admin.")
    users = db.execute(select(User).order_by(User.name)).scalars().all()
    return HTMLResponse(render("users.html", _ctx(
        request, users=users, active_page="users", is_admin=True,
        roles=[r.value for r in Role])))
