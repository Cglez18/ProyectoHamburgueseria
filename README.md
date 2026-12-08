# Hamburguesería La Brasa – Control de pedidos

Aplicación web para registrar pedidos de una hamburguesería, mandarlos a cocina y llevar el control de las ventas.
Tiene dos paneles: **Administrador** y **Cocinero**.

## Cómo correrla (rápido)

Necesitas **Python 3.10 o más nuevo**.

- **Windows:** doble clic en `iniciar_windows.bat`
- **Mac / Linux:** `./iniciar_mac_linux.sh`

O a mano:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abre **http://localhost:5000**

| Usuario | Contraseña | Panel |
|---|---|---|
| admin | admin123 | Administrador |
| cocinero | cocina123 | Cocinero |

Para usar el panel de cocina desde otro dispositivo (celular o tablet) conectado a la misma red Wi-Fi,
abre `http://IP-DE-LA-COMPUTADORA:5000` (la IP se ve con `ipconfig` en Windows o `ifconfig` en Mac/Linux).

## Pruebas

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium      # solo para las pruebas de sistema
python -m pytest tests -v                   # todas
python -m pytest tests/test_unidad.py -v    # solo unidad
python tests/herramientas/cobertura.py      # cobertura de logic.py (caja blanca)
```

## Estructura

```
app.py            rutas web y API (Flask)
logic.py          reglas de negocio: totales, cambio, estados, validaciones
db.py             base de datos SQLite (tablas y datos iniciales)
templates/        páginas HTML
static/           estilos (css) y código del navegador (js)
tests/            pruebas automáticas (unidad, integración, seguridad, sistema)
evidencias/       resultados y capturas de las pruebas
instance/         aquí se crea la base de datos hamburgueseria.db (no se sube a git)
```

Ver el **Manual de instalación, despliegue y operación** para publicarla en internet.
