# Gap Analysis: BPMN Sistem Usulan vs Implementasi (Revisi Pasca Sempro)

## Alur BPMN Sistem (2 Aktor / Role)

```
Dokter → Bagian Rekam Medis (Role: Petugas Rekam Medis) → Sistem FP-Growth → Admin (Role: Administrator)
```

### Lane 1: Dokter (Luar Sistem)
1. Menerima dan memeriksa pasien rawat jalan
2. Mendiagnosis penyakit pasien
3. Memberikan hasil diagnosis dan tindakan ke pasien
4. Menyerahkan hasil diagnosis ke bagian rekam medis

### Lane 2: Bagian Rekam Medis (User: `petugas` / Role: `Petugas Rekam Medis`)
1. Menerima hasil diagnosis dari dokter
2. Memeriksa kelengkapan data rekam medis
   - Jika **TIDAK lengkap** → Melengkapi data rekam medis (fitur Edit Rekam Medis)
   - Jika **YA** → Menginput data rekam medis ke sistem (Input Manual / Import Excel)
3. Mengelola Data Master Diagnosis (ICD-10)
4. Menyimpan data rekam medis ke database

### Lane 3: Sistem/Aplikasi (FP-Growth Engine)
1. Preprocessing Data (Pembersihan, Forward-fill tanggal, parsing ICD-10)
2. Transformasi Data (Pembentukan keranjang transaksi tanggal & dokter, One-Hot Encoding)
3. Membangun FP-Tree
4. Menemukan Pola Frequent Itemset (Min. Support)
5. Membentuk Aturan Asosiasi (Min. Confidence & Lift Ratio)
6. Menampilkan hasil pola kombinasi penyakit

### Lane 4: Admin (User: `admin` / Role: `Administrator`)
1. Menjalankan proses algoritma FP-Growth
2. Melihat dan menganalisis hasil Frequent Itemset & Association Rule
3. Melihat visualisasi grafik pola kombinasi penyakit & Top Rules
4. Mencetak laporan PDF & mengunduh export Excel
5. Mengelola data pengguna sistem (Manajemen Pengguna)

---

## Status Fitur & Kesiapan Sistem

| No | Fitur | Status | Detail Implementasi |
|----|-------|--------|---------------------|
| 1 | Multi-User & Role | ✅ Selesai | Otomatis seed 2 akun: `admin` (Administrator) dan `petugas` (Petugas Rekam Medis). Dilengkapi Role-Based Access Control (RBAC). |
| 2 | Login & Autentikasi | ✅ Selesai | Login tervalidasi database, status aktif, serta quick login pill di halaman login. |
| 3 | Input Manual Rekam Medis | ✅ Selesai | Modal form lengkap (Tanggal, Dokter, Diagnosis, Kode ICD-10, No RM, Pasien, JK, Usia) dengan validasi server-side. |
| 4 | Import Excel Rekam Medis | ✅ Selesai | Otomatis parsing tanggal Indonesia, pemisahan multiple kode ICD-10, forward-fill date. |
| 5 | Download Template Excel | ✅ Selesai | Endpoint `/rekam-medis/template` untuk mengunduh template Excel format RSUD Sekayu. |
| 6 | Edit & Hapus Rekam Medis | ✅ Selesai | Modal edit data dan konfirmasi hapus data rekam medis. |
| 7 | Master Diagnosis ICD-10 | ✅ Selesai | CRUD lengkap (Tambah, Edit, Hapus, Cari, Paginasi) untuk kode ICD-10 dan nama penyakit. |
| 8 | Preprocessing Preview | ✅ Selesai | Kartu metrik total record, grup transaksi, dan diagnosis unik sebelum proses FP-Growth. |
| 9 | Algoritma FP-Growth | ✅ Selesai | Asynchronous background worker dengan polling real-time progress bar dan step visualizer. |
| 10 | Frequent Itemset | ✅ Selesai | Tampilan tabel frequent itemset dengan pencarian, paginasi, dan tombol Export Excel. |
| 11 | Association Rule (Hasil) | ✅ Selesai | Menampilkan Antecedent, Consequent, Support, Confidence, Lift Ratio dengan pencarian dan paginasi. |
| 12 | Laporan & Grafik Analisis | ✅ Selesai | Filter rentang tanggal, Chart.js visualisasi Top 5 Rules, Cetak PDF responsif, Export Excel. |
| 13 | Manajemen Pengguna | ✅ Selesai | Tambah, Edit status/role/password, proteksi akun admin utama, dan filter pencarian pengguna. |
