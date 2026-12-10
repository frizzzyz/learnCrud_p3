"""API JSON. Semua mutasi butuh header X-CSRF-Token dan sesi."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import commit_or_conflict, get_db
from ..deps import current_user, require_admin
from ..models import Category, Item, Loan, LoanDetail, Role, User
from ..schemas import (
    CategoryIn,
    DecisionIn,
    ItemIn,
    LoanIn,
    ReturnIn,
    UserIn,
)
from .. import services

router = APIRouter(prefix="/api")


# ------------------------------------------------------------- categories
@router.get("/categories")
async def list_categories(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.execute(select(Category).order_by(Category.name)).scalars().all()
    return [{"id": c.id, "name": c.name, "description": c.description} for c in rows]


@router.post("/categories", status_code=201)
async def add_category(body: CategoryIn, db: Session = Depends(get_db),
                       user: User = Depends(require_admin)):
    c = services.create_category(db, body.name, body.description, user.id)
    commit_or_conflict(db)
    return {"id": c.id}


@router.put("/categories/{category_id}")
async def edit_category(category_id: int, body: CategoryIn,
                        db: Session = Depends(get_db),
                        user: User = Depends(require_admin)):
    c = db.get(Category, category_id)
    if not c:
        raise HTTPException(404, "Tidak ditemukan.")
    services.update_category(db, c, body.name, body.description, user.id)
    commit_or_conflict(db)
    return {"ok": True}


@router.delete("/categories/{category_id}")
async def remove_category(category_id: int, db: Session = Depends(get_db),
                          user: User = Depends(require_admin)):
    c = db.get(Category, category_id)
    if not c:
        raise HTTPException(404, "Tidak ditemukan.")
    services.delete_category(db, c, user.id)
    commit_or_conflict(db)
    return {"ok": True}


# ------------------------------------------------------------------ items
@router.get("/items")
async def list_items(db: Session = Depends(get_db), _: User = Depends(current_user)):
    items = db.execute(select(Item).options(selectinload(Item.category))
                       .where(Item.deleted_at.is_(None))
                       .order_by(Item.name)).scalars().all()
    held = services.borrowed_quantities(db, [i.id for i in items])
    return [{
        "id": i.id, "name": i.name, "code": i.code,
        "category_id": i.category_id, "category": i.category.name,
        "stock_total": i.stock_total, "available": services.available_stock(i, held.get(i.id, 0)),
        "condition": i.condition,
    } for i in items]


@router.post("/items", status_code=201)
async def add_item(body: ItemIn, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    item = services.create_item(db, body, user.id)
    commit_or_conflict(db)
    return {"id": item.id}


@router.put("/items/{item_id}")
async def edit_item(item_id: int, body: ItemIn, db: Session = Depends(get_db),
                    user: User = Depends(require_admin)):
    item = db.get(Item, item_id)
    if not item or item.deleted_at:
        raise HTTPException(404, "Tidak ditemukan.")
    services.update_item(db, item, body, user.id)
    commit_or_conflict(db)
    return {"ok": True}


@router.delete("/items/{item_id}")
async def remove_item(item_id: int, db: Session = Depends(get_db),
                      user: User = Depends(require_admin)):
    item = db.get(Item, item_id)
    if not item or item.deleted_at:
        raise HTTPException(404, "Tidak ditemukan.")
    services.delete_item(db, item, user.id)
    commit_or_conflict(db)
    return {"ok": True}


# ------------------------------------------------------------------ users
@router.get("/users")
async def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.execute(select(User).order_by(User.name)).scalars().all()
    return [{"id": u.id, "name": u.name, "email": u.email,
             "role": u.role, "is_active": u.is_active} for u in rows]


@router.post("/users", status_code=201)
async def add_user(body: UserIn, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    u = services.create_user(db, body, user.id)
    commit_or_conflict(db)
    return {"id": u.id}


@router.put("/users/{user_id}")
async def edit_user(user_id: int, body: UserIn, db: Session = Depends(get_db),
                    user: User = Depends(require_admin)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "Tidak ditemukan.")
    services.update_user(db, target, body, user.id)
    commit_or_conflict(db)
    return {"ok": True}


@router.delete("/users/{user_id}")
async def remove_user(user_id: int, db: Session = Depends(get_db),
                      user: User = Depends(require_admin)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "Tidak ditemukan.")
    services.delete_user(db, target, user.id)
    commit_or_conflict(db)
    return {"ok": True}


# ------------------------------------------------------------------ loans
@router.post("/loans", status_code=201)
async def create_loan(body: LoanIn, db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    loan = services.create_loan(db, user.id, body)
    commit_or_conflict(db)
    return {"id": loan.id}


@router.get("/loans")
async def list_loans(db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(Loan).options(selectinload(Loan.user)).order_by(Loan.created_at.desc())
    if user.role != Role.admin:
        stmt = stmt.where(Loan.user_id == user.id)
    rows = db.execute(stmt).scalars().all()
    return [{"id": l.id, "status": l.status, "loan_date": l.loan_date,
             "return_date": l.return_date, "user_id": l.user_id,
             "user": l.user.name} for l in rows]


@router.get("/loans/{loan_id}")
async def get_loan(loan_id: int, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    loan = db.execute(
        select(Loan).options(
            selectinload(Loan.details).selectinload(LoanDetail.item),
        ).where(Loan.id == loan_id)
    ).scalar_one_or_none()
    if not loan or (user.role != Role.admin and loan.user_id != user.id):
        raise HTTPException(404, "Tidak ditemukan.")
    return {
        "id": loan.id, "status": loan.status, "note": loan.note,
        "loan_date": loan.loan_date, "return_date": loan.return_date,
        "details": [{"item_id": d.item_id, "item": d.item.name,
                     "quantity": d.quantity,
                     "return_condition": d.return_condition} for d in loan.details],
    }


def _loan_for_action(db: Session, loan_id: int) -> Loan:
    loan = db.execute(
        select(Loan).options(
            selectinload(Loan.details).selectinload(LoanDetail.item),
        ).where(Loan.id == loan_id)
    ).scalar_one_or_none()
    if not loan:
        raise HTTPException(404, "Tidak ditemukan.")
    return loan


@router.post("/loans/{loan_id}/decision")
async def decide(loan_id: int, body: DecisionIn, db: Session = Depends(get_db),
                 admin: User = Depends(require_admin)):
    loan = _loan_for_action(db, loan_id)
    services.decide_loan(db, loan, admin.id, body.approve, body.note)
    commit_or_conflict(db)
    return {"status": loan.status}


@router.post("/loans/{loan_id}/handover")
async def handover(loan_id: int, db: Session = Depends(get_db),
                   admin: User = Depends(require_admin)):
    loan = _loan_for_action(db, loan_id)
    services.handover_loan(db, loan, admin.id)
    commit_or_conflict(db)
    return {"status": loan.status}


@router.post("/loans/{loan_id}/return")
async def give_back(loan_id: int, body: ReturnIn, db: Session = Depends(get_db),
                    admin: User = Depends(require_admin)):
    loan = _loan_for_action(db, loan_id)
    conditions = {line.item_id: line.condition for line in body.lines}
    services.return_loan(db, loan, admin.id, conditions)
    commit_or_conflict(db)
    return {"status": loan.status}
