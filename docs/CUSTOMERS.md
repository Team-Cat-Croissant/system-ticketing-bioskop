# Customer & Profile — Yusep

Implementasi berada di branch `feature/customer-management` dan telah digabungkan ke
`main`. Modul ini dapat digunakan tanpa menunggu service cinema, booking, atau payment.
Riwayat commit tetap tersedia pada
[branch fitur](https://github.com/Team-Cat-Croissant/system-ticketing-bioskop/commits/feature/customer-management)
sebagai bukti kontribusi. Review formal tim belum tercatat di
[log kontribusi](CONTRIBUTION_LOG.md).

## Menjalankan demo

Dari root repository dengan virtual environment aktif dan `.env` yang telah diatur:

```bash
python -m scripts.migrate
python -m scripts.demo_customers
```

Demo mencakup create/update customer beserta profil, pencarian, aktif/nonaktif, penolakan
profil ganda, CRUD profil, dan delete customer. Seluruh perubahan demo menggunakan
savepoint pada satu koneksi dan di-rollback sebelum selesai. Nomor sequence PostgreSQL
dapat bertambah walaupun data di-rollback.

## Contoh pemakaian

```python
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.models import ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService

database = Database(Settings.from_env())
customers = CustomerService(database)
profiles = ProfileService(database)

detail = customers.create_with_profile(
    "yusep",
    "yusep@example.com",
    "+6281234567890",
    profile=ProfileData(full_name="Yusep", about="Mahasiswa PBO"),
)
customer_id = detail.customer.id
print(customers.get_detail(customer_id))
print(customers.find_by_email(" YUSEP@EXAMPLE.COM "))
print(customers.search("yus", active=True, limit=20, offset=0))

customers.update_with_profile(
    customer_id,
    "yusep",
    "yusep@example.com",
    "+6281234567890",
    profile=ProfileData(full_name="Yusep", description="Proyek bioskop"),
)
profiles.update(customer_id, ProfileData(full_name="Yusep", about="Profil diperbarui"))
customers.deactivate(customer_id)
customers.activate(customer_id)
```

Contoh ini menyimpan data. Gunakan username/email unik atau jalankan demo untuk mencoba
tanpa menyimpan record. `customers.delete(customer_id)` menghapus customer beserta profil
hanya jika customer belum memiliki riwayat booking.

## Argumen CLI di main.py

`main.py` berperan sebagai entry point: membaca konfigurasi, menjalankan handler, dan
melaporkan error. Definisi action serta argumen bersama berada di `cli/parser.py`, handler
service di `cli/commands.py`, dan serialisasi JSON di `cli/output.py`. Setiap action terhubung
langsung ke handler melalui `argparse.set_defaults`, sehingga tidak ada rantai percabangan
action dalam `main.py`.

Semua operasi customer/profile dapat dijalankan dari terminal. Aktifkan virtual environment
dan jalankan dari root repository. Bentuk perintahnya adalah:

```bash
python -m cinema_ticketing <modul> <action> [argumen]
```

Alias yang setara: `cinema-ticketing ...` dan `python src/cinema_ticketing/main.py ...`.
`--help` pada setiap level menampilkan argumen tanpa memerlukan konfigurasi database:

```bash
python -m cinema_ticketing --help
python -m cinema_ticketing customer --help
python -m cinema_ticketing customer update-with-profile --help
python -m cinema_ticketing profile update --help
python -m cinema_ticketing --check-db
```

`--check-db` dijalankan sendiri, terpisah dari operasi customer/profile. Setiap pemanggilan
operasi tulis menjalankan satu transaksi sesuai kontrak service.

| Modul dan action | Argumen |
|---|---|
| `customer create` | `--username USER --email EMAIL [--phone PHONE]` |
| `customer list` | `[--limit 100] [--offset 0]` |
| `customer get` | `--customer-id ID` |
| `customer detail` | `--customer-id ID` |
| `customer find-email` | `--email EMAIL` |
| `customer search` | `--query TEXT [--active true/false/all] [--limit 100] [--offset 0]` |
| `customer update` | `--customer-id ID --username USER --email EMAIL [--phone PHONE]` |
| `customer delete` | `--customer-id ID` |
| `customer activate` | `--customer-id ID` |
| `customer deactivate` | `--customer-id ID` |
| `customer set-active` | `--customer-id ID --active true/false` |
| `customer create-with-profile` | Argumen create, ditambah field profil opsional |
| `customer update-with-profile` | Argumen update, ditambah field profil opsional |
| `profile create` | `--customer-id ID`, ditambah field profil opsional |
| `profile get` | `--customer-id ID` |
| `profile update` | `--customer-id ID`, ditambah field profil opsional |
| `profile delete` | `--customer-id ID` |

Field profil opsional: `--full-name TEXT`, `--description TEXT`, dan `--about TEXT`.
Gunakan tanda kutip untuk teks yang memiliki spasi. Notasi `[]` dan `true/false/all`
pada tabel adalah penjelasan: pilih satu nilai tanpa mengetik kurung atau slash tersebut.

Contoh membuat customer sekaligus profile:

```bash
python -m cinema_ticketing customer create-with-profile \
  --username yusep --email yusep@example.com --phone +6281234567890 \
  --full-name "Yusep" --description "Proyek bioskop" --about "Mahasiswa PBO"
```

Gunakan `customer.customer_id` dari JSON hasil create untuk operasi berikutnya:

```bash
python -m cinema_ticketing customer detail --customer-id 1
python -m cinema_ticketing customer search --query yus --active true --limit 20 --offset 0
python -m cinema_ticketing profile update --customer-id 1 --full-name "Yusep" --about "PBO"
python -m cinema_ticketing customer deactivate --customer-id 1
```

Update mengganti seluruh field input: `--phone` yang diabaikan mengosongkan nomor lama,
dan field profil yang diabaikan dikosongkan menjadi NULL. `customer update` tanpa profil
tetap mempertahankan profil; perubahan `is_active` hanya melalui action aktif/nonaktif.

Operasi mengeluarkan JSON ke stdout, termasuk datetime ISO 8601, array untuk daftar,
dan `null` bila email tidak ditemukan. Error ditulis ke stderr tanpa traceback atau detail
koneksi sensitif. Exit code: `0` sukses, `1` error domain/konfigurasi/database, `2` kesalahan
argumen CLI. Tanpa argumen, CLI menampilkan bantuan dan keluar dengan kode `0`.

## Kontrak operasi

| Service/operasi | Input dan hasil |
|---|---|
| `CustomerService.create(username, email, phone=None)` | Membuat customer aktif, mengembalikan `Customer` |
| `get(customer_id)` / `list(limit=100, offset=0)` | Baca customer; daftar mencakup aktif dan nonaktif |
| `get_detail(customer_id)` | `CustomerDetail(customer, profile)` melalui LEFT JOIN; profile boleh `None` |
| `find_by_email(email)` | Email dinormalisasi, hasil `Customer` atau `None` |
| `search(query, limit=100, offset=0, active=None)` | Substring username/email tanpa membedakan huruf besar/kecil; `%` dan `_` literal; urutan ID naik |
| `update(customer_id, username, email, phone=None)` | Mengganti seluruh field input; phone `None` menghapus nomor lama |
| `activate` / `deactivate` / `set_active(customer_id, active)` | Mengubah `is_active`, mengembalikan `Customer`; histori/profil tetap tersedia |
| `delete(customer_id)` | Menghapus profil lalu customer dalam satu transaksi, mengembalikan customer yang dihapus |
| `create_with_profile(..., profile=ProfileData(...))` | Membuat customer dan profil secara atomik, hasil `CustomerDetail` |
| `update_with_profile(customer_id, ..., profile=ProfileData(...))` | Mengganti customer dan profil secara atomik; membuat profil bila belum ada |
| `ProfileService.create(customer_id, data)` | Membuat satu profil; duplikat ditolak |
| `ProfileService.get_for_customer(customer_id)` | Mengembalikan profil pelanggan |
| `ProfileService.update(customer_id, data)` | Mengganti seluruh field profil yang diekspos; profil harus sudah ada |
| `ProfileService.delete(customer_id)` | Menghapus profil, customer tetap ada |

Semua operasi `ProfileService` memakai **customer_id**, bukan profile_id. Field opsional
`ProfileData` yang tidak diisi, `None`, atau hanya whitespace disimpan sebagai NULL.
Kolom legacy profil `address`/`birth_date` tetap dipertahankan saat update; API ini hanya
mengubah `full_name`, `description`, dan `about` sesuai ERD.

## Validasi, error, dan transaksi

- Username di-trim, wajib berisi 1–120 karakter; keunikan mengikuti UNIQUE PostgreSQL
  yang membedakan huruf besar/kecil. Tidak ada pembatasan karakter username tambahan.
- Email di-trim, lowercase, maksimum 160 karakter setelah normalisasi dan memakai
  validasi format dasar. Ekspansi karakter Unicode saat lowercase juga diperiksa.
- Telepon opsional dinormalisasi menjadi 8–15 digit dengan awalan `+` opsional.
- Nama lengkap/deskripsi maksimum 120 karakter, about maksimum 200 karakter.
- ID harus integer positif dalam rentang BIGINT. Pencarian wajib berisi teks, maksimum
  160 karakter; limit 1–1000, offset nonnegatif dalam rentang BIGINT, active boolean/None.
- CLI, service, dan repository memakai validator pagination bersama. `list` dan `search`
  menolak input tidak valid melalui `ValidationError` sebelum membuka transaksi service.
  Pemanggilan repository secara langsung juga memakai validator yang sama.
- Input field teks harus berupa string tanpa karakter NUL. Pelanggaran input menghasilkan
  `ValidationError`; data/profil yang diperlukan tetapi tidak tersedia menghasilkan `NotFoundError`.
- Username/email/profil duplikat menghasilkan `ConflictError`. Hapus customer yang memiliki
  booking menghasilkan `ConflictError`, termasuk pemulihan profil yang sempat dihapus dalam transaksi.
- Setiap operasi tulis menguasai satu transaksi. Repository menggunakan koneksi yang sama,
  SQL parameterized, dan tidak commit sendiri. Operasi tulis profil mengunci baris customer
  terlebih dahulu; operasi gabungan mengunci baris yang sama melalui UPDATE customer.
- Semua UPDATE menyertakan `updated_at = NOW()`. Constraint database tetap melindungi
  keunikan, FK, dan relasi customer 1 ↔ 0..1 profile.

Tidak diperlukan migration baru: `is_active` sudah tersedia sejak migration 0001.
`Customer.is_active` kini diekspos pada seluruh query customer. Default dataclass `True`
dipertahankan agar konstruksi model lama tetap kompatibel; pembacaan repository selalu
menggunakan nilai aktual dari database.

## Pengujian dan hasil lokal

Database aplikasi tidak digunakan untuk pengujian. Database terpisah yang dibuat untuk
validasi perubahan ini bernama `cinema_ticketing_yusep_test`.

```bash
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_yusep_test python -m scripts.migrate
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_yusep_test pytest -q
ruff check .
ruff format --check .
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_yusep_test python -m scripts.demo_customers
```

Hasil lokal 26 Oktober 2026 setelah perapian validasi dan tes CLI: **169 tes lulus**,
lint/format lolos; demo sebelumnya telah diverifikasi berhasil.
Customer dan profile pada database tes kembali berjumlah nol setelah tes/demo.
Tes baru mencakup batas field/input, CRUD, pencarian literal/pagination, filter aktif,
profil tunggal, error data tidak ditemukan, konflik update, dan perlindungan histori booking.
Kegagalan CHECK pada penulisan profil diuji melalui service untuk membuktikan rollback
create gabungan, update gabungan, serta update yang membuat profil baru.
Tes CLI mencakup lifecycle customer/profile melalui semua action, serialisasi JSON,
bantuan tanpa database, validasi argumen, exit code, dan penanganan error.
Skenario customer, profil, aktivasi, update, dan penghapusan dipisahkan menjadi tes mandiri
agar kegagalan mudah dilacak. Tes regresi memastikan email Unicode tidak melewati ukuran
kolom setelah lowercase dan pagination ditolak secara konsisten sebelum akses database.

Batas input umum berada di `shared/limits.py`; ukuran field customer/profile berada di
`modules/customers/limits.py`. `shared/validators.py` menyediakan validasi teks, normalisasi
email/telepon, serta pagination yang digunakan ulang oleh lapisan aplikasi.

Fondasi konfigurasi, koneksi/transaksi, runner migration, dan constraint yang sudah ada
ditinjau melalui kode dan suite tes penuh; tidak ada perubahan pada kontrak bersama atau
file migration lama.

## Batas integrasi dengan domain lain

`BookingService` sudah memvalidasi `customers.is_active` sebelum membuat reservasi dan
menolak pelanggan nonaktif. Penonaktifan di modul customer sendiri tidak membatalkan
booking lama atau mengubah payment/tiket. Perilaku ini diuji pada
[integration test booking](../tests/integration/test_bookings.py).

Perubahan nomor migration, kontrak lintas domain, dan review PR tetap dikoordinasikan
melalui [workflow Git](GIT_WORKFLOW.md) serta dicatat di
[log kontribusi](CONTRIBUTION_LOG.md). Penggabungan fitur dilakukan ke `main`; branch
fitur dipertahankan sebagai bukti kontribusi.
