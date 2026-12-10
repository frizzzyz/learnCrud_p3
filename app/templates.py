"""Renderer: template halaman dirender, lalu dibungkus layout.html."""
from __future__ import annotations

import datetime as dt

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import BASE_DIR

env = Environment(
    loader=FileSystemLoader(BASE_DIR / "app" / "templates"),
    autoescape=select_autoescape(["html", "xml"]),
)


def _date(value, fmt: str = "%d %b %Y") -> str:
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime(fmt)
    return "-"


env.filters["date"] = _date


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
