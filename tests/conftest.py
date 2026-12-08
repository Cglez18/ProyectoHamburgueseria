import os
import sys
import tempfile

import pytest

# La app crea una base de datos al importarse: la mandamos a una carpeta temporal
_TMP = tempfile.mkdtemp(prefix="hamb_test_")
os.environ.setdefault("HAMBURGUESERIA_DB", os.path.join(_TMP, "import.db"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402


@pytest.fixture
def ruta_db(tmp_path):
    return str(tmp_path / "prueba.db")


@pytest.fixture
def app(ruta_db):
    return create_app({"TESTING": True, "DATABASE": ruta_db, "SECRET_KEY": "clave-de-prueba"})


def _login(app, usuario, password):
    c = app.test_client()
    r = c.post("/login", data={"usuario": usuario, "password": password})
    assert r.status_code == 302, "no se pudo iniciar sesión"
    return c


@pytest.fixture
def admin(app):
    return _login(app, "admin", "admin123")


@pytest.fixture
def cocinero(app):
    return _login(app, "cocinero", "cocina123")


@pytest.fixture
def anonimo(app):
    return app.test_client()


def producto_id(cliente, nombre):
    menu = cliente.get("/api/menu").get_json()
    return next(p["id"] for p in menu["productos"] if p["nombre"] == nombre)


def extra_id(cliente, nombre):
    menu = cliente.get("/api/menu").get_json()
    return next(e["id"] for e in menu["extras"] if e["nombre"] == nombre)


def crear_pedido(admin_client, **cambios):
    """Pedido de ejemplo: 2 Hamburguesas Clásicas + 1 Refresco = $195, pago con tarjeta."""
    datos = {
        "cliente": "Ana",
        "forma_pago": "Tarjeta",
        "productos": [
            {"producto_id": producto_id(admin_client, "Hamburguesa Clásica"), "cantidad": 2, "termino": "Término medio"},
            {"producto_id": producto_id(admin_client, "Refresco"), "cantidad": 1},
        ],
    }
    datos.update(cambios)
    return admin_client.post("/api/pedidos", json=datos)
