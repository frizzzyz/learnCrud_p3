"""Isi contoh kategori. Admin dibuat lewat: python security.py setup"""
from __future__ import annotations

from sqlalchemy import select

from .db import SessionLocal
from .models import Category

SAMPLE = (
    ("Elektronik", "Laptop, proyektor, dan perangkat elektronik."),
    ("Dokumentasi", "Kamera, tripod, dan alat dokumentasi."),
    ("Aksesori", "Kabel, adaptor, dan perlengkapan kecil."),
)


def main() -> int:
    with SessionLocal() as db:
        for name, description in SAMPLE:
            if not db.scalar(select(Category).where(Category.name == name)):
                db.add(Category(name=name, description=description))
        db.commit()
    print("Contoh kategori siap. Buat admin dengan: python security.py setup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
