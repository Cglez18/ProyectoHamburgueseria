@echo off
cd /d %~dp0
if not exist .venv (
  echo Creando entorno virtual...
  python -m venv .venv
)
call .venv\Scripts\activate
pip install -r requirements.txt
echo.
echo Abre en el navegador:  http://localhost:5000
echo Usuarios: admin / admin123   y   cocinero / cocina123
echo.
python app.py
pause
