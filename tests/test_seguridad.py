"""Pruebas de SEGURIDAD: sesiones, permisos por rol, inyección, XSS y datos manipulados."""
import sqlite3

from conftest import crear_pedido, producto_id

RUTAS_API_ADMIN = [("GET", "/api/menu"), ("GET", "/api/productos"), ("GET", "/api/ventas"),
                   ("GET", "/api/historial"), ("GET", "/api/avisos")]


def test_CPS01_sin_sesion_no_hay_acceso(anonimo):
    """CP-S01: sin iniciar sesión, las páginas mandan al login y las APIs responden 401."""
    for ruta in ("/admin", "/cocina", "/ticket/1"):
        r = anonimo.get(ruta)
        assert r.status_code == 302 and r.location.endswith("/login"), ruta
    for metodo, ruta in RUTAS_API_ADMIN + [("GET", "/api/pedidos")]:
        assert anonimo.open(ruta, method=metodo).status_code == 401, ruta
    assert anonimo.post("/api/pedidos", json={}).status_code == 401


def test_CPS02_cocinero_no_entra_a_funciones_de_admin(cocinero):
    """CP-S02: el cocinero no puede abrir el panel ni las funciones del administrador."""
    assert cocinero.get("/admin").status_code == 403
    assert cocinero.get("/ticket/1").status_code == 403
    for metodo, ruta in RUTAS_API_ADMIN:
        assert cocinero.open(ruta, method=metodo).status_code == 403, ruta
    assert cocinero.post("/api/productos", json={"nombre": "X", "categoria": "Bebidas", "precio": "1"}).status_code == 403
    assert cocinero.post("/api/pedidos", json={"forma_pago": "Tarjeta", "productos": []}).status_code == 403


def test_CPS03_cada_rol_solo_hace_sus_cambios(admin, cocinero):
    """CP-S03: el admin no puede marcar Listo ni enviar a parrilla; el cocinero no puede entregar."""
    assert admin.get("/cocina").status_code == 403
    pid = crear_pedido(admin).get_json()["id"]
    assert admin.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"}).status_code == 403
    cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"})
    assert admin.post(f"/api/pedidos/{pid}/estado", json={"estado": "Listo"}).status_code == 403
    cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Listo"})
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Entregado"}).status_code == 403


def test_CPS04_login_incorrecto_e_inyeccion_sql(anonimo):
    """CP-S04: contraseña incorrecta o inyección SQL no permiten entrar; el mensaje no dice qué falló."""
    intentos = [("admin", "mala"), ("noexiste", "admin123"), ("admin' --", "x"),
                ("' OR '1'='1", "' OR '1'='1"), ("", "")]
    for usuario, password in intentos:
        r = anonimo.post("/login", data={"usuario": usuario, "password": password})
        assert r.status_code == 401
        assert "Usuario o contraseña incorrectos." in r.get_data(as_text=True)
        assert anonimo.get("/api/pedidos").status_code == 401


def test_CPS05_contrasenas_cifradas(app):
    """CP-S05: las contraseñas se guardan cifradas (hash), nunca en texto plano."""
    con = sqlite3.connect(app.config["DATABASE"])
    filas = con.execute("SELECT usuario, password_hash FROM usuarios").fetchall()
    con.close()
    for usuario, h in filas:
        assert h not in ("admin123", "cocina123")
        assert h.startswith(("scrypt:", "pbkdf2:"))


def test_CPS06_cerrar_sesion(admin):
    """CP-S06: después de cerrar sesión ya no se puede usar el panel ni las APIs."""
    assert admin.get("/admin").status_code == 200
    admin.get("/logout")
    assert admin.get("/admin").status_code == 302
    assert admin.get("/api/pedidos").status_code == 401


def test_CPS07_xss_en_nombre_del_cliente(admin):
    """CP-S07: un nombre con código HTML se guarda como texto y en el ticket aparece escapado."""
    ataque = '<script>alert("x")</script>'
    pid = crear_pedido(admin, cliente=ataque).get_json()["id"]
    html = admin.get(f"/ticket/{pid}").get_data(as_text=True)
    assert ataque not in html
    assert "&lt;script&gt;" in html


def test_CPS08_cabeceras_de_seguridad(admin):
    """CP-S08: las respuestas llevan cabeceras que bloquean scripts externos, iframes y caché del panel."""
    r = admin.get("/admin")
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Cache-Control"] == "no-store"
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_CPS09_peticiones_que_no_son_json(admin):
    """CP-S09: las operaciones que cambian datos solo aceptan JSON (protección básica contra CSRF)."""
    r = admin.post("/api/pedidos", data={"forma_pago": "Tarjeta"})
    assert r.status_code == 415
    r = admin.post("/api/pedidos/1/estado", data="estado=Listo", content_type="application/x-www-form-urlencoded")
    assert r.status_code == 415


def test_CPS10_datos_manipulados(admin):
    """CP-S10: datos fuera de lo permitido (enviados a mano) se rechazan con 400, nunca con error 500."""
    refresco = producto_id(admin, "Refresco")
    pedidos_malos = [
        {"forma_pago": "Bitcoin", "productos": [{"producto_id": refresco, "cantidad": 1}]},
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": refresco, "cantidad": 999}]},
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": 99999, "cantidad": 1}]},
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": "1; DROP TABLE pedidos", "cantidad": 1}]},
        {"forma_pago": "Tarjeta", "productos": "no soy lista"},
        {"forma_pago": "Efectivo", "recibido": "inf", "productos": [{"producto_id": refresco, "cantidad": 1}]},
        {"forma_pago": "Efectivo", "recibido": "-100", "productos": [{"producto_id": refresco, "cantidad": 1}]},
    ]
    for datos in pedidos_malos:
        r = admin.post("/api/pedidos", json=datos)
        assert r.status_code == 400, (datos, r.status_code)
    productos_malos = [
        {"nombre": "X", "categoria": "Bebidas", "precio": "-5"},
        {"nombre": "X", "categoria": "Bebidas", "precio": "0"},
        {"nombre": "X", "categoria": "Bebidas", "precio": "abc"},
        {"nombre": "X", "categoria": "Bebidas", "precio": "inf"},
        {"nombre": "", "categoria": "Bebidas", "precio": "10"},
        {"nombre": "X", "categoria": "Postres", "precio": "10"},
        {"nombre": "X" * 61, "categoria": "Bebidas", "precio": "10"},
    ]
    for datos in productos_malos:
        r = admin.post("/api/productos", json=datos)
        assert r.status_code == 400, (datos, r.status_code)
    assert admin.post("/api/pedidos", data="[1,2]", content_type="application/json").status_code == 400
