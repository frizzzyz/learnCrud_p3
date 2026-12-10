# Studi Kasus: Sistem Manajemen Peminjaman Inventaris Kampus

## 1. Deskripsi Masalah

Sebuah organisasi mahasiswa memiliki berbagai barang inventaris yang digunakan untuk mendukung kegiatan organisasi, seperti laptop, proyektor, kamera, tripod, kabel HDMI, dan perlengkapan lainnya.

Saat ini, proses pendataan inventaris dan peminjaman barang masih dilakukan secara manual menggunakan buku catatan atau spreadsheet. Cara tersebut menimbulkan beberapa kendala, antara lain:

- Pengurus kesulitan mengetahui jumlah barang yang tersedia.
- Informasi peminjam dan detail peminjaman terkadang tidak tercatat dengan lengkap.
- Riwayat peminjaman dan pengembalian sulit ditelusuri.
- Pengurus dapat terlambat mengetahui barang yang belum dikembalikan.
- Kondisi barang setelah dikembalikan tidak selalu terdokumentasi.
- Data inventaris berisiko tidak diperbarui ketika ada barang baru, barang rusak, atau barang dihapus dari inventaris.

Untuk mengatasi masalah tersebut, dibutuhkan aplikasi berbasis web yang dapat mengelola data inventaris, pengguna, kategori barang, serta transaksi peminjaman dan pengembalian secara terpusat.

## 2. Tujuan Aplikasi

Aplikasi ini bertujuan untuk:

1. Mempermudah pengurus dalam mencatat dan mengelola barang inventaris.
2. Menyediakan informasi stok dan kondisi barang secara terpusat.
3. Mempermudah anggota dalam mengajukan peminjaman barang.
4. Membantu admin memproses pengajuan peminjaman dan pengembalian.
5. Menyimpan riwayat transaksi agar dapat ditelusuri kembali.
6. Membatasi akses berdasarkan peran pengguna.

## 3. Aktor dan Hak Akses

Aplikasi memiliki dua jenis pengguna.

### 3.1 Admin

Admin bertanggung jawab mengelola sistem dan memiliki hak akses untuk:

- Melihat seluruh data inventaris.
- Menambah, melihat, mengubah, dan menghapus data barang.
- Menambah, melihat, mengubah, dan menghapus kategori barang.
- Mengelola data pengguna.
- Melihat seluruh pengajuan dan transaksi peminjaman.
- Menyetujui atau menolak pengajuan peminjaman.
- Memproses pengembalian barang.
- Melihat riwayat peminjaman seluruh anggota.

### 3.2 Anggota

Anggota merupakan pengguna yang dapat meminjam barang inventaris. Anggota memiliki hak akses untuk:

- Melihat daftar barang dan stok yang tersedia.
- Melihat detail barang.
- Mengajukan peminjaman barang.
- Melihat status pengajuan peminjaman miliknya.
- Melihat riwayat peminjaman miliknya sendiri.

Anggota tidak boleh mengelola data inventaris atau melihat transaksi pribadi milik anggota lain.

## 4. Ruang Lingkup Fitur

| Modul | Fitur | Operasi |
|---|---|---|
| Autentikasi | Registrasi dan login | Create, Read |
| Pengguna | Pengelolaan akun pengguna | Create, Read, Update, Delete |
| Kategori | Pengelolaan kategori barang | Create, Read, Update, Delete |
| Inventaris | Pengelolaan data barang | Create, Read, Update, Delete |
| Peminjaman | Pengajuan peminjaman | Create, Read |
| Persetujuan | Persetujuan atau penolakan pengajuan | Read, Update |
| Pengembalian | Pencatatan pengembalian barang | Read, Update |
| Riwayat | Riwayat transaksi peminjaman | Read |

> Catatan: Penghapusan transaksi yang sudah selesai sebaiknya dibatasi. Riwayat transaksi merupakan catatan operasional dan tidak boleh dihapus sembarangan.

## 5. Contoh Data Inventaris

| Nama Barang | Kategori | Stok | Kondisi |
|---|---|---:|---|
| Laptop ASUS | Elektronik | 5 | Baik |
| Proyektor Epson | Elektronik | 3 | Baik |
| Kamera Canon | Dokumentasi | 2 | Baik |
| Tripod | Dokumentasi | 4 | Baik |
| Kabel HDMI | Aksesori | 8 | Baik |

Data di atas hanya contoh untuk pengujian awal. Data sebenarnya dapat disesuaikan dengan kebutuhan organisasi.

## 6. Rancangan Database

Database awal terdiri dari lima tabel utama.

### 6.1 Tabel `users`

Menyimpan informasi akun admin dan anggota.

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `id` | INT | Primary key, auto increment |
| `name` | VARCHAR | Nama pengguna |
| `email` | VARCHAR | Email pengguna, harus unik |
| `password` | VARCHAR | Password yang telah di-hash |
| `role` | VARCHAR atau ENUM | Peran pengguna: `admin` atau `member` |
| `created_at` | TIMESTAMP | Waktu akun dibuat |

### 6.2 Tabel `categories`

Menyimpan kategori barang inventaris.

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `id` | INT | Primary key, auto increment |
| `name` | VARCHAR | Nama kategori |
| `description` | TEXT | Deskripsi kategori, boleh kosong |

### 6.3 Tabel `items`

Menyimpan informasi barang inventaris.

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `id` | INT | Primary key, auto increment |
| `category_id` | INT | Foreign key ke `categories.id` |
| `name` | VARCHAR | Nama barang |
| `stock` | INT | Jumlah stok yang tersedia secara fisik dan dapat dipinjam |
| `condition` | VARCHAR | Kondisi barang, misalnya baik atau rusak |
| `description` | TEXT | Deskripsi barang, boleh kosong |

### 6.4 Tabel `loans`

Menyimpan transaksi atau pengajuan peminjaman.

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `id` | INT | Primary key, auto increment |
| `user_id` | INT | Foreign key ke `users.id` |
| `loan_date` | DATE | Tanggal pengajuan atau tanggal mulai peminjaman sesuai aturan aplikasi |
| `return_date` | DATE | Rencana tanggal pengembalian |
| `status` | VARCHAR | Status transaksi, misalnya pending, approved, rejected, borrowed, atau returned |
| `created_at` | TIMESTAMP | Waktu transaksi dibuat |

### 6.5 Tabel `loan_details`

Menyimpan rincian barang dalam satu transaksi peminjaman. Satu transaksi dapat berisi lebih dari satu jenis barang.

| Kolom | Tipe Data | Keterangan |
|---|---|---|
| `id` | INT | Primary key, auto increment |
| `loan_id` | INT | Foreign key ke `loans.id` |
| `item_id` | INT | Foreign key ke `items.id` |
| `quantity` | INT | Jumlah barang yang dipinjam |
| `return_condition` | VARCHAR | Kondisi barang saat dikembalikan |

### 6.6 Relasi Antar Tabel

- Satu pengguna dapat membuat banyak transaksi peminjaman.
- Satu transaksi peminjaman memiliki satu atau lebih detail barang.
- Satu barang dapat muncul dalam banyak detail transaksi.
- Satu kategori dapat memiliki banyak barang.

```mermaid
erDiagram
    USERS ||--o{ LOANS : mengajukan
    LOANS ||--|{ LOAN_DETAILS : memiliki
    ITEMS ||--o{ LOAN_DETAILS : dipinjam
    CATEGORIES ||--o{ ITEMS : mengelompokkan

    USERS {
        int id PK
        string name
        string email
        string password
        string role
    }
    CATEGORIES {
        int id PK
        string name
        text description
    }
    ITEMS {
        int id PK
        int category_id FK
        string name
        int stock
        string condition
        text description
    }
    LOANS {
        int id PK
        int user_id FK
        date loan_date
        date return_date
        string status
        timestamp created_at
    }
    LOAN_DETAILS {
        int id PK
        int loan_id FK
        int item_id FK
        int quantity
        string return_condition
    }
```

> Rancangan ini merupakan model awal. Saat implementasi, tentukan secara konsisten apakah kolom `stock` menyimpan stok fisik total atau stok tersedia. Salah satu pendekatan yang disarankan adalah menyimpan stok fisik total dan menghitung stok tersedia berdasarkan jumlah barang yang sedang dipinjam, atau membuat mekanisme reservasi stok yang diperbarui secara transaksional.

## 7. Aturan Bisnis

Aplikasi harus menerapkan aturan berikut.

1. Anggota tidak boleh mengajukan peminjaman dengan jumlah melebihi stok yang tersedia.
2. Pengajuan peminjaman memiliki status awal `pending`.
3. Admin dapat menyetujui atau menolak pengajuan.
4. Stok tersedia harus diperbarui ketika peminjaman disetujui atau mulai diproses, sesuai alur status yang ditetapkan.
5. Stok tersedia dikembalikan ketika barang telah diterima kembali dan proses pengembalian dicatat.
6. Admin harus mencatat kondisi barang ketika pengembalian dilakukan.
7. Anggota hanya boleh melihat dan mengelola pengajuan miliknya sendiri sesuai status yang diizinkan.
8. Anggota tidak boleh mengubah status persetujuan atau pengembalian.
9. Transaksi yang telah selesai tidak boleh dihapus sembarangan.
10. Perubahan stok dan status transaksi harus konsisten meskipun terjadi permintaan secara bersamaan.

## 8. Kebutuhan Keamanan

Aplikasi perlu menerapkan pengamanan dasar berikut.

- **Password hashing:** simpan password menggunakan algoritma hashing password yang sesuai, bukan teks biasa.
- **Authentication:** endpoint privat hanya dapat diakses setelah pengguna berhasil login. Token harus divalidasi pada setiap request yang membutuhkan autentikasi.
- **Authorization:** terapkan Role-Based Access Control (RBAC) untuk membedakan hak akses admin dan anggota.
- **Validasi input:** validasi tipe, panjang, format, dan nilai input dari pengguna.
- **SQL injection prevention:** gunakan ORM atau parameterized query dan hindari menyusun query SQL dari input mentah pengguna.
- **Object-level authorization:** pastikan anggota tidak dapat mengakses atau mengubah transaksi milik anggota lain hanya dengan mengganti ID pada URL atau request body.
- **Secret management:** jangan menyimpan secret key, kredensial database, atau token di dalam kode sumber yang dibagikan.
- **Error handling:** jangan menampilkan detail internal server, query, atau informasi sensitif kepada pengguna.
- **Auditability:** catat aktivitas penting seperti persetujuan, penolakan, dan pengembalian barang.

## 9. Teknologi yang Disarankan

| Komponen | Teknologi |
|---|---|
| Backend | FastAPI |
| Database | MySQL atau MariaDB |
| ORM | SQLAlchemy |
| Frontend | HTML, CSS, dan JavaScript |
| Authentication | OAuth2 Password Flow dengan Bearer Token/JWT |
| API Testing | Postman |
| Database Management | DBeaver |

Teknologi dapat disesuaikan, tetapi disarankan untuk mempertahankan satu stack selama pengerjaan agar fokus pada pemahaman CRUD, database, dan keamanan backend.

## 10. Tahapan Pengerjaan

### Tahap 1 — Database dan CRUD Dasar

- Buat database dan tabel.
- Tentukan primary key, foreign key, constraint, dan relasi.
- Implementasikan CRUD kategori.
- Implementasikan CRUD barang.
- Uji endpoint melalui Postman.

### Tahap 2 — Authentication

- Implementasikan registrasi anggota.
- Implementasikan login.
- Terapkan hashing dan verifikasi password.
- Buat mekanisme penerbitan dan validasi token.

### Tahap 3 — Authorization

- Buat pembatasan endpoint berdasarkan role.
- Pastikan hanya admin yang dapat mengelola inventaris dan pengguna.
- Pastikan anggota hanya dapat mengakses transaksi miliknya sendiri.

### Tahap 4 — Transaksi Peminjaman

- Buat endpoint pengajuan peminjaman.
- Implementasikan persetujuan dan penolakan oleh admin.
- Implementasikan pencatatan pengembalian.
- Pastikan perubahan stok dan status transaksi konsisten.
- Simpan riwayat transaksi.

### Tahap 5 — Pengujian Keamanan

- Uji endpoint tanpa token.
- Uji penggunaan token yang tidak valid atau kedaluwarsa.
- Uji anggota yang mencoba mengakses transaksi anggota lain.
- Uji anggota yang mencoba memanggil endpoint khusus admin.
- Uji input kosong, format salah, nilai negatif, dan jumlah peminjaman yang melebihi stok.
- Uji dua pengajuan yang berusaha meminjam stok terakhir secara bersamaan.

## 11. Kriteria Keberhasilan

Aplikasi dinyatakan memenuhi kebutuhan dasar apabila:

- Admin dapat menambah, melihat, mengubah, dan menghapus data kategori serta inventaris sesuai aturan.
- Anggota dapat melihat barang dan mengajukan peminjaman.
- Admin dapat menyetujui atau menolak pengajuan.
- Proses peminjaman dan pengembalian memperbarui stok secara konsisten.
- Kondisi barang saat dikembalikan dapat dicatat.
- Riwayat transaksi dapat dilihat oleh pihak yang berwenang.
- Endpoint privat terlindungi oleh authentication.
- Hak akses admin dan anggota diterapkan dengan benar.
- Pengguna tidak dapat mengakses data milik pengguna lain tanpa izin.
- Input yang tidak valid ditolak oleh backend.

## 12. Batasan Proyek Versi Awal

Agar proyek tetap terarah, versi awal aplikasi tidak perlu mencakup fitur berikut:

- Pembayaran atau denda otomatis.
- Notifikasi melalui email atau WhatsApp.
- Integrasi dengan sistem akademik kampus.
- Pemindaian barcode atau QR code.
- Analitik penggunaan inventaris yang kompleks.
- Aplikasi mobile khusus.

Fitur tambahan tersebut dapat dipertimbangkan setelah proses CRUD, transaksi, dan keamanan dasar berjalan dengan baik.

## 13. Ringkasan Tantangan Proyek

Proyek ini bukan hanya latihan membuat halaman tambah, lihat, ubah, dan hapus data. Tantangan utamanya adalah memastikan hubungan antar tabel benar, stok tidak menjadi tidak konsisten, alur peminjaman memiliki status yang jelas, serta setiap pengguna hanya dapat melakukan tindakan sesuai hak aksesnya.

Dengan menyelesaikan proyek ini, pengembang dapat berlatih membangun aplikasi web berbasis CRUD sekaligus memahami dasar REST API, relational database, transaction handling, authentication, authorization, validasi, dan pengujian keamanan backend.
