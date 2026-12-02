from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    nama_lengkap = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50), nullable=False) # Administrator, Petugas Rekam Medis
    status = db.Column(db.String(20), default='Aktif')
    created_at = db.Column(db.DateTime, default=datetime.now)

class RekamMedis(db.Model):
    __tablename__ = 'rekam_medis'
    id = db.Column(db.Integer, primary_key=True)
    no_rm = db.Column(db.String(20), nullable=True)         # bisa kosong di data Excel
    tanggal = db.Column(db.Date, nullable=False)
    nama_pasien = db.Column(db.String(100), nullable=True)  # opsional
    jenis_kelamin = db.Column(db.String(20), nullable=True) # opsional
    usia = db.Column(db.Integer, nullable=True)             # opsional
    diagnosis = db.Column(db.Text, nullable=False)          # Nama penyakit (assessment/ICD name)
    kode_icd = db.Column(db.String(20), nullable=True)      # kode ICD-10 jika ada
    dokter = db.Column(db.String(150), nullable=True)       # Nama dokter dari kolom Physician
    created_at = db.Column(db.DateTime, default=datetime.now)

class DiagnosisICD10(db.Model):
    __tablename__ = 'diagnosis_icd10'
    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

class AturanAsosiasi(db.Model):
    __tablename__ = 'aturan_asosiasi'
    id = db.Column(db.Integer, primary_key=True)
    antecedent = db.Column(db.Text, nullable=False)
    consequent = db.Column(db.Text, nullable=False)
    support = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    lift_ratio = db.Column(db.Float, nullable=False)
    periode_awal = db.Column(db.Date, nullable=False)
    periode_akhir = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

class FrequentItemset(db.Model):
    __tablename__ = 'frequent_itemset'
    id = db.Column(db.Integer, primary_key=True)
    itemset = db.Column(db.Text, nullable=False)
    support = db.Column(db.Float, nullable=False)
    jumlah_transaksi = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
