"""Aturan bisnis inti. Semua perubahan stok dan status lewat sini."""
from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import security
from .db import flush_or_conflict
from .models import (
    AuditLog,
    Category,
    Item,
    ItemCondition,
    Loan,
    LoanDetail,
    LoanStatus,
    Role,
    User,
)
from .schemas import ItemIn, LoanIn, UserIn

HOLD_STATUSES = (LoanStatus.approved, LoanStatus.borrowed)


def audit(db: Session, user_id: int | None, action: str, entity: str,
          entity_id: int | None = None, detail: str | None = None) -> None:
    db.add(AuditLog(user_id=user_id, action=action, entity=entity,
                    entity_id=entity_id, detail=detail))


def borrowed_quantities(db: Session, item_ids: list[int]) -> dict[int, int]:
    if not item_ids:
        return {}
    rows = db.execute(
        select(LoanDetail.item_id, func.sum(LoanDetail.quantity))
        .join(Loan)
        .where(LoanDetail.item_id.in_(item_ids), Loan.status.in_(HOLD_STATUSES))
        .group_by(LoanDetail.item_id)
    ).all()
    return {item_id: int(total) for item_id, total in rows}


def available_stock(item: Item, held: int) -> int:
    return max(0, item.stock_total - held)


# ---------------------------------------------------------------- users

def register(db: Session, name: str, email: str, password: str, *,
             password_hash: str | None = None) -> User:
    """Pendaftaran mandiri. Peran selalu member, tidak pernah admin."""
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email sudah dipakai.")
    user = User(name=name.strip(), email=email,
                password_hash=password_hash or security.hash_password(password),
                password_changed_at=dt.datetime.now(),
                role=Role.member, is_active=True)
    db.add(user)
    flush_or_conflict(db)
    audit(db, user.id, "user.register", "users", user.id)
    return user


def create_user(db: Session, data: UserIn, actor_id: int | None = None) -> User:
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email sudah dipakai.")
    if not data.password:
        raise HTTPException(400, "Kata sandi wajib untuk pengguna baru.")
    user = User(
        name=data.name.strip(),
        email=data.email.lower(),
        password_hash=security.hash_password(data.password),
        password_changed_at=dt.datetime.now(),
        role=data.role,
        is_active=data.is_active,
    )
    db.add(user)
    flush_or_conflict(db)
    audit(db, actor_id, "user.create", "users", user.id)
    return user


def update_user(db: Session, user: User, data: UserIn, actor_id: int | None) -> User:
    clash = db.scalar(select(User).where(User.email == data.email.lower(), User.id != user.id))
    if clash:
        raise HTTPException(409, "Email sudah dipakai.")
    was_admin = user.role == Role.admin and user.is_active
    loses_admin = was_admin and (data.role != Role.admin or not data.is_active)
    if loses_admin:
        other_admins = db.scalar(
            select(func.count()).select_from(User).where(
                User.role == Role.admin, User.is_active.is_(True),
                User.id != user.id)
        )
        if not other_admins:
            raise HTTPException(400, "Harus ada minimal satu admin aktif.")
    user.name = data.name.strip()
    user.email = data.email.lower()
    user.role = data.role
    user.is_active = data.is_active
    if data.password:
        user.password_hash = security.hash_password(data.password)
        user.password_changed_at = dt.datetime.now()
    audit(db, actor_id, "user.update", "users", user.id)
    return user


def delete_user(db: Session, user: User, actor_id: int) -> None:
    if user.id == actor_id:
        raise HTTPException(400, "Tidak bisa menghapus akun sendiri.")
    has_loans = db.scalar(select(func.count()).select_from(Loan).where(Loan.user_id == user.id))
    if has_loans:
        raise HTTPException(409, "Pengguna punya riwayat pinjaman. Nonaktifkan saja.")
    db.delete(user)
    audit(db, actor_id, "user.delete", "users", user.id)


# ------------------------------------------------------------ categories

def create_category(db: Session, name: str, description: str | None,
                    actor_id: int | None) -> Category:
    if db.scalar(select(Category).where(Category.name == name.strip())):
        raise HTTPException(409, "Nama kategori sudah ada.")
    category = Category(name=name.strip(), description=description)
    db.add(category)
    flush_or_conflict(db)
    audit(db, actor_id, "category.create", "categories", category.id)
    return category


def update_category(db: Session, category: Category, name: str,
                    description: str | None, actor_id: int | None) -> Category:
    clash = db.scalar(select(Category).where(Category.name == name.strip(),
                                             Category.id != category.id))
    if clash:
        raise HTTPException(409, "Nama kategori sudah ada.")
    category.name = name.strip()
    category.description = description
    audit(db, actor_id, "category.update", "categories", category.id)
    return category


def delete_category(db: Session, category: Category, actor_id: int) -> None:
    # Termasuk barang yang sudah di-soft-delete: barisnya masih menyimpan
    # category_id dan FK ON DELETE RESTRICT akan menolak penghapusan.
    used = db.scalar(select(func.count()).select_from(Item).where(
        Item.category_id == category.id))
    if used:
        raise HTTPException(409, "Kategori masih dipakai barang (termasuk arsip).")
    db.delete(category)
    audit(db, actor_id, "category.delete", "categories", category.id)


# ----------------------------------------------------------------- items

def create_item(db: Session, data: ItemIn, actor_id: int | None) -> Item:
    if not db.get(Category, data.category_id):
        raise HTTPException(400, "Kategori tidak ditemukan.")
    if data.code and db.scalar(select(Item).where(
            Item.code == data.code.strip(), Item.deleted_at.is_(None))):
        raise HTTPException(409, "Kode barang sudah dipakai.")
    item = Item(
        name=data.name.strip(),
        category_id=data.category_id,
        code=data.code.strip() if data.code else None,
        stock_total=data.stock_total,
        condition=data.condition,
        description=data.description,
    )
    db.add(item)
    flush_or_conflict(db)
    audit(db, actor_id, "item.create", "items", item.id)
    return item


def update_item(db: Session, item: Item, data: ItemIn, actor_id: int | None) -> Item:
    if not db.get(Category, data.category_id):
        raise HTTPException(400, "Kategori tidak ditemukan.")
    if data.code:
        clash = db.scalar(select(Item).where(
            Item.code == data.code.strip(), Item.deleted_at.is_(None),
            Item.id != item.id))
        if clash:
            raise HTTPException(409, "Kode barang sudah dipakai.")
    # Kunci baris barang supaya persetujuan pinjaman tidak menaikkan jumlah
    # dipinjam di antara pengecekan dan penyimpanan.
    db.execute(select(Item.id).where(Item.id == item.id).with_for_update())
    held = borrowed_quantities(db, [item.id]).get(item.id, 0)
    if data.stock_total < held:
        raise HTTPException(400, f"Stok tidak boleh di bawah yang sedang dipinjam ({held}).")
    item.name = data.name.strip()
    item.category_id = data.category_id
    item.code = data.code.strip() if data.code else None
    item.stock_total = data.stock_total
    item.condition = data.condition
    item.description = data.description
    audit(db, actor_id, "item.update", "items", item.id)
    return item


def delete_item(db: Session, item: Item, actor_id: int) -> None:
    item.deleted_at = dt.datetime.now()
    audit(db, actor_id, "item.delete", "items", item.id)


# ----------------------------------------------------------------- loans

def create_loan(db: Session, user_id: int, data: LoanIn) -> Loan:
    if data.return_date < data.loan_date:
        raise HTTPException(400, "Tanggal kembali tidak boleh sebelum tanggal pinjam.")
    wanted: dict[int, int] = {}
    for line in data.lines:
        wanted[line.item_id] = wanted.get(line.item_id, 0) + line.quantity

    items = db.execute(
        select(Item).where(Item.id.in_(wanted), Item.deleted_at.is_(None))
        .order_by(Item.id).with_for_update()
    ).scalars().all()
    if len(items) != len(wanted):
        raise HTTPException(400, "Ada barang yang tidak ditemukan.")
    held = borrowed_quantities(db, list(wanted))
    for item in items:
        left = available_stock(item, held.get(item.id, 0))
        if wanted[item.id] > left:
            raise HTTPException(400, f"Stok {item.name} hanya {left}.")

    loan = Loan(user_id=user_id, loan_date=data.loan_date,
                return_date=data.return_date, status=LoanStatus.pending)
    db.add(loan)
    flush_or_conflict(db)
    for item_id, qty in wanted.items():
        db.add(LoanDetail(loan_id=loan.id, item_id=item_id, quantity=qty))
    audit(db, user_id, "loan.create", "loans", loan.id)
    return loan


def decide_loan(db: Session, loan: Loan, admin_id: int, approve: bool,
                note: str | None) -> Loan:
    if loan.status != LoanStatus.pending:
        raise HTTPException(409, "Pengajuan sudah diproses.")
    if approve:
        item_ids = sorted({d.item_id for d in loan.details})
        items = db.execute(
            select(Item).where(Item.id.in_(item_ids))
            .order_by(Item.id).with_for_update()
        ).scalars().all()
        by_id = {item.id: item for item in items}
        held = borrowed_quantities(db, item_ids)
        for detail in loan.details:
            item = by_id.get(detail.item_id)
            if not item or item.deleted_at:
                raise HTTPException(400, "Barang pada pengajuan ini sudah dihapus.")
            left = available_stock(item, held.get(item.id, 0))
            if detail.quantity > left:
                raise HTTPException(400, f"Stok {item.name} hanya {left}.")
    loan.status = LoanStatus.approved if approve else LoanStatus.rejected
    loan.decided_by = admin_id
    loan.decided_at = dt.datetime.now()
    loan.note = note
    audit(db, admin_id, f"loan.{loan.status.value}", "loans", loan.id, note)
    return loan


def handover_loan(db: Session, loan: Loan, admin_id: int) -> Loan:
    if loan.status != LoanStatus.approved:
        raise HTTPException(409, "Hanya pinjaman disetujui yang bisa diserahkan.")
    loan.status = LoanStatus.borrowed
    audit(db, admin_id, "loan.borrowed", "loans", loan.id)
    return loan


def return_loan(db: Session, loan: Loan, admin_id: int,
                conditions: dict[int, ItemCondition]) -> Loan:
    if loan.status != LoanStatus.borrowed:
        raise HTTPException(409, "Barang belum diserahkan atau sudah dikembalikan.")
    for detail in loan.details:
        condition = conditions.get(detail.item_id)
        detail.return_condition = condition or ItemCondition.baik
        if condition in (ItemCondition.rusak_ringan, ItemCondition.rusak_berat):
            detail.item.condition = condition
    loan.status = LoanStatus.returned
    loan.returned_at = dt.datetime.now()
    audit(db, admin_id, "loan.returned", "loans", loan.id)
    return loan
