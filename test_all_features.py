from app import app, db, User, RekamMedis, DiagnosisICD10, AturanAsosiasi, FrequentItemset
import datetime

def test_all():
    client = app.test_client()

    print("=== TEST 1: Database & Seeded Users ===")
    with app.app_context():
        users = User.query.all()
        print(f"Total Users: {len(users)}")
        for u in users:
            print(f" - {u.username} ({u.role})")
        assert any(u.username == 'admin' and u.role == 'Administrator' for u in users), "Admin missing!"
        assert any(u.username == 'petugas' and u.role == 'Petugas Rekam Medis' for u in users), "Petugas missing!"
    print("✓ Users correctly seeded (Admin & Petugas Rekam Medis)!\n")

    print("=== TEST 2: Authentication & Sessions ===")
    # Login Petugas
    res = client.post('/login', data={'username': 'petugas', 'password': 'password123'}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Petugas Rekam Medis" in res.data
    print("✓ Petugas Rekam Medis login successful!")

    # Petugas checks Rekam Medis & Diagnosis
    res = client.get('/rekam-medis')
    assert res.status_code == 200
    assert b"Data Rekam Medis" in res.data
    print("✓ Petugas can access /rekam-medis")

    res = client.get('/diagnosis')
    assert res.status_code == 200
    assert b"Data Diagnosis Penyakit" in res.data
    print("✓ Petugas can access /diagnosis")

    # Petugas tries to access FP-Growth (Should be blocked)
    res = client.get('/fp-growth', follow_redirects=True)
    assert b"tidak memiliki akses" in res.data
    print("✓ Petugas correctly restricted from /fp-growth")

    # Petugas tries to access Pengguna (Should be blocked)
    res = client.get('/pengguna', follow_redirects=True)
    assert b"tidak memiliki akses" in res.data
    print("✓ Petugas correctly restricted from /pengguna")

    # Logout
    res = client.get('/logout', follow_redirects=True)
    assert b"berhasil logout" in res.data
    print("✓ Logout successful\n")

    print("=== TEST 3: CRUD Rekam Medis ===")
    # Login Petugas
    client.post('/login', data={'username': 'petugas', 'password': 'password123'})
    
    # Tambah data manual
    res = client.post('/rekam-medis', data={
        'action': 'tambah_manual',
        'no_rm': 'RM-TEST-99',
        'tanggal': '2025-10-15',
        'dokter': 'dr. Test Sp.PD',
        'kode_icd': 'Z99.9',
        'diagnosis': 'Penyakit Uji Coba Manual',
        'nama_pasien': 'Pasien Uji',
        'jenis_kelamin': 'L',
        'usia': '35'
    }, follow_redirects=True)
    assert b"Data rekam medis berhasil ditambahkan" in res.data
    print("✓ Tambah manual rekam medis successful")

    # Verify in DB and get ID
    with app.app_context():
        rm_test = RekamMedis.query.filter_by(no_rm='RM-TEST-99').first()
        assert rm_test is not None
        test_id = rm_test.id
        assert rm_test.diagnosis == 'Penyakit Uji Coba Manual'
        print(f"✓ Found created record in DB with ID: {test_id}")

    # Edit data
    res = client.post(f'/rekam-medis/edit/{test_id}', data={
        'no_rm': 'RM-TEST-99-REV',
        'tanggal': '2025-10-16',
        'dokter': 'dr. Test Sp.PD Revised',
        'kode_icd': 'Z99.9',
        'diagnosis': 'Penyakit Uji Coba Revised',
        'nama_pasien': 'Pasien Uji Rev',
        'jenis_kelamin': 'L',
        'usia': '36'
    }, follow_redirects=True)
    assert b"berhasil diperbarui" in res.data
    print("✓ Edit rekam medis successful")

    # Search data
    res = client.get('/rekam-medis?q=Revised')
    assert b"RM-TEST-99-REV" in res.data
    print("✓ Search rekam medis successful")

    # Download template excel
    res = client.get('/rekam-medis/template')
    assert res.status_code == 200
    assert res.headers['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    print("✓ Download template rekam medis successful")

    # Delete test record
    res = client.post(f'/rekam-medis/delete/{test_id}', follow_redirects=True)
    assert b"berhasil dihapus" in res.data
    with app.app_context():
        assert RekamMedis.query.filter_by(no_rm='RM-TEST-99-REV').first() is None
    print("✓ Delete rekam medis successful\n")

    print("=== TEST 4: CRUD Diagnosis Master ===")
    res = client.post('/diagnosis', data={'kode': 'TEST.01', 'nama': 'Diagnosis Master Test'}, follow_redirects=True)
    assert b"berhasil ditambahkan" in res.data
    print("✓ Tambah master diagnosis successful")

    with app.app_context():
        diag_item = DiagnosisICD10.query.filter_by(kode='TEST.01').first()
        assert diag_item is not None
        diag_id = diag_item.id

    # Edit diagnosis
    res = client.post(f'/diagnosis/edit/{diag_id}', data={'kode': 'TEST.01B', 'nama': 'Diagnosis Master Test Rev'}, follow_redirects=True)
    assert b"berhasil diperbarui" in res.data
    print("✓ Edit master diagnosis successful")

    # Search diagnosis
    res = client.get('/diagnosis?q=TEST.01B')
    assert b"TEST.01B" in res.data
    print("✓ Search diagnosis successful")

    # Delete diagnosis
    res = client.post(f'/diagnosis/delete/{diag_id}', follow_redirects=True)
    assert b"berhasil dihapus" in res.data
    print("✓ Delete master diagnosis successful\n")

    client.get('/logout')

    print("=== TEST 5: Admin Workflow & FP-Growth ===")
    client.post('/login', data={'username': 'admin', 'password': 'password123'})
    
    # Admin dashboard
    res = client.get('/dashboard')
    assert res.status_code == 200
    assert b"Total Transaksi" in res.data
    print("✓ Admin dashboard loaded with dynamic stats")

    # FP-growth page
    res = client.get('/fp-growth')
    assert res.status_code == 200
    assert b"Total Record Dataset" in res.data
    assert b"Grup Transaksi" in res.data
    print("✓ FP-growth preprocessing page loaded with stats cards")

    # Frequent Itemset page & export
    res = client.get('/frequent-itemset')
    assert res.status_code == 200
    assert b"Frequent Itemset" in res.data
    res = client.get('/export-frequent-itemset')
    assert res.status_code == 200
    assert res.headers['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    print("✓ Frequent itemset & excel export verified")

    # Hasil Association Rules
    res = client.get('/hasil')
    assert res.status_code == 200
    assert b"Hasil Association Rule" in res.data
    print("✓ Association rule hasil page verified")

    # Laporan & Export
    res = client.get('/laporan')
    assert res.status_code == 200
    assert b"Laporan Hasil Analisis" in res.data
    res = client.get('/export-excel')
    assert res.status_code == 200
    assert res.headers['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    print("✓ Laporan & Association Excel export verified")

    # Manajemen Pengguna
    res = client.get('/pengguna')
    assert res.status_code == 200
    assert b"Manajemen Pengguna" in res.data
    assert b"admin" in res.data
    assert b"petugas" in res.data
    print("✓ User management page verified")

    print("\nALL TESTS PASSED SUCCESSFULLY! EVERYTHING IS 100% WORKING.")

if __name__ == '__main__':
    test_all()

