#!/bin/bash
echo "==================================================="
echo "  Menjalankan Sistem Pola Kombinasi Penyakit"
echo "  RSUD Sekayu - Data Mining FP-Growth"
echo "==================================================="
echo ""

if [ ! -d "venv" ]; then
    echo "[1/3] Membuat Virtual Environment (venv)..."
    python3 -m venv venv
    echo "[2/3] Menginstall library..."
    source venv/bin/activate
    pip install -r requirements.txt
else
    echo "[1/2] Mengaktifkan Virtual Environment..."
    source venv/bin/activate
fi

echo "[2/2] Menjalankan server Flask..."
echo "Aplikasi berjalan di: http://127.0.0.1:5001"
echo ""

open http://127.0.0.1:5001 2>/dev/null || xdg-open http://127.0.0.1:5001 2>/dev/null &
python3 app.py
