"""Buat tabel langsung dari model. Untuk pengembangan/uji cepat.

Produksi: pakai `alembic upgrade head` supaya versi skema tercatat.
"""
from .db import engine
from .models import Base


def main() -> int:
    Base.metadata.create_all(engine)
    print(f"Tabel siap: {', '.join(sorted(Base.metadata.tables))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
