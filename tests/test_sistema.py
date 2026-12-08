"""Pruebas de SISTEMA (caja negra) con un navegador real (Chrome) controlado por Playwright.

Se levanta el servidor de verdad y se usan DOS navegadores a la vez: uno del administrador y otro del cocinero.
Cada paso guarda una captura de pantalla como evidencia en evidencias/<ronda>/capturas/.
Requiere: pip install playwright  y  python -m playwright install chromium  (o Google Chrome instalado).
"""
import os
import threading
import time

import pytest
from werkzeug.serving import make_server

from app import create_app

pw = pytest.importorskip("playwright.sync_api")

RONDA = os.environ.get("RONDA", "manual")
CAPTURAS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidencias", RONDA, "capturas")
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    ruta = str(tmp_path_factory.mktemp("sistema") / "sistema.db")
    app = create_app({"DATABASE": ruta, "SECRET_KEY": "sistema"})
    srv = make_server("127.0.0.1", 0, app, threaded=True)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture(scope="module")
def navegador():
    os.makedirs(CAPTURAS, exist_ok=True)
    p = pw.sync_playwright().start()
    kwargs = {"executable_path": CHROME} if os.path.exists(CHROME) else {}
    b = p.chromium.launch(**kwargs)
    yield b
    b.close()
    p.stop()


def captura(page, nombre):
    page.screenshot(path=os.path.join(CAPTURAS, nombre + ".png"), full_page=False)


def entrar(navegador, servidor, usuario, password, viewport=None):
    ctx = navegador.new_context(viewport=viewport or {"width": 1366, "height": 800}, locale="es-MX")
    page = ctx.new_page()
    page.goto(servidor + "/login")
    page.fill("#usuario", usuario)
    page.fill("#password", password)
    page.click("#btn-entrar")
    return ctx, page


def test_CPSIS01_login_por_rol(navegador, servidor):
    """CP-SIS01: cada usuario entra a su propio panel."""
    ctx = navegador.new_context(viewport={"width": 1366, "height": 800})
    page = ctx.new_page()
    page.goto(servidor + "/")
    page.wait_for_selector("#btn-entrar")
    captura(page, "01_login")
    ctx.close()
    ctx, page = entrar(navegador, servidor, "admin", "admin123")
    page.wait_for_selector("#tab-nuevo")
    assert page.url.endswith("/admin")
    page.wait_for_selector(".producto")
    captura(page, "02_panel_admin")
    ctx.close()
    ctx, page = entrar(navegador, servidor, "cocinero", "cocina123")
    page.wait_for_selector("#col-pendientes")
    assert page.url.endswith("/cocina")
    captura(page, "03_panel_cocina_vacio")
    ctx.close()


def test_CPSIS02_login_incorrecto(navegador, servidor):
    """CP-SIS02: con contraseña incorrecta se muestra un mensaje y no se entra."""
    ctx, page = entrar(navegador, servidor, "admin", "equivocada")
    assert page.inner_text("#error-login") == "Usuario o contraseña incorrectos."
    assert "/login" in page.url
    captura(page, "04_login_incorrecto")
    ctx.close()


def test_CPSIS03_validaciones_en_pantalla(navegador, servidor):
    """CP-SIS03: el sistema avisa si falta el término de la carne o la forma de pago."""
    ctx, page = entrar(navegador, servidor, "admin", "admin123")
    page.click("#btn-confirmar")
    assert "al menos un producto" in page.inner_text("#error-pedido")
    page.click('button[data-producto="Hamburguesa Clásica"]')
    page.click("#btn-modal-agregar")
    assert "término" in page.inner_text("#error-modal")
    captura(page, "05_validacion_termino")
    page.check('input[name="termino"][value="Tres cuartos"]')
    page.click("#btn-modal-agregar")
    page.click("#btn-confirmar")
    assert "forma de pago" in page.inner_text("#error-pedido")
    captura(page, "06_validacion_forma_pago")
    ctx.close()


def test_CPSIS04_ciclo_completo_admin_y_cocina(navegador, servidor):
    """CP-SIS04: ciclo completo con dos navegadores: registrar, cobrar, imprimir, preparar, avisar y entregar."""
    ctx_a, admin = entrar(navegador, servidor, "admin", "admin123")
    ctx_c, cocina = entrar(navegador, servidor, "cocinero", "cocina123")
    admin.wait_for_selector(".producto")

    # 1. Armar pedido: Hamburguesa BBQ término medio + tocino, sin cebolla, x2  y  papas
    admin.click('button[data-producto="Hamburguesa BBQ"]')
    admin.check('input[name="termino"][value="Término medio"]')
    admin.locator("#opc-extras label", has_text="Tocino").locator("input").check()
    admin.locator("#opc-sin label", has_text="Sin cebolla").locator("input").check()
    admin.fill("#modal-notas", "salsa aparte")
    admin.fill("#modal-cantidad", "2")
    captura(admin, "07_personalizar_hamburguesa")
    admin.click("#btn-modal-agregar")
    admin.click('button.cat-btn:has-text("Complementos")')
    admin.click('button[data-producto="Papas a la francesa"]')
    admin.fill("#cliente", "Mariana")
    admin.check('input[name="pago"][value="Efectivo"]')
    admin.fill("#recibido", "300")
    # (105 + 15) x 2 + 40 = 280 ; paga 300 -> cambio 20
    assert admin.inner_text("#total") == "$280.00"
    assert admin.inner_text("#cambio") == "$20.00"
    captura(admin, "08_pedido_armado")

    # 2. Confirmar: se abre la ventana con los 2 tickets
    with ctx_a.expect_page() as nueva:
        admin.click("#btn-confirmar")
    ticket = nueva.value
    ticket.wait_for_selector("#ticket-cocina")
    assert "SIN CEBOLLA" in ticket.inner_text("#ticket-cocina")
    assert "$280.00" in ticket.inner_text("#ticket-cliente")
    captura(ticket, "09_dos_tickets")
    ticket.close()

    # 3. El cocinero lo ve en pendientes (se actualiza solo, máx. 3 s)
    inicio = time.time()
    tarjeta = cocina.locator("#col-pendientes .tarjeta").first
    tarjeta.wait_for(timeout=6000)
    assert time.time() - inicio <= 5
    assert "Término medio" in tarjeta.inner_text()
    captura(cocina, "10_cocina_recibe_pedido")

    # 4. Enviar a parrilla y marcar listo
    cocina.click("#col-pendientes button[data-accion=parrilla]")
    cocina.locator("#col-parrilla .tarjeta").first.wait_for()
    captura(cocina, "11_en_parrilla")
    admin.click("#tab-activos")
    admin.locator(".tarjeta .estado", has_text="En preparación").wait_for(timeout=6000)
    cocina.click("#col-parrilla button[data-accion=listo]")
    marca = time.time()

    # 5. El administrador recibe el aviso en máximo 5 segundos
    aviso = admin.locator(".toast.aviso")
    aviso.first.wait_for(timeout=6000)
    assert time.time() - marca <= 5
    assert "listo para entregar" in aviso.first.inner_text()
    admin.locator("button[data-accion=entregar]").wait_for()
    captura(admin, "12_aviso_pedido_listo")

    # 6. Entregar: sale de la lista de activos
    admin.click("button[data-accion=entregar]")
    admin.locator(".vacia", has_text="No hay pedidos activos").wait_for(timeout=6000)
    captura(admin, "13_pedido_entregado")

    # 7. Aparece en ventas del día
    admin.click("#tab-ventas")
    admin.locator("#k-periodo", has_text="$280.00").wait_for(timeout=6000)
    admin.locator("#tabla-historial td", has_text="Entregado").wait_for()
    captura(admin, "14_ventas_del_dia")
    admin.locator("#tabla-historial button", has_text="Ver").first.click()
    admin.locator("#detalle-contenido td", has_text="Listo → Entregado").wait_for()
    captura(admin, "15_trazabilidad")
    ctx_a.close()
    ctx_c.close()


def test_CPSIS05_productos_desde_pantalla(navegador, servidor):
    """CP-SIS05: dar de alta un producto desde el panel y que aparezca en el menú; precio inválido muestra error."""
    ctx, page = entrar(navegador, servidor, "admin", "admin123")
    page.click("#tab-productos")
    page.fill("#prod-nombre", "Limonada")
    page.select_option("#prod-categoria", "Bebidas")
    page.fill("#prod-precio", "-3")
    page.click("#btn-guardar-producto")
    page.locator("#error-producto", has_text="mayor a cero").wait_for()
    captura(page, "16_producto_precio_invalido")
    page.fill("#prod-precio", "30")
    page.click("#btn-guardar-producto")
    page.locator("#tabla-productos td", has_text="Limonada").wait_for()
    captura(page, "17_producto_agregado")
    page.click("#tab-nuevo")
    page.click('button.cat-btn:has-text("Bebidas")')
    page.locator('button[data-producto="Limonada"]').wait_for()
    ctx.close()


def test_CPSIS06_cerrar_sesion_y_regresar(navegador, servidor):
    """CP-SIS06: después de cerrar sesión, volver con el botón Atrás no muestra el panel."""
    ctx, page = entrar(navegador, servidor, "admin", "admin123")
    page.wait_for_selector("#tab-nuevo")
    page.click("#btn-salir")
    page.wait_for_selector("#btn-entrar")
    page.go_back()
    page.wait_for_load_state()
    assert "/login" in page.url or page.locator("#btn-entrar").count() == 1
    page.goto(servidor + "/admin")
    assert "/login" in page.url
    ctx.close()


def test_CPSIS07_cocina_en_celular(navegador, servidor):
    """CP-SIS07: el panel de cocina se puede usar desde un celular (pantalla de 390 px)."""
    ctx_a, admin = entrar(navegador, servidor, "admin", "admin123")
    admin.wait_for_selector(".producto")
    admin.click('button[data-producto="Hamburguesa Doble"]')
    admin.check('input[name="termino"][value="Bien cocida"]')
    admin.click("#btn-modal-agregar")
    admin.check('input[name="pago"][value="Tarjeta"]')
    with ctx_a.expect_page() as nueva:
        admin.click("#btn-confirmar")
    nueva.value.close()
    ctx_c, cel = entrar(navegador, servidor, "cocinero", "cocina123", viewport={"width": 390, "height": 844})
    cel.locator("#col-pendientes .tarjeta").first.wait_for(timeout=6000)
    ancho = cel.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"la página se sale de la pantalla ({ancho}px)"
    captura(cel, "18_cocina_celular")
    ctx_a.close()
    ctx_c.close()
