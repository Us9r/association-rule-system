from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file
from functools import wraps
from models import db, User, RekamMedis, DiagnosisICD10, AturanAsosiasi, FrequentItemset
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import fpgrowth, association_rules
import pandas as pd
from werkzeug.utils import secure_filename
import os
import io
import datetime
from sqlalchemy import func, or_

app = Flask(__name__)


app.config['SECRET_KEY'] = 'rahasia_untuk_flash_messages_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///auto_diagnosa.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Ensure database is created and seeded
with app.app_context():
    db.create_all()
    # Seed initial users if not exists (2 users: Administrator dan Petugas Rekam Medis)
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', password='password123', nama_lengkap='Administrator', role='Administrator', status='Aktif')
        db.session.add(admin)
    if not User.query.filter_by(username='petugas').first():
        petugas = User(username='petugas', password='password123', nama_lengkap='Petugas Rekam Medis', role='Petugas Rekam Medis', status='Aktif')
        db.session.add(petugas)
    db.session.commit()

# ─── Auth Decorator ──────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Silakan login terlebih dahulu.', 'error')
                return redirect(url_for('login'))
            if session.get('role') not in roles:
                flash('Anda tidak memiliki akses ke halaman ini.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.route('/favicon.ico')
def favicon():
    svg_favicon = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#2563EB' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'><path d='M22 12h-4l-3 9L9 3l-3 9H2'/></svg>"""
    from flask import Response
    return Response(svg_favicon, mimetype='image/svg+xml')

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    # Jika sudah login, langsung ke dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            flash('Username dan password wajib diisi.', 'error')
            return render_template('login.html')

        # Validasi dari database
        user = User.query.filter_by(username=username, password=password).first()

        if user:
            if user.status != 'Aktif':
                flash('Akun Anda tidak aktif. Hubungi Administrator.', 'error')
                return render_template('login.html')
            # Simpan info user ke session
            session['user_id']       = user.id
            session['username']      = user.username
            session['nama_lengkap']  = user.nama_lengkap
            session['role']          = user.role
            flash(f'Selamat datang, {user.nama_lengkap}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau password salah.', 'error')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah berhasil logout.', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    total_rekam_medis = RekamMedis.query.count()
    total_diagnosis = DiagnosisICD10.query.count()
    total_aturan = AturanAsosiasi.query.count()
    total_pengguna = User.query.count()
    
    from sqlalchemy import func
    top_diagnosis = db.session.query(
        RekamMedis.diagnosis, 
        func.count(RekamMedis.id).label('total')
    ).group_by(RekamMedis.diagnosis).order_by(func.count(RekamMedis.id).desc()).limit(5).all()

    # Hitung total transaksi unik berdasarkan kunjungan pasien (No. RM & Tanggal)
    rekam_medis_all = RekamMedis.query.all()
    trx_keys = set()
    monthly_dict = {i: 0 for i in range(1, 13)}
    for rm in rekam_medis_all:
        if rm.tanggal:
            t_str = rm.tanggal.strftime('%Y-%m-%d')
            k = f"{rm.no_rm}_{t_str}" if rm.no_rm else f"TRX_{t_str}_{rm.id}"
            trx_keys.add(k)
            monthly_dict[rm.tanggal.month] += 1
            
    total_transaksi = len(trx_keys) if trx_keys else total_rekam_medis
    total_pasien = db.session.query(func.count(func.distinct(RekamMedis.no_rm))).filter(RekamMedis.no_rm.isnot(None)).scalar() or total_transaksi
    monthly_labels = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
    monthly_data = [monthly_dict[i] for i in range(1, 13)]
    
    return render_template('dashboard.html',
        total_rekam_medis=total_rekam_medis,
        total_pasien=total_pasien,
        total_transaksi=total_transaksi,
        total_diagnosis=total_diagnosis,
        total_aturan=total_aturan,
        total_pengguna=total_pengguna,
        top_diagnosis=top_diagnosis,
        monthly_labels=monthly_labels,
        monthly_data=monthly_data
    )

@app.route('/rekam-medis', methods=['GET', 'POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def rekam_medis():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'tambah_manual':
            no_rm = request.form.get('no_rm', '').strip() or None
            tanggal_str = request.form.get('tanggal', '').strip()
            nama_pasien = request.form.get('nama_pasien', '').strip() or None
            jenis_kelamin = request.form.get('jenis_kelamin', '').strip() or None
            usia_str = request.form.get('usia', '').strip()
            dokter = request.form.get('dokter', '').strip() or None
            kode_icd = request.form.get('kode_icd', '').strip() or None
            diagnosis = request.form.get('diagnosis', '').strip()

            if not tanggal_str or not diagnosis:
                flash('Tanggal dan Diagnosis wajib diisi.', 'error')
                return redirect(url_for('rekam_medis'))

            try:
                tanggal_obj = datetime.datetime.strptime(tanggal_str, '%Y-%m-%d').date()
                usia = int(usia_str) if usia_str and usia_str.isdigit() else None
                
                rm_entry = RekamMedis(
                    no_rm=no_rm,
                    tanggal=tanggal_obj,
                    nama_pasien=nama_pasien,
                    jenis_kelamin=jenis_kelamin,
                    usia=usia,
                    dokter=dokter,
                    kode_icd=kode_icd,
                    diagnosis=diagnosis
                )
                db.session.add(rm_entry)

                # Sync ke DiagnosisICD10 jika kode_icd belum ada di tabel diagnosis
                if kode_icd:
                    existing_icd = DiagnosisICD10.query.filter_by(kode=kode_icd).first()
                    if not existing_icd:
                        db.session.add(DiagnosisICD10(kode=kode_icd, nama=diagnosis))

                db.session.commit()
                flash('Data rekam medis berhasil ditambahkan.', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'Gagal menambahkan data: {str(e)}', 'error')
            return redirect(url_for('rekam_medis'))
        
        # Jika bukan tambah_manual, proses sebagai file upload
        if 'file' not in request.files:
            flash('Tidak ada file bagian', 'error')
            return redirect(request.url)
        file = request.files['file']
        if file.filename == '':
            flash('Tidak ada file yang dipilih', 'error')
            return redirect(request.url)
        if file and file.filename.lower().endswith(('.xlsx', '.xls', '.csv')):
            filename = secure_filename(file.filename)
            upload_dir = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            filepath = os.path.join(upload_dir, filename)
            file.save(filepath)
            
            try:
                import re
                from dateutil import parser as dateparser

                if filename.lower().endswith('.csv'):
                    try:
                        df = pd.read_csv(filepath)
                    except:
                        df = pd.read_csv(filepath, sep=';')
                else:
                    df = pd.read_excel(filepath)

                # Skip jika baris pertama adalah duplikat header
                if len(df) > 0:
                    first_col = df.columns[0]
                    first_val = str(df.iloc[0][first_col]).strip().lower()
                    if first_val in [str(first_col).strip().lower(), 'registration no', 'no rm', 'mrn']:
                        df = df.iloc[1:].reset_index(drop=True)

                BULAN_ID = {
                    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'mei': 5, 'jun': 6,
                    'jul': 7, 'agu': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'des': 12
                }

                def parse_date(val):
                    if pd.isna(val) or str(val).strip() == '':
                        return None
                    val = str(val).strip()
                    m = re.match(r'^(\d{1,2})\s+(\w{3})\s+(\d{4})$', val)
                    if m:
                        day, mon_str, year = m.groups()
                        month = BULAN_ID.get(mon_str.lower())
                        if month:
                            return datetime.date(int(year), month, int(day))
                    try:
                        return dateparser.parse(val).date()
                    except:
                        return None

                def parse_icd_codes_from_cell(text):
                    if pd.isna(text) or str(text).strip() == '':
                        return []
                    text = str(text).strip()
                    text = re.sub(r'\s*\(IM\)\s*', ' ', text)
                    parts = re.split(r',\s*(?=[A-Za-z0-9]+\.?\d*\s*[-:])', text)
                    results = []
                    for part in parts:
                        part = part.strip()
                        match = re.match(r'^([A-Za-z0-9]+\.?\d*)\s*[-:]?\s*(.+)', part)
                        if match:
                            code = match.group(1).strip().upper()
                            if code == '11.9':
                                code = 'I11.9'  # Koreksi typo rumah sakit untuk Hypertensive heart disease
                            name = match.group(2).strip()
                            name = re.sub(r'\s*\(.*?\)\s*', ' ', name).strip()
                            name = re.split(r'\s+[+]\s+', name)[0].strip()
                            if code and name:
                                results.append({'kode': code, 'nama': name})
                    return results

                # Handle kolom tanggal jika ada, atau default ke hari ini
                has_date_col = None
                for col in df.columns:
                    if str(col).lower() in ('date/time', 'date', 'tanggal', 'tgl', 'datetime'):
                        has_date_col = col
                        break

                if has_date_col:
                    df['_tanggal_parsed'] = df[has_date_col].apply(parse_date)
                    df['_tanggal_filled'] = df['_tanggal_parsed'].ffill().fillna(datetime.date.today())
                else:
                    df['_tanggal_filled'] = datetime.date.today()

                added_count = 0
                seeded_icd = 0

                for idx, row in df.iterrows():
                    diag_name_raw = row.get('Diagnosis Name', '')
                    assessment_raw = row.get('Assessment/ Diagnosis', '')
                    tanggal = row['_tanggal_filled'] if hasattr(row['_tanggal_filled'], 'year') else datetime.date.today()
                    dokter = str(row.get('Physician', '') or row.get('Dokter', '')).strip()
                    if dokter in ('nan', '', 'NaN', 'None'):
                        dokter = None

                    # Nomor RM per kunjungan pasien / MRN
                    no_rm_val = str(row.get('MRN', '') or row.get('No RM', '') or row.get('No. RM', '') or row.get('Nomor RM', '') or row.get('Registration No', '') or '').strip()
                    if no_rm_val.endswith('.0'):
                        no_rm_val = no_rm_val[:-2]
                    if not no_rm_val or no_rm_val.lower() in ('nan', 'none', 'mrn', 'registration no'):
                        no_rm_val = f"RM-{idx+1:04d}"

                    nama_pasien_val = str(row.get('Nama Pasien', '') or row.get('Nama', '') or '').strip()
                    if not nama_pasien_val or nama_pasien_val in ('nan', 'None'):
                        nama_pasien_val = None

                    jk_val = str(row.get('Jenis Kelamin', '') or row.get('JK', '') or '').strip()
                    if not jk_val or jk_val in ('nan', 'None'):
                        jk_val = None

                    usia_val = row.get('Usia')
                    try:
                        usia_val = int(usia_val) if pd.notna(usia_val) else None
                    except:
                        usia_val = None

                    icd_list = parse_icd_codes_from_cell(diag_name_raw)

                    if not icd_list:
                        assessment = str(assessment_raw).strip()
                        if assessment and assessment not in ('nan', '', 'NaN'):
                            rm = RekamMedis(
                                no_rm=no_rm_val,
                                tanggal=tanggal,
                                nama_pasien=nama_pasien_val,
                                jenis_kelamin=jk_val,
                                usia=usia_val,
                                diagnosis=assessment[:200],
                                kode_icd=None,
                                dokter=dokter
                            )
                            db.session.add(rm)
                            added_count += 1
                        continue

                    for icd in icd_list:
                        existing_icd = DiagnosisICD10.query.filter_by(kode=icd['kode']).first()
                        if not existing_icd:
                            new_icd = DiagnosisICD10(kode=icd['kode'], nama=icd['nama'])
                            db.session.add(new_icd)
                            seeded_icd += 1

                        rm = RekamMedis(
                            no_rm=no_rm_val,
                            tanggal=tanggal,
                            nama_pasien=nama_pasien_val,
                            jenis_kelamin=jk_val,
                            usia=usia_val,
                            diagnosis=icd['nama'],
                            kode_icd=icd['kode'],
                            dokter=dokter
                        )
                        db.session.add(rm)
                        added_count += 1

                db.session.commit()
                flash(f'Berhasil mengimpor {added_count} data rekam medis dan {seeded_icd} kode ICD-10 baru.', 'success')

            except Exception as e:
                db.session.rollback()
                flash(f'Gagal memproses file: {str(e)}', 'error')
            finally:
                if 'filepath' in locals() and os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                    except:
                        pass
            
            return redirect(url_for('rekam_medis'))
        else:
            flash('Format file tidak didukung. Gunakan file Excel (.xlsx, .xls) atau CSV (.csv).', 'error')
            return redirect(request.url)

    # GET method with Search and Pagination
    page = request.args.get('page', 1, type=int)
    search_q = request.args.get('q', '').strip()
    per_page = 10

    query = RekamMedis.query
    if search_q:
        query = query.filter(
            or_(
                RekamMedis.diagnosis.ilike(f'%{search_q}%'),
                RekamMedis.kode_icd.ilike(f'%{search_q}%'),
                RekamMedis.dokter.ilike(f'%{search_q}%'),
                RekamMedis.nama_pasien.ilike(f'%{search_q}%'),
                RekamMedis.no_rm.ilike(f'%{search_q}%')
            )
        )
    query = query.order_by(RekamMedis.tanggal.desc(), RekamMedis.id.desc())
    rekam_medis_paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('rekam_medis.html', rekam_medis=rekam_medis_paginated, search_q=search_q)

@app.route('/rekam-medis/edit/<int:id>', methods=['POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def edit_rekam_medis(id):
    rm = RekamMedis.query.get_or_404(id)
    try:
        no_rm = request.form.get('no_rm', '').strip() or None
        tanggal_str = request.form.get('tanggal', '').strip()
        nama_pasien = request.form.get('nama_pasien', '').strip() or None
        jenis_kelamin = request.form.get('jenis_kelamin', '').strip() or None
        usia_str = request.form.get('usia', '').strip()
        dokter = request.form.get('dokter', '').strip() or None
        kode_icd = request.form.get('kode_icd', '').strip() or None
        diagnosis = request.form.get('diagnosis', '').strip()

        if not tanggal_str or not diagnosis:
            flash('Tanggal dan Diagnosis wajib diisi.', 'error')
            return redirect(url_for('rekam_medis'))

        rm.no_rm = no_rm
        rm.tanggal = datetime.datetime.strptime(tanggal_str, '%Y-%m-%d').date()
        rm.nama_pasien = nama_pasien
        rm.jenis_kelamin = jenis_kelamin
        rm.usia = int(usia_str) if usia_str and usia_str.isdigit() else None
        rm.dokter = dokter
        rm.kode_icd = kode_icd
        rm.diagnosis = diagnosis

        if kode_icd:
            existing_icd = DiagnosisICD10.query.filter_by(kode=kode_icd).first()
            if not existing_icd:
                db.session.add(DiagnosisICD10(kode=kode_icd, nama=diagnosis))

        db.session.commit()
        flash('Data rekam medis berhasil diperbarui.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Gagal memperbarui data: {str(e)}', 'error')
    return redirect(url_for('rekam_medis'))

@app.route('/rekam-medis/delete/<int:id>', methods=['POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def delete_rekam_medis(id):
    rm = RekamMedis.query.get_or_404(id)
    try:
        db.session.delete(rm)
        db.session.commit()
        flash('Data rekam medis berhasil dihapus.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Gagal menghapus data: {str(e)}', 'error')
    return redirect(url_for('rekam_medis'))

@app.route('/rekam-medis/template')
@role_required('Administrator', 'Petugas Rekam Medis')
def download_template_rekam_medis():
    sample_data = [
        {
            'Date/Time': '01 Okt 2025',
            'Physician': 'dr. Agustian Dwi Putra, Sp.PD',
            'Assessment/ Diagnosis': 'Diabetes Melitus tipe 2 dan Hipertensi',
            'Diagnosis Name': 'E11.9 - Non-insulin-dependent diabetes mellitus without complications, I10 - Essential (primary) hypertension',
            'Subjective': 'Pasien kontrol rutin',
            'Objective': 'TD: 130/80 mmHg, GDS: 140 mg/dL',
            'Planning': 'Terapi dilanjutkan'
        },
        {
            'Date/Time': '02 Okt 2025',
            'Physician': 'dr. Budi Santoso, Sp.A',
            'Assessment/ Diagnosis': 'ISPA',
            'Diagnosis Name': 'J06.9 - Acute upper respiratory infection, unspecified',
            'Subjective': 'Batuk pilek sejak 2 hari',
            'Objective': 'Suhu 37.8 C',
            'Planning': 'Obat simptomatik'
        }
    ]
    df_template = pd.DataFrame(sample_data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_template.to_excel(writer, index=False, sheet_name='Rekam Medis')
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name='Template_Data_Rekam_Medis.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
@app.route('/diagnosis', methods=['GET', 'POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def diagnosis():
    if request.method == 'POST':
        kode = request.form.get('kode', '').strip()
        nama = request.form.get('nama', '').strip()
        if kode and nama:
            try:
                new_diag = DiagnosisICD10(kode=kode, nama=nama)
                db.session.add(new_diag)
                db.session.commit()
                flash('Diagnosis ICD-10 berhasil ditambahkan.', 'success')
            except Exception as e:
                db.session.rollback()
                flash('Gagal menambahkan diagnosis. Pastikan kode unik.', 'error')
        else:
            flash('Kode ICD-10 dan Nama Penyakit wajib diisi.', 'error')
        return redirect(url_for('diagnosis'))
        
    page = request.args.get('page', 1, type=int)
    search_q = request.args.get('q', '').strip()
    query = DiagnosisICD10.query
    if search_q:
        query = query.filter(
            or_(
                DiagnosisICD10.kode.ilike(f'%{search_q}%'),
                DiagnosisICD10.nama.ilike(f'%{search_q}%')
            )
        )
    query = query.order_by(DiagnosisICD10.kode.asc())
    items = query.paginate(page=page, per_page=10, error_out=False)
    return render_template('diagnosis.html', diagnosis=items, search_q=search_q)

@app.route('/diagnosis/edit/<int:id>', methods=['POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def edit_diagnosis(id):
    item = DiagnosisICD10.query.get_or_404(id)
    kode = request.form.get('kode', '').strip()
    nama = request.form.get('nama', '').strip()
    if kode and nama:
        try:
            item.kode = kode
            item.nama = nama
            db.session.commit()
            flash('Diagnosis berhasil diperbarui.', 'success')
        except Exception as e:
            db.session.rollback()
            flash('Gagal memperbarui diagnosis. Pastikan kode unik.', 'error')
    else:
        flash('Kode dan Nama tidak boleh kosong.', 'error')
    return redirect(url_for('diagnosis'))

@app.route('/diagnosis/delete/<int:id>', methods=['POST'])
@role_required('Administrator', 'Petugas Rekam Medis')
def delete_diagnosis(id):
    item = DiagnosisICD10.query.get_or_404(id)
    try:
        db.session.delete(item)
        db.session.commit()
        flash('Diagnosis berhasil dihapus.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Gagal menghapus diagnosis: {str(e)}', 'error')
    return redirect(url_for('diagnosis'))

@app.route('/fp-growth')
@role_required('Administrator')
def fp_growth():
    # Kumpulkan statistik dataset untuk Preprocessing Preview
    rekam_medis_all = RekamMedis.query.all()
    total_records = len(rekam_medis_all)
    
    # Hitung transaksi per kunjungan pasien (No. RM & Tanggal) dan unique items
    transactions_dict = {}
    unique_items = set()
    
    for rm in rekam_medis_all:
        tanggal_str = rm.tanggal.strftime('%Y-%m-%d') if rm.tanggal else 'unknown'
        if rm.no_rm:
            key = f"{rm.no_rm}_{tanggal_str}"
        else:
            key = f"TRX_{tanggal_str}_{rm.id}"

        if key not in transactions_dict:
            transactions_dict[key] = []
        
        if rm.kode_icd and rm.diagnosis:
            item = f"{rm.kode_icd} - {rm.diagnosis[:35]}"
        elif rm.kode_icd:
            item = rm.kode_icd
        else:
            item = rm.diagnosis[:40]

        if item and item not in transactions_dict[key]:
            transactions_dict[key].append(item)
            unique_items.add(item)
        
    total_transactions = len(transactions_dict)
    total_unique_items = len(unique_items)
    
    return render_template('fp_growth.html', 
                           total_records=total_records, 
                           total_transactions=total_transactions,
                           total_unique_items=total_unique_items)

import threading
import time
from flask import jsonify

fp_growth_tasks = {}

def fp_growth_worker(task_id, min_support, min_confidence, app_context):
    with app_context:
        try:
            fp_growth_tasks[task_id]['step'] = 1
            fp_growth_tasks[task_id]['message'] = 'Inisialisasi data rekam medis'
            fp_growth_tasks[task_id]['progress'] = 10
            
            # Ambil data rekam medis
            rekam_medis_all = RekamMedis.query.all()
            if not rekam_medis_all:
                fp_growth_tasks[task_id]['status'] = 'error'
                fp_growth_tasks[task_id]['message'] = 'Data rekam medis kosong.'
                return

            time.sleep(0.4) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['progress'] = 20
            fp_growth_tasks[task_id]['message'] = 'Membentuk keranjang transaksi pasien'
            
            transactions_dict = {}
            for rm in rekam_medis_all:
                tanggal_str = rm.tanggal.strftime('%Y-%m-%d') if rm.tanggal else 'unknown'
                if rm.no_rm:
                    key = f"{rm.no_rm}_{tanggal_str}"
                else:
                    key = f"TRX_{tanggal_str}_{rm.id}"

                if key not in transactions_dict:
                    transactions_dict[key] = []

                if rm.kode_icd and rm.diagnosis:
                    item = f"{rm.kode_icd} - {rm.diagnosis[:35]}"
                elif rm.kode_icd:
                    item = rm.kode_icd
                else:
                    item = rm.diagnosis[:40]

                if item and item not in transactions_dict[key]:
                    transactions_dict[key].append(item)

            transactions = list(transactions_dict.values())
            
            if len(transactions) < 2:
                fp_growth_tasks[task_id]['status'] = 'error'
                fp_growth_tasks[task_id]['message'] = 'Data transaksi terlalu sedikit.'
                return
                
            time.sleep(0.4) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['step'] = 2
            fp_growth_tasks[task_id]['message'] = 'Membangun FP-Tree (One-Hot Encoding)'
            fp_growth_tasks[task_id]['progress'] = 30
            
            te = TransactionEncoder()
            te_ary = te.fit(transactions).transform(transactions)
            df = pd.DataFrame(te_ary, columns=te.columns_)
            
            time.sleep(0.5) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['step'] = 3
            fp_growth_tasks[task_id]['message'] = 'Mining Frequent Pattern'
            fp_growth_tasks[task_id]['progress'] = 50
            
            frequent_itemsets = fpgrowth(df, min_support=min_support, use_colnames=True)
            
            if frequent_itemsets.empty:
                fp_growth_tasks[task_id]['status'] = 'error'
                fp_growth_tasks[task_id]['message'] = f'Tidak ditemukan itemsets pada minimum support {min_support*100:.2f}%. Silakan turunkan nilai Minimum Support.'
                return
                
            time.sleep(0.4) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['step'] = 4
            fp_growth_tasks[task_id]['message'] = 'Membangun Association Rule'
            fp_growth_tasks[task_id]['progress'] = 75
            
            rules = association_rules(frequent_itemsets, metric="confidence", min_threshold=min_confidence, num_itemsets=len(frequent_itemsets))
            
            if rules.empty:
                fp_growth_tasks[task_id]['status'] = 'error'
                fp_growth_tasks[task_id]['message'] = f'Tidak ditemukan aturan asosiasi pada minimum confidence {min_confidence*100:.2f}%. Silakan turunkan nilai Minimum Confidence.'
                return
                
            time.sleep(0.4) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['step'] = 5
            fp_growth_tasks[task_id]['message'] = 'Menyimpan aturan ke database'
            fp_growth_tasks[task_id]['progress'] = 85
            
            db.session.query(AturanAsosiasi).delete()
            
            # Save Frequent Itemsets to Database
            db.session.query(FrequentItemset).delete()
            itemset_list = []
            
            total_trx = len(transactions)
            
            for index, row in frequent_itemsets.iterrows():
                itemset_str = ", ".join(list(row['itemsets']))
                freq_item = FrequentItemset(
                    itemset=itemset_str,
                    support=row['support'],
                    jumlah_transaksi=int(round(row['support'] * total_trx))
                )
                itemset_list.append(freq_item)
                
            db.session.bulk_save_objects(itemset_list)
            
            from datetime import date
            today = date.today()
            periode_awal = min(rm.tanggal for rm in rekam_medis_all)
            periode_akhir = max(rm.tanggal for rm in rekam_medis_all)
            
            aturan_list = []
            for index, row in rules.iterrows():
                antecedent = ", ".join(list(row['antecedents']))
                consequent = ", ".join(list(row['consequents']))
                aturan = AturanAsosiasi(
                    antecedent=antecedent,
                    consequent=consequent,
                    support=row['support'],
                    confidence=row['confidence'] * 100,
                    lift_ratio=row['lift'],
                    periode_awal=periode_awal,
                    periode_akhir=periode_akhir
                )
                aturan_list.append(aturan)
                
            db.session.bulk_save_objects(aturan_list)
            db.session.commit()
            
            time.sleep(0.3) # Artificial delay for smooth UX
            fp_growth_tasks[task_id]['progress'] = 100
            fp_growth_tasks[task_id]['message'] = 'Selesai'
            fp_growth_tasks[task_id]['status'] = 'completed'
            
        except Exception as e:
            db.session.rollback()
            fp_growth_tasks[task_id]['status'] = 'error'
            fp_growth_tasks[task_id]['message'] = f'Error: {str(e)}'

@app.route('/api/run-fp-growth', methods=['POST'])
@role_required('Administrator')
def api_run_fp_growth():
    try:
        min_support = float(request.form.get('min_support', 0.8)) / 100.0
    except (TypeError, ValueError):
        min_support = 0.008

    try:
        min_confidence = float(request.form.get('min_confidence', 20)) / 100.0
    except (TypeError, ValueError):
        min_confidence = 0.20
    
    # Check if a task is already running for this user
    task_id = str(session.get('user_id', 'guest'))
    if task_id in fp_growth_tasks and fp_growth_tasks[task_id]['status'] == 'running':
        return jsonify({'task_id': task_id, 'status': 'already_running'})
        
    fp_growth_tasks[task_id] = {
        'status': 'running',
        'progress': 0,
        'step': 0,
        'message': 'Memulai proses...'
    }
    
    # Gunakan app_context agar thread bisa akses DB
    app_context = app.app_context()
    t = threading.Thread(target=fp_growth_worker, args=(task_id, min_support, min_confidence, app_context))
    t.start()
    
    return jsonify({'task_id': task_id, 'status': 'started'})

@app.route('/api/fp-growth-status/<task_id>', methods=['GET'])
@role_required('Administrator')
def api_fp_growth_status(task_id):
    task = fp_growth_tasks.get(task_id)
    if not task:
        return jsonify({'status': 'not_found'})
    return jsonify(task)

@app.route('/frequent-itemset')
@role_required('Administrator')
def frequent_itemset():
    page = request.args.get('page', 1, type=int)
    search_q = request.args.get('q', '').strip()
    query = FrequentItemset.query
    if search_q:
        query = query.filter(FrequentItemset.itemset.ilike(f'%{search_q}%'))
    query = query.order_by(FrequentItemset.support.desc())
    itemsets = query.paginate(page=page, per_page=20, error_out=False)
    return render_template('frequent_itemset.html', itemsets=itemsets, search_q=search_q)

@app.route('/export-frequent-itemset')
@role_required('Administrator')
def export_frequent_itemset():
    search_q = request.args.get('q', '').strip()
    query = FrequentItemset.query
    if search_q:
        query = query.filter(FrequentItemset.itemset.ilike(f'%{search_q}%'))
    itemsets = query.order_by(FrequentItemset.support.desc()).all()
    
    data = []
    for idx, item in enumerate(itemsets, start=1):
        data.append({
            'No': idx,
            'Itemset (Penyakit)': item.itemset,
            'Support': round(item.support, 4),
            'Support (%)': f"{round(item.support * 100, 2)}%",
            'Jumlah Transaksi': item.jumlah_transaksi
        })
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Frequent Itemsets')
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name='Laporan_Frequent_Itemset.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@app.route('/hasil')
@role_required('Administrator')
def hasil():
    page = request.args.get('page', 1, type=int)
    search_q = request.args.get('q', '').strip()
    query = AturanAsosiasi.query
    if search_q:
        query = query.filter(
            or_(
                AturanAsosiasi.antecedent.ilike(f'%{search_q}%'),
                AturanAsosiasi.consequent.ilike(f'%{search_q}%')
            )
        )
    query = query.order_by(AturanAsosiasi.confidence.desc())
    aturan_paginated = query.paginate(page=page, per_page=25, error_out=False)
    return render_template('hasil.html', aturan=aturan_paginated, search_q=search_q)

@app.route('/laporan')
@role_required('Administrator')
def laporan():
    aturan_list = AturanAsosiasi.query.order_by(AturanAsosiasi.confidence.desc()).all()
    # Menyiapkan data untuk chart (Top 5 rules)
    top_rules = aturan_list[:5] if len(aturan_list) >= 5 else aturan_list
    chart_labels = [f"{r.antecedent} => {r.consequent}" for r in top_rules]
    chart_data = [r.confidence for r in top_rules]
    
    return render_template('laporan.html', 
                           aturan=aturan_list, 
                           chart_labels=chart_labels, 
                           chart_data=chart_data)

@app.route('/export-excel')
@role_required('Administrator')
def export_excel():
    aturan_list = AturanAsosiasi.query.order_by(AturanAsosiasi.confidence.desc()).all()
    
    data = []
    for idx, r in enumerate(aturan_list, start=1):
        data.append({
            'No': idx,
            'Antecedent (X)': r.antecedent,
            'Consequent (Y)': r.consequent,
            'Support': round(r.support, 4),
            'Confidence (%)': round(r.confidence, 2),
            'Lift Ratio': round(r.lift_ratio, 4)
        })
        
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Aturan Asosiasi')
    output.seek(0)
    
    return send_file(
        output,
        as_attachment=True,
        download_name='Laporan_Asosiasi_Penyakit.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@app.route('/pengguna', methods=['GET', 'POST'])
@role_required('Administrator')
def pengguna():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        nama_lengkap = request.form.get('nama_lengkap', '').strip()
        role = request.form.get('role', '').strip()
        if username and password and nama_lengkap and role:
            try:
                new_user = User(username=username, password=password, nama_lengkap=nama_lengkap, role=role, status='Aktif')
                db.session.add(new_user)
                db.session.commit()
                flash('Pengguna baru berhasil ditambahkan.', 'success')
            except Exception as e:
                db.session.rollback()
                flash('Gagal menambahkan pengguna. Username mungkin sudah ada.', 'error')
        else:
            flash('Semua field wajib diisi.', 'error')
        return redirect(url_for('pengguna'))
        
    search_q = request.args.get('q', '').strip()
    query = User.query
    if search_q:
        query = query.filter(
            or_(
                User.username.ilike(f'%{search_q}%'),
                User.nama_lengkap.ilike(f'%{search_q}%'),
                User.role.ilike(f'%{search_q}%')
            )
        )
    users = query.all()
    return render_template('pengguna.html', users=users, search_q=search_q)

@app.route('/pengguna/edit/<int:id>', methods=['POST'])
@role_required('Administrator')
def edit_pengguna(id):
    user = User.query.get_or_404(id)
    nama_lengkap = request.form.get('nama_lengkap', '').strip()
    role = request.form.get('role', '').strip()
    status = request.form.get('status', 'Aktif').strip()
    password = request.form.get('password', '').strip()
    
    if nama_lengkap and role:
        try:
            user.nama_lengkap = nama_lengkap
            # Jika user adalah 'admin', jangan biarkan role atau status diubah menjadi non-admin atau non-aktif
            if user.username == 'admin':
                user.role = 'Administrator'
                user.status = 'Aktif'
            else:
                user.role = role
                user.status = status
            
            if password:
                user.password = password
                
            db.session.commit()
            flash('Data pengguna berhasil diperbarui.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Gagal memperbarui pengguna: {str(e)}', 'error')
    else:
        flash('Nama lengkap dan role tidak boleh kosong.', 'error')
    return redirect(url_for('pengguna'))

@app.route('/pengguna/delete/<int:id>', methods=['POST'])
@role_required('Administrator')
def delete_pengguna(id):
    user = User.query.get_or_404(id)
    if user.username == 'admin':
        flash('Tidak dapat menghapus admin utama.', 'error')
    else:
        try:
            db.session.delete(user)
            db.session.commit()
            flash('Pengguna berhasil dihapus.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Gagal menghapus pengguna: {str(e)}', 'error')
    return redirect(url_for('pengguna'))

if __name__ == '__main__':
    app.run(debug=True, port=5001)
