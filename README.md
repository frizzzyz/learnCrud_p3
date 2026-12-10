# Inventaris Kampus

Aplikasi web manajemen inventaris dan peminjaman barang organisasi kampus.
Admin mengelola barang, kategori, dan pengguna; anggota mengajukan peminjaman.
Semua alur menjaga stok tetap konsisten dan tercatat di audit log.

- Kebutuhan: [docs/kebutuhan.md](docs/kebutuhan.md)
- Desain data: [docs/data-design.md](docs/data-design.md)
- Referensi UI: `design_reference/` (lokal, tidak ikut repo)

## Stack

| Lapisan | Teknologi |
|---|---|
| Backend | FastAPI + Uvicorn |
| ORM & migrasi | SQLAlchemy 2.0 + Alembic |
| Database | PostgreSQL 18 |
| Template | Jinja2 (server-rendered) |
| Password | HMAC-SHA256 + scrypt + Argon2id |
| Sesi | Cookie bertanda tangan HMAC, HttpOnly, SameSite=Strict |

## Struktur

```
app/
  main.py        aplikasi, middleware, error handler
  config.py      env, konstanta
  db.py          engine + sesi SQLAlchemy
  models.py      tabel dan relasi
  schemas.py     validasi input (Pydantic)
  services.py    aturan bisnis: stok, status, audit
  security.py    hash password, sesi, CSRF
  deps.py        current_user, require_admin
  middleware.py  CSRF, header, penjagaan halaman
  ratelimit.py   batas percobaan login dan daftar
  templates.py   filter Jinja (tanggal, label status)
  seed.py        contoh kategori
  initdb.py      buat tabel tanpa migrasi (uji cepat)
  routers/
    pages.py     halaman HTML
    api.py       API JSON
  templates/     layout + halaman
  static/        css + js
alembic/         migrasi database
tests/           pytest
docs/            kebutuhan + desain data
```

## Cepat mulai (pengembangan)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
```

Isi `.env`:

- `DATABASE_URL`: alamat PostgreSQL. Contoh di `.env.example`.
- `SESSION_SECRET`, `APP_PEPPER`, dan admin dibuat otomatis oleh setup.

Siapkan database dan tabel sekali:

```bash
createdb -h 127.0.0.1 -p 3308 -U postgres inventaris   # kalau belum ada
alembic upgrade head                                   # buat semua tabel
python security.py setup                               # secret + admin pertama
python -m app.seed                                     # contoh kategori
```

Lalu jalankan:

```bash
uvicorn app.main:app --reload --port 8787
```

Buka <http://127.0.0.1:8787>. Daftar sebagai mahasiswa di `/register`, atau
login admin dengan akun yang dibuat `security.py setup`.

## Hashing kata sandi

Kata sandi di-hash berlapis: **HMAC-SHA256 dengan `APP_PEPPER` -> scrypt
(n=2^17, r=8, p=1, ~128 MiB) -> Argon2id (256 MiB, 4 lintasan, paralel 2)**.
Hash disimpan dengan format `v4$...`, tidak ada kata sandi asli di database
maupun `.env`. Satu hash memakan ~0.9 detik di mesin pengembangan, jadi login
tetap wajar tetapi menebak massal menjadi mahal.

Catatan jujur: hash tidak pernah "tidak bisa di-hash lagi" - setiap byte
selalu bisa di-hash. Yang bisa dilakukan adalah menaikkan biaya per tebakan
secara terukur, dan itulah yang dipakai di sini. Mengulang hash tanpa batas
bukan keamanan tambahan; itu justru membuat login lambat dan membuka jalur
denial-of-service. Kalau `APP_PEPPER` diganti, semua hash lama perlu dibuat
ulang lewat `python security.py setup`.

## PostgreSQL

1. Buat role dan database (sekali saja):

```sql
CREATE ROLE inventaris LOGIN PASSWORD 'ganti-ini';
CREATE DATABASE inventaris OWNER inventaris;
```

2. Set `DATABASE_URL` di `.env`:
   `postgresql+psycopg2://inventaris:ganti-ini@127.0.0.1:3308/inventaris`

3. Buat tabel dengan migrasi (bukan `create_all`):

```bash
alembic upgrade head
```

Mesin ini memakai port **3308**, bukan 5432. Cek di
`postgresql.conf` kalau ragu. Untuk uji cepat tanpa migrasi, ada
`python -m app.initdb`, tetapi produksi selalu pakai Alembic supaya versi
skema tercatat.

## Deploy

Dockerfile sudah ada. Image berjalan sebagai non-root. Variabel rahasia masuk
lewat environment panel (Coolify/Compose), bukan ke dalam image.

```bash
docker build -t inventaris .
docker run -d --name inventaris -p 127.0.0.1:8787:8787 --env-file .env inventaris
```

Di belakang reverse proxy HTTPS, set `FORCE_HTTPS=1` supaya cookie bertanda
`Secure`. Jangan buka port 8787 langsung ke publik.

Image memakai `.dockerignore`, jadi `.env`, `.venv`, dan database lokal tidak
ikut terbawa. Container punya `HEALTHCHECK` ke `/healthz` (publik).

Kalau menjalankan lebih dari satu worker, set `SESSION_EPOCH` yang sama untuk
semua worker. Tanpa itu, nilai boot diturunkan dari `SESSION_SECRET` sehingga
tetap sama; mengganti `SESSION_EPOCH` atau `SESSION_SECRET` memaksa semua
pengguna login ulang.

## Aturan bisnis penting

- Stok tersedia = `stock_total` dikurangi jumlah yang sedang dipegang
  (status `approved` dan `borrowed`). Tidak disimpan sebagai kolom, jadi tidak
  bisa melenceng.
- Alur status: `pending → approved → borrowed → returned`, atau
  `pending → rejected`.
- Pengajuan dicek terhadap stok saat dibuat dan dicek ulang dengan
  `SELECT ... FOR UPDATE` saat disetujui, jadi dua pengajuan bersamaan tidak
  bisa meminjam stok terakhir dua kali.
- Kembalikan barang mencatat kondisi per barang; kondisi rusak ikut mengubah
  kondisi induk barang. Pengembalian hanya boleh dari status `borrowed`.
- Riwayat tidak dihapus. Menghapus barang memakai soft delete supaya riwayat
  pinjaman tetap utuh.

## Keamanan

- Password di-hash berlapis, tidak pernah disimpan sebagai teks.
- Sesi: cookie HttpOnly + SameSite=Strict, tanda tangan HMAC, kedaluwarsa 8 jam.
  Mengganti kata sandi menolak sesi yang diterbitkan sebelum perubahan.
- RBAC: endpoint admin dijaga `require_admin`; anggota hanya melihat
  transaksinya sendiri (object-level authorization).
- CSRF: token ada di `<meta name="csrf">` dan cookie HttpOnly; API membutuhkan
  header `X-CSRF-Token`, form HTML memakai field `csrf`.
- Login dibatasi 5 kegagalan per 5 menit (per IP dan per email); pendaftaran
  dibatasi 5 percobaan per 5 menit per IP. Email yang tidak terdaftar tetap
  menjalankan hash dummy agar waktu respons tidak membocorkan akun.
- CSP ketat tanpa inline script, `X-Frame-Options: DENY`, `nosniff`,
  `Cache-Control: no-store` untuk halaman.
- Validasi input di Pydantic dan constraint di database.
- Audit log untuk pembuatan, persetujuan, penolakan, dan pengembalian.

## Tes

```bash
python -m pytest
```

Tes menutup login, penolakan password salah, rate limit login, RBAC, CSRF,
konsistensi stok, penolakan jumlah melebihi stok, approval yang tidak boleh
overcommit, pengembalian sebelum serah terima, hapus kategori berisi arsip,
kode barang yang bisa dipakai ulang, dan sesi setelah reset kata sandi.

## Belum termasuk (sesuai brief)

Denda, notifikasi email/WhatsApp, barcode/QR, analitik, aplikasi mobile.
