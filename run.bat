@echo off
setlocal enabledelayedexpansion

:: Pastikan bekerja di direktori tempat script ini berada
cd /d "%~dp0"

title Sistem Pola Kombinasi Penyakit - RSUD Sekayu

echo =========================================================
echo   SISTEM POLA KOMBINASI PENYAKIT - RSUD SEKAYU
echo   Data Mining Algoritma FP-Growth
echo =========================================================
echo.

:: 1. Cek apakah file dijalankan langsung dari dalam zip (belum diekstrak)
if not exist "app.py" (
    echo [ERROR] File app.py tidak ditemukan!
    echo Kemungkinan folder ZIP belum diekstrak.
    echo.
    echo SOLUSI:
    echo 1. Klik kanan pada file auto-diagnosa-siap-pakai.zip
    echo 2. Pilih "Extract All..." (Ekstrak Semua)
    echo 3. Buka folder hasil ekstrak, lalu jalankan run.bat kembali.
    echo.
    goto :end_pause
)

:: 2. Deteksi perintah Python di laptop
set "PY_CMD="
where python >nul 2>&1
if %errorlevel% equ 0 (
    set "PY_CMD=python"
) else (
    where py >nul 2>&1
    if %errorlevel% equ 0 (
        set "PY_CMD=py"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python tidak terdeteksi di laptop ini!
    echo.
    echo SOLUSI:
    echo 1. Download Python dari https://www.python.org/downloads/
    echo 2. Saat menginstall, WAJIB CENTANG "Add python.exe to PATH"
    echo 3. Setelah selesai, jalankan kembali run.bat ini.
    echo.
    goto :end_pause
)

echo [1/3] Python terdeteksi: %PY_CMD%
%PY_CMD% --version

:: 3. Setup Virtual Environment
if not exist "venv\Scripts\activate.bat" (
    echo [2/3] Menyiapkan Virtual Environment (venv)...
    if exist "venv" rd /s /q "venv" >nul 2>&1
    %PY_CMD% -m venv venv
    if not exist "venv\Scripts\activate.bat" (
        echo [ERROR] Gagal membuat virtual environment.
        echo Mencoba menjalankan langsung dengan Python sistem...
        set "ENV_PY=%PY_CMD%"
    ) else (
        set "ENV_PY=venv\Scripts\python.exe"
    )
) else (
    set "ENV_PY=venv\Scripts\python.exe"
)

:: 4. Cek Library Flask & Dependencies
echo [3/3] Memeriksa library dependencies...
%ENV_PY% -c "import flask, pandas, mlxtend" >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo Library belum lengkap. Menginstall library sekarang...
    echo (Pastikan laptop terhubung ke internet)...
    echo.
    if exist "venv\Scripts\pip.exe" (
        venv\Scripts\pip.exe install -r requirements.txt
    ) else (
        %PY_CMD% -m pip install -r requirements.txt
    )
    if %errorlevel% neq 0 (
        echo.
        echo [PERINGATAN] Instalasi via requirements.txt mengalami kendala.
        echo Menginstall paket inti secara langsung...
        if exist "venv\Scripts\pip.exe" (
            venv\Scripts\pip.exe install Flask Flask-SQLAlchemy pandas openpyxl mlxtend python-dateutil
        ) else (
            %PY_CMD% -m pip install Flask Flask-SQLAlchemy pandas openpyxl mlxtend python-dateutil
        )
    )
)

:: 5. Menjalankan Server Flask
echo.
echo =========================================================
echo   APLIKASI SEDANG BERJALAN!
echo   Akses di browser: http://127.0.0.1:5001
echo   (JANGAN TUTUP JENDELA HITAM INI SELAMA APLIKASI DIGUNAKAN)
echo =========================================================
echo.

:: Buka browser otomatis setelah 2 detik
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:5001"

%ENV_PY% app.py

:end_pause
echo.
echo =========================================================
echo Server berhenti atau terjadi kendala di atas.
echo Tekan tombol apa saja untuk menutup jendela ini...
echo =========================================================
pause >nul
