# Desain Data: Sistem Peminjaman Inventaris Kampus

Sumber: [docs/kebutuhan.md](kebutuhan.md)

## 1. Ringkasan keputusan

| Keputusan | Pilihan | Alasan |
|---|---|---|
| Database | MariaDB | Sesuai brief, dan lebih mudah dijalankan di VPS kecil |
| ORM | SQLAlchemy 2.0 | Sesuai brief |
| Stok | `stock_total` tetap, stok tersedia dihitung | Menghindari drift stok |
| Status pinjaman | ENUM terbatas | Alur harus pasti, bukan string bebas |
| Hapus barang | Soft delete (`deleted_at`) | Riwayat pinjaman harus tetap valid |
| Riwayat transaksi | Tidak pernah dihapus | Audit |
| Login | Sesi cookie (server-side) | Sederhana, aman, dan cocok untuk web server-rendered |

## 2. Yang tidak dilakukan (versi awal)

Denda, notifikasi email/WA, barcode/QR, analitik, aplikasi mobile. Sesuai bagian 12 brief.

## 3. Entitas

### 3.1 `users`

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | auto increment |
| name | VARCHAR(120) | wajib |
| email | VARCHAR(180) | wajib, unik (indeks) |
| password_hash | VARCHAR(255) | wajib, Argon2id |
| role | ENUM('admin','member') | default 'member' |
| is_active | BOOLEAN | default 1 |
| created_at | DATETIME | default now |

### 3.2 `categories`

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | |
| name | VARCHAR(100) | wajib, unik |
| description | TEXT | opsional |

### 3.3 `items`

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | |
| category_id | INT FK -> categories.id | wajib, RESTRICT on delete |
| name | VARCHAR(150) | wajib |
| code | VARCHAR(40) | unik, opsional (mis. "LP-001") |
| stock_total | INT | wajib, >= 0 |
| condition | ENUM('baik','rusak_ringan','rusak_berat') | default 'baik' |
| description | TEXT | opsional |
| deleted_at | DATETIME NULL | soft delete |
| created_at | DATETIME | default now |

Catatan: stok tersedia **tidak** disimpan. Dihitung dari `loan_details` untuk
status yang menahan stok (`approved`, `borrowed`). Ini aturan bisnis nomor 4 dan 5.

### 3.4 `loans`

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | |
| user_id | INT FK -> users.id | wajib |
| loan_date | DATE | tanggal mulai pinjam |
| return_date | DATE | rencana kembali, >= loan_date |
| status | ENUM('pending','approved','rejected','borrowed','returned') | default 'pending' |
| note | TEXT | opsional, alasan penolakan |
| decided_by | INT FK -> users.id NULL | admin yang memutuskan |
| decided_at | DATETIME NULL | |
| returned_at | DATETIME NULL | |
| created_at | DATETIME | default now |

### 3.5 `loan_details`

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | |
| loan_id | INT FK -> loans.id | wajib, CASCADE |
| item_id | INT FK -> items.id | wajib, RESTRICT |
| quantity | INT | wajib, > 0 |
| return_condition | ENUM(NULL,'baik','rusak_ringan','rusak_berat') | diisi saat kembali |

Index unik `(loan_id, item_id)` agar satu barang tidak muncul dua kali di satu pinjaman.

### 3.6 `audit_logs`

Tambahan untuk kebutuhan audit (bagian 8).

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT PK | |
| user_id | INT FK -> users.id NULL | |
| action | VARCHAR(80) | mis. `loan.approve`, `item.delete` |
| entity | VARCHAR(40) | nama tabel |
| entity_id | INT NULL | |
| detail | JSON/TEXT | ringkas, tanpa password |
| created_at | DATETIME | |

## 4. Relasi

```mermaid
erDiagram
    USERS ||--o{ LOANS : mengajukan
    USERS ||--o{ LOANS : memutuskan
    LOANS ||--|{ LOAN_DETAILS : memiliki
    ITEMS ||--o{ LOAN_DETAILS : dipinjam
    CATEGORIES ||--o{ ITEMS : mengelompokkan
    USERS ||--o{ AUDIT_LOGS : mencatat
```

## 5. Aturan bisnis yang ditegakkan di database

| Aturan | Cara menegakkan |
|---|---|
| Stok tidak boleh negatif | CHECK `stock_total >= 0` |
| Jumlah pinjam > 0 | CHECK `quantity > 0` |
| Tanggal kembali >= mulai | CHECK `return_date >= loan_date` |
| Email unik, nama kategori unik, kode barang unik | UNIQUE |
| Hapus kategori yang masih dipakai | FOREIGN KEY RESTRICT |
| Hapus barang yang punya riwayat | Dilarang, pakai soft delete |

Aturan yang **tidak bisa** dijaga database, harus di transaksi aplikasi:
stok tersedia, alur status, dan kepemilikan transaksi. Itu akan ditangani di
layer service backend dengan `SELECT ... FOR UPDATE` dan transaksi.

## 6. Alur status pinjaman

```
pending ──approve──> approved ──handover──> borrowed ──return──> returned
   └──────reject─────> rejected
```

Stok ditahan saat `approved` dan dilepas saat `returned`. Menolak tidak
menyentuh stok. Setiap transisi menulis `audit_logs`.

## 7. Driver data

Index yang dibuat:

- `users.email` unik
- `categories.name` unik
- `items.code` unik, `items.category_id`
- `loans.user_id`, `loans.status`
- `loan_details.loan_id`, `loan_details.item_id`
- `audit_logs.created_at`

## 8. Nilai awal

Seed satu admin (dari variabel env, bukan hardcode) dan tiga kategori contoh:
Elektronik, Dokumentasi, Aksesori. Barang contoh dari brief bagian 5 dimasukkan
sebagai data uji, bukan wajib di produksi.
