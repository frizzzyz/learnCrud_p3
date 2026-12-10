from __future__ import annotations

import datetime as dt
import sys
from getpass import getpass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
MIN_PASSWORD = 12
MIN_PEPPER = 32


def _read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def _write_env(updates: dict[str, str]) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    written: set[str] = set()
    output: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip()
        if key in updates and not line.lstrip().startswith("#"):
            output.append(f"{key}={updates[key]}")
            written.add(key)
        else:
            output.append(line)
    for key, value in updates.items():
        if key not in written:
            output.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(output) + "\n", encoding="utf-8")


def setup() -> int:
    sys.path.insert(0, str(BASE_DIR))
    from app.security import hash_password

    env = _read_env()
    secret = env.get("SESSION_SECRET", "")
    pepper = env.get("APP_PEPPER", "")
    updates: dict[str, str] = {}
    import secrets

    if len(secret) < 32:
        secret = secrets.token_urlsafe(48)
        updates["SESSION_SECRET"] = secret
    if len(pepper) < MIN_PEPPER:
        pepper = secrets.token_urlsafe(48)
        updates["APP_PEPPER"] = pepper

    print("Membuat admin. Kata sandi hanya disimpan sebagai hash berlapis.")
    name = input("Nama admin [Admin]: ").strip() or "Admin"
    email = input("Email admin: ").strip().lower()
    if "@" not in email:
        print("Email tidak valid.")
        return 2
    while True:
        password = getpass(f"Kata sandi (minimal {MIN_PASSWORD} karakter): ")
        if len(password) < MIN_PASSWORD:
            print(f"Terlalu pendek, minimal {MIN_PASSWORD} karakter.")
            continue
        if password != getpass("Ulangi kata sandi: "):
            print("Tidak sama, coba lagi.")
            continue
        break

    updates["ADMIN_NAME"] = name
    updates["ADMIN_EMAIL"] = email
    _write_env(updates)

    # Modul app mungkin sudah dimuat dengan env lama. Set ke proses, lalu muat
    # ulang supaya pepper baru benar-benar terpakai.
    import os

    os.environ["SESSION_SECRET"] = secret
    os.environ["APP_PEPPER"] = pepper
    os.environ["ADMIN_NAME"] = name
    os.environ["ADMIN_EMAIL"] = email
    for module in [m for m in sys.modules if m.startswith("app.")]:
        del sys.modules[module]
    from app.db import SessionLocal
    from app.models import Role, User
    from app.security import hash_password as fresh_hash
    from sqlalchemy import select

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.name = name
            user.password_hash = fresh_hash(password)
            user.password_changed_at = dt.datetime.now()
            user.role = Role.admin
            user.is_active = True
            print(f"Admin {email} diperbarui.")
        else:
            db.add(User(name=name, email=email, password_hash=fresh_hash(password),
                        password_changed_at=dt.datetime.now(),
                        role=Role.admin, is_active=True))
            print(f"Admin {email} dibuat.")
        db.commit()

    os_chmod = getattr(Path, "chmod", None)
    if os_chmod:
        try:
            ENV_FILE.chmod(0o600)
        except OSError:
            pass
    print(f"Tersimpan di {ENV_FILE}. Tidak ada kata sandi asli di berkas itu.")
    return 0


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "setup"
    if command == "setup":
        return setup()
    print("Perintah: setup")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
