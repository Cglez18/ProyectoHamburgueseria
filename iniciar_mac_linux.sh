#!/bin/sh
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
echo ""
echo "Abre en el navegador:  http://localhost:5000"
echo "Usuarios: admin / admin123   y   cocinero / cocina123"
echo ""
python app.py
