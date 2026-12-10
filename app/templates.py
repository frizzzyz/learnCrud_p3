"""Renderer: template halaman dirender, lalu dibungkus layout.html."""
from __future__ import annotations

import datetime as dt
import re

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import BASE_DIR

env = Environment(
    loader=FileSystemLoader(BASE_DIR / "app" / "templates"),
    autoescape=select_autoescape(["html", "xml"]),
)

STATUS_LABELS = {
    "pending": "Menunggu",
    "approved": "Disetujui",
    "rejected": "Ditolak",
    "borrowed": "Dipinjam",
    "returned": "Dikembalikan",
}
ROLE_LABELS = {"admin": "Admin", "member": "Anggota"}
CONDITION_LABELS = {
    "baik": "Baik",
    "rusak_ringan": "Rusak ringan",
    "rusak_berat": "Rusak berat",
}

# strftime memakai nama bulan Inggris; ganti yang berbeda agar tanggal
# sejalan dengan teks Indonesia.
_MONTHS = {"may": "Mei", "aug": "Agu", "oct": "Okt", "dec": "Des"}
_MONTH_RE = re.compile(r"\b(" + "|".join(_MONTHS) + r")\b", re.IGNORECASE)


def _label(mapping: dict[str, str]):
    def apply(value) -> str:
        key = value.value if hasattr(value, "value") else value
        return mapping.get(key, key or "-")

    return apply


def _date(value, fmt: str = "%d %b %Y") -> str:
    if not isinstance(value, (dt.date, dt.datetime)):
        return "-"
    return _MONTH_RE.sub(lambda m: _MONTHS[m.group(0).lower()], value.strftime(fmt))


env.filters["date"] = _date
env.filters["status"] = _label(STATUS_LABELS)
env.filters["role"] = _label(ROLE_LABELS)
env.filters["condition"] = _label(CONDITION_LABELS)


def render(name: str, context: dict) -> str:
    body = env.get_template(name).render(**context)
    context.setdefault("title", TITLES.get(name, ""))
    return env.get_template("layout.html").render(**context, content=body)


TITLES = {
    "dashboard.html": "Beranda",
    "items.html": "Barang",
    "categories.html": "Kategori",
    "loans.html": "Peminjaman",
    "loan_detail.html": "Detail peminjaman",
    "users.html": "Pengguna",
    "login.html": "Masuk",
    "register.html": "Daftar",
    "error.html": "Galat",
}
