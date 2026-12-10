"""Alur utama: login, RBAC, CRUD, dan konsistensi stok peminjaman."""
import time

import pytest
from fastapi.testclient import TestClient

from app import ratelimit
from app.db import SessionLocal
from app.main import app
from app.models import Base, Role, User
from app.security import hash_password

from app.db import engine


@pytest.fixture(autouse=True)
def fresh_db():
    ratelimit.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add_all([
            User(name="Admin", email="admin@t.org",
                 password_hash=hash_password("adminpass1"), role=Role.admin),
            User(name="Budi", email="budi@t.org",
                 password_hash=hash_password("budipass1"), role=Role.member),
        ])
        db.commit()
    yield


def login(email, password):
    client = TestClient(app)
    client.get("/login")
    token = client.cookies.get("inv_csrf")
    response = client.post("/login", data={"email": email, "password": password,
                                           "csrf": token}, follow_redirects=False)
    return client, response


def csrf(client):
    client.get("/")
    return client.cookies.get("inv_csrf")


def auth(client):
    return {"X-CSRF-Token": csrf(client)}


def test_admin_login():
    client, response = login("admin@t.org", "adminpass1")
    assert response.status_code == 303
    assert "inv_session" in client.cookies


def test_wrong_password_rejected():
    _, response = login("admin@t.org", "salah")
    assert response.status_code == 401


def test_member_cannot_open_users_page():
    client, _ = login("budi@t.org", "budipass1")
    assert client.get("/pengguna").status_code == 403


def test_api_requires_csrf():
    client, _ = login("admin@t.org", "adminpass1")
    response = client.post("/api/categories", json={"name": "X"},
                           headers={"X-CSRF-Token": "salah"})
    assert response.status_code == 403


def test_member_cannot_create_category():
    client, _ = login("budi@t.org", "budipass1")
    response = client.post("/api/categories", json={"name": "X"}, headers=auth(client))
    assert response.status_code == 403


def test_stock_flow():
    admin, _ = login("admin@t.org", "adminpass1")
    member, _ = login("budi@t.org", "budipass1")

    cat = admin.post("/api/categories", json={"name": "Elektronik"},
                     headers=auth(admin)).json()["id"]
    item = admin.post("/api/items", json={"name": "Laptop", "category_id": cat,
                                          "stock_total": 2},
                      headers=auth(admin)).json()["id"]

    loan = member.post("/api/loans", json={
        "loan_date": "2026-12-10", "return_date": "2026-12-12",
        "lines": [{"item_id": item, "quantity": 1}],
    }, headers=auth(member)).json()["id"]

    over = member.post("/api/loans", json={
        "loan_date": "2026-12-10", "return_date": "2026-12-12",
        "lines": [{"item_id": item, "quantity": 5}],
    }, headers=auth(member))
    assert over.status_code == 400

    assert admin.post(f"/api/loans/{loan}/decision", json={"approve": True},
                      headers=auth(admin)).json()["status"] == "approved"
    available = [i for i in admin.get("/api/items").json() if i["id"] == item][0]["available"]
    assert available == 1

    admin.post(f"/api/loans/{loan}/handover", headers=auth(admin))
    admin.post(f"/api/loans/{loan}/return",
               json={"lines": [{"item_id": item, "condition": "rusak_ringan"}]},
               headers=auth(admin))
    available = [i for i in admin.get("/api/items").json() if i["id"] == item][0]["available"]
    assert available == 2


def test_member_cannot_decide_loan():
    admin, _ = login("admin@t.org", "adminpass1")
    member, _ = login("budi@t.org", "budipass1")
    cat = admin.post("/api/categories", json={"name": "Cat"}, headers=auth(admin)).json()["id"]
    item = admin.post("/api/items", json={"name": "Item", "category_id": cat,
                                          "stock_total": 1}, headers=auth(admin)).json()["id"]
    loan = member.post("/api/loans", json={
        "loan_date": "2026-12-10", "return_date": "2026-12-12",
        "lines": [{"item_id": item, "quantity": 1}],
    }, headers=auth(member)).json()["id"]
    response = member.post(f"/api/loans/{loan}/decision", json={"approve": True},
                           headers=auth(member))
    assert response.status_code == 403


def test_self_registration_creates_member_only():
    client = TestClient(app)
    client.get("/register")
    token = client.cookies.get("inv_csrf")
    response = client.post("/register", data={
        "name": "Sari", "email": "sari@t.org", "password": "saripass123",
        "csrf": token,
    }, follow_redirects=False)
    assert response.status_code == 303
    assert "inv_session" in client.cookies

    # Peran tidak bisa dinaikkan lewat form; coba kirim role=admin.
    client2 = TestClient(app)
    client2.get("/register")
    token = client2.cookies.get("inv_csrf")
    client2.post("/register", data={
        "name": "Eko", "email": "eko@t.org", "password": "ekopass123",
        "csrf": token, "role": "admin",
    }, follow_redirects=False)
    assert client2.get("/pengguna").status_code == 403

    # Anggota baru tidak bisa membuka panel admin lewat URL mana pun.
    for path in ["/pengguna", "/kategori", "/api/users", "/api/categories"]:
        assert client2.get(path).status_code == 403, path


def test_member_dashboard_only_counts_own_loans():
    admin, _ = login("admin@t.org", "adminpass1")
    member, _ = login("budi@t.org", "budipass1")
    cat = admin.post("/api/categories", json={"name": "Cat"}, headers=auth(admin)).json()["id"]
    item = admin.post("/api/items", json={"name": "Item", "category_id": cat,
                                          "stock_total": 5}, headers=auth(admin)).json()["id"]
    # Admin membuat pinjaman untuk dirinya sendiri, member tidak boleh melihatnya.
    admin.post("/api/loans", json={"loan_date": "2026-12-10", "return_date": "2026-12-12",
                                   "lines": [{"item_id": item, "quantity": 1}]},
               headers=auth(admin))

    body = member.get("/").text
    # Anggota tidak boleh melihat nama admin sebagai peminjam di beranda.
    assert "Admin" not in body.split("Peminjaman terbaru saya")[1]


def _new_item(admin, name="Barang", stock=1, code=None):
    cat = admin.post("/api/categories", json={"name": f"Cat {name}"},
                     headers=auth(admin)).json()["id"]
    payload = {"name": name, "category_id": cat, "stock_total": stock}
    if code:
        payload["code"] = code
    item = admin.post("/api/items", json=payload, headers=auth(admin)).json()["id"]
    return cat, item


def test_csrf_token_is_in_page_meta():
    client = TestClient(app)
    response = client.get("/login")
    token = client.cookies.get("inv_csrf")
    assert token
    assert '<meta name="csrf"' in response.text
    assert token in response.text
    assert "HttpOnly" in response.headers["set-cookie"]


def test_approval_cannot_overcommit_stock():
    admin, _ = login("admin@t.org", "adminpass1")
    _, item = _new_item(admin, "Proyektor", stock=1)
    sari = admin.post("/api/users", json={
        "name": "Sari", "email": "sari2@t.org", "password": "saripass123",
        "role": "member", "is_active": True}, headers=auth(admin))
    assert sari.status_code == 201
    sari_client, _ = login("sari2@t.org", "saripass123")
    budi, _ = login("budi@t.org", "budipass1")

    body = {"loan_date": "2026-12-10", "return_date": "2026-12-12",
            "lines": [{"item_id": item, "quantity": 1}]}
    loan_a = budi.post("/api/loans", json=body, headers=auth(budi)).json()["id"]
    loan_b = sari_client.post("/api/loans", json=body, headers=auth(sari_client)).json()["id"]

    assert admin.post(f"/api/loans/{loan_a}/decision", json={"approve": True},
                      headers=auth(admin)).status_code == 200
    second = admin.post(f"/api/loans/{loan_b}/decision", json={"approve": True},
                        headers=auth(admin))
    assert second.status_code == 400


def test_category_with_soft_deleted_item_cannot_be_deleted():
    admin, _ = login("admin@t.org", "adminpass1")
    cat, item = _new_item(admin, "Kamera")
    assert admin.delete(f"/api/items/{item}", headers=auth(admin)).status_code == 200
    response = admin.delete(f"/api/categories/{cat}", headers=auth(admin))
    assert response.status_code == 409


def test_last_admin_cannot_be_demoted_or_disabled():
    admin, _ = login("admin@t.org", "adminpass1")
    me = [u for u in admin.get("/api/users").json() if u["email"] == "admin@t.org"][0]
    body = {"name": "Admin", "email": "admin@t.org", "role": "member",
            "is_active": True}
    assert admin.put(f"/api/users/{me['id']}", json=body,
                     headers=auth(admin)).status_code == 400
    body["role"] = "admin"
    body["is_active"] = False
    assert admin.put(f"/api/users/{me['id']}", json=body,
                     headers=auth(admin)).status_code == 400


def test_password_reset_invalidates_old_session():
    admin, _ = login("admin@t.org", "adminpass1")
    budi, _ = login("budi@t.org", "budipass1")
    me = [u for u in admin.get("/api/users").json() if u["email"] == "budi@t.org"][0]
    time.sleep(0.01)
    response = admin.put(f"/api/users/{me['id']}", json={
        "name": "Budi", "email": "budi@t.org", "password": "budibaru123",
        "role": "member", "is_active": True}, headers=auth(admin))
    assert response.status_code == 200
    assert budi.get("/", follow_redirects=False).status_code == 303


def test_return_requires_handover():
    admin, _ = login("admin@t.org", "adminpass1")
    budi, _ = login("budi@t.org", "budipass1")
    _, item = _new_item(admin, "Tripod")
    loan = budi.post("/api/loans", json={
        "loan_date": "2026-12-10", "return_date": "2026-12-12",
        "lines": [{"item_id": item, "quantity": 1}]}, headers=auth(budi)).json()["id"]
    admin.post(f"/api/loans/{loan}/decision", json={"approve": True}, headers=auth(admin))
    response = admin.post(f"/api/loans/{loan}/return",
                          json={"lines": [{"item_id": item, "condition": "baik"}]},
                          headers=auth(admin))
    assert response.status_code == 409


def test_healthz_is_public():
    response = TestClient(app).get("/healthz", follow_redirects=False)
    assert response.status_code == 200


def test_item_code_reusable_after_delete():
    admin, _ = login("admin@t.org", "adminpass1")
    cat, item = _new_item(admin, "Laptop", code="LP-001")
    assert admin.delete(f"/api/items/{item}", headers=auth(admin)).status_code == 200
    again = admin.post("/api/items", json={"name": "Laptop baru", "category_id": cat,
                                           "stock_total": 1, "code": "LP-001"},
                       headers=auth(admin))
    assert again.status_code == 201


def test_whitespace_only_name_rejected():
    admin, _ = login("admin@t.org", "adminpass1")
    response = admin.post("/api/categories", json={"name": "  "}, headers=auth(admin))
    assert response.status_code == 422


def test_login_rate_limited_after_failures():
    client = TestClient(app)
    client.get("/login")
    token = client.cookies.get("inv_csrf")
    for _ in range(5):
        response = client.post("/login", data={
            "email": "admin@t.org", "password": "salah", "csrf": token})
        assert response.status_code == 401
    blocked = client.post("/login", data={
        "email": "admin@t.org", "password": "salah", "csrf": token})
    assert blocked.status_code == 429
