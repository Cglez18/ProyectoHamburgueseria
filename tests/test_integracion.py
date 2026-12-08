"""Pruebas de INTEGRACIÓN: rutas web + reglas de negocio + base de datos SQLite trabajando juntas."""
from datetime import date

from app import create_app
from conftest import crear_pedido, extra_id, producto_id


def ids_en_cocina(cocinero):
    return [p["id"] for p in cocinero.get("/api/pedidos").get_json()["pedidos"]]


def test_CPI01_pedido_llega_a_cocina(admin, cocinero):
    """CP-I01: un pedido confirmado por el administrador aparece en el panel del cocinero como Pendiente."""
    r = crear_pedido(admin)
    assert r.status_code == 201
    pid = r.get_json()["id"]
    pedidos = cocinero.get("/api/pedidos").get_json()["pedidos"]
    assert [p["id"] for p in pedidos] == [pid]
    assert pedidos[0]["estado"] == "Pendiente"
    assert pedidos[0]["folio"] == f"{pid:04d}"


def test_CPI02_total_lo_calcula_el_servidor(admin):
    """CP-I02: el total se calcula con los precios de la base de datos, aunque el navegador mande otro precio."""
    datos = {"forma_pago": "Tarjeta", "productos": [
        {"producto_id": producto_id(admin, "Hamburguesa Clásica"), "cantidad": 2, "termino": "Tres cuartos", "precio": 1},
        {"producto_id": producto_id(admin, "Refresco"), "cantidad": 1, "precio": 1}], "total": 100}
    r = admin.post("/api/pedidos", json=datos)
    assert r.status_code == 201
    assert r.get_json()["total"] == 19500  # $195.00


def test_CPI03_ciclo_completo_de_estados(admin, cocinero):
    """CP-I03: Pendiente -> En preparación -> Listo -> Entregado, con historial de quién hizo cada cambio."""
    pid = crear_pedido(admin).get_json()["id"]
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"}).status_code == 200
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Listo"}).status_code == 200
    assert admin.post(f"/api/pedidos/{pid}/estado", json={"estado": "Entregado"}).status_code == 200
    p = admin.get(f"/api/pedidos/{pid}").get_json()["pedido"]
    assert p["estado"] == "Entregado"
    pasos = [(h["estado_antes"], h["estado_nuevo"], h["usuario"]) for h in p["historial"]]
    assert pasos == [(None, "Pendiente", "admin"), ("Pendiente", "En preparación", "cocinero"),
                     ("En preparación", "Listo", "cocinero"), ("Listo", "Entregado", "admin")]


def test_CPI04_aviso_de_pedido_listo(admin, cocinero):
    """CP-I04: cuando el cocinero marca Listo, el administrador recibe el aviso con el folio."""
    desde = admin.get("/api/avisos").get_json()["ultimo_id"]
    pid = crear_pedido(admin).get_json()["id"]
    cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"})
    assert admin.get(f"/api/avisos?desde={desde}").get_json()["avisos"] == []
    cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Listo"})
    r = admin.get(f"/api/avisos?desde={desde}").get_json()
    assert [a["folio"] for a in r["avisos"]] == [f"{pid:04d}"]
    # el mismo aviso no se repite en la siguiente consulta
    assert admin.get(f"/api/avisos?desde={r['ultimo_id']}").get_json()["avisos"] == []


def test_CPI05_entregado_sale_de_pendientes(admin, cocinero):
    """CP-I05: el pedido entregado ya no aparece en activos, pero sí en el historial."""
    pid = crear_pedido(admin).get_json()["id"]
    for e, c in (("En preparación", cocinero), ("Listo", cocinero), ("Entregado", admin)):
        c.post(f"/api/pedidos/{pid}/estado", json={"estado": e})
    assert pid not in [p["id"] for p in admin.get("/api/pedidos").get_json()["pedidos"]]
    assert pid not in ids_en_cocina(cocinero)
    hist = admin.get("/api/historial").get_json()["pedidos"]
    assert pid in [p["id"] for p in hist]


def _entregar(admin, cocinero, pid):
    for e, c in (("En preparación", cocinero), ("Listo", cocinero), ("Entregado", admin)):
        assert c.post(f"/api/pedidos/{pid}/estado", json={"estado": e}).status_code == 200


def test_CPI06_reportes_de_ventas(admin, cocinero, app):
    """CP-I06: ventas totales, por día, por periodo y por forma de pago coinciden con los pedidos entregados."""
    p1 = crear_pedido(admin).get_json()["id"]                                        # $195 tarjeta
    p2 = crear_pedido(admin, forma_pago="Efectivo", recibido="500").get_json()["id"]  # $195 efectivo
    crear_pedido(admin)                                                              # no entregado
    _entregar(admin, cocinero, p1)
    _entregar(admin, cocinero, p2)
    # Un pedido de otro día, puesto directo en la base para probar el filtro por periodo
    import db as dbmod
    con = dbmod.conectar(app.config["DATABASE"])
    con.execute("UPDATE pedidos SET creado_en = '2026-11-20 13:00:00' WHERE id = ?", (p2,))
    con.commit(); con.close()

    hoy = dbmod.hoy()
    v = admin.get(f"/api/ventas?desde={hoy}&hasta={hoy}").get_json()
    assert v["total_periodo"] == 19500 and v["pedidos_periodo"] == 1
    assert v["total_historico"] == 39000 and v["pedidos_historico"] == 2
    v2 = admin.get(f"/api/ventas?desde=2026-11-01&hasta={hoy}").get_json()
    assert v2["total_periodo"] == 39000
    assert {d["fecha"]: d["total"] for d in v2["por_dia"]} == {"2026-11-20": 19500, hoy: 19500}
    assert {f["forma_pago"]: f["total"] for f in v2["por_forma_pago"]} == {"Efectivo": 19500, "Tarjeta": 19500}


def test_CPI07_persistencia_al_reiniciar_servidor(ruta_db):
    """CP-I07: después de reiniciar la aplicación, los pedidos siguen guardados."""
    app1 = create_app({"TESTING": True, "DATABASE": ruta_db, "SECRET_KEY": "k"})
    c1 = app1.test_client()
    c1.post("/login", data={"usuario": "admin", "password": "admin123"})
    pid = crear_pedido(c1).get_json()["id"]
    del app1, c1
    app2 = create_app({"TESTING": True, "DATABASE": ruta_db, "SECRET_KEY": "k"})
    c2 = app2.test_client()
    c2.post("/login", data={"usuario": "admin", "password": "admin123"})
    assert c2.get(f"/api/pedidos/{pid}").get_json()["pedido"]["total"] == 19500


def test_CPI08_persistencia_al_cerrar_sesion(admin):
    """CP-I08: al cerrar sesión y volver a entrar, los pedidos siguen ahí (RF-12)."""
    pid = crear_pedido(admin).get_json()["id"]
    admin.get("/logout")
    admin.post("/login", data={"usuario": "admin", "password": "admin123"})
    assert pid in [p["id"] for p in admin.get("/api/pedidos").get_json()["pedidos"]]


def test_CPI09_administrar_productos(admin):
    """CP-I09: alta, edición y baja de productos; un producto de baja ya no se puede vender."""
    r = admin.post("/api/productos", json={"nombre": "Hamburguesa Vegana", "categoria": "Hamburguesas",
                                           "precio": "99.50", "descripcion": "Carne de soya"})
    assert r.status_code == 201
    pid = r.get_json()["id"]
    assert any(p["id"] == pid and p["precio"] == 9950 for p in admin.get("/api/menu").get_json()["productos"])
    assert admin.put(f"/api/productos/{pid}", json={"nombre": "Hamburguesa Vegana", "categoria": "Hamburguesas",
                                                    "precio": "105"}).status_code == 200
    assert any(p["id"] == pid and p["precio"] == 10500 for p in admin.get("/api/menu").get_json()["productos"])
    assert admin.delete(f"/api/productos/{pid}", json={}).status_code == 200
    assert all(p["id"] != pid for p in admin.get("/api/menu").get_json()["productos"])
    r = admin.post("/api/pedidos", json={"forma_pago": "Tarjeta", "productos": [{"producto_id": pid, "cantidad": 1}]})
    assert r.status_code == 400


def test_CPI10_validaciones_del_pedido(admin, cocinero):
    """CP-I10: pedidos incompletos o con datos malos se rechazan y NO se guardan."""
    hamb = producto_id(admin, "Hamburguesa Clásica")
    refresco = producto_id(admin, "Refresco")
    casos = [
        {"forma_pago": "Tarjeta", "productos": []},                                            # sin productos
        {"productos": [{"producto_id": refresco, "cantidad": 1}]},                             # sin forma de pago
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": hamb, "cantidad": 1}]},        # sin término
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": refresco, "cantidad": 0}]},    # cantidad 0
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": refresco, "cantidad": 1,
                                                 "extras": [extra_id(admin, "Tocino")]}]},     # extra en bebida
        {"forma_pago": "Tarjeta", "productos": [{"producto_id": hamb, "cantidad": 1, "termino": "Término medio",
                                                 "sin_ingredientes": ["Carne"]}]},             # ingrediente inválido
        {"forma_pago": "Efectivo", "recibido": "50", "productos": [{"producto_id": refresco, "cantidad": 3}]},  # no alcanza
        {"forma_pago": "Efectivo", "productos": [{"producto_id": refresco, "cantidad": 1}]},   # efectivo sin monto
    ]
    for datos in casos:
        r = admin.post("/api/pedidos", json=datos)
        assert r.status_code == 400, datos
        assert r.get_json()["error"]
    assert ids_en_cocina(cocinero) == []


def test_CPI11_no_se_pueden_saltar_estados(admin, cocinero):
    """CP-I11: no se puede pasar de Pendiente a Listo ni repetir un cambio ya hecho."""
    pid = crear_pedido(admin).get_json()["id"]
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Listo"}).status_code == 400
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"}).status_code == 200
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "En preparación"}).status_code == 400
    assert cocinero.post(f"/api/pedidos/{pid}/estado", json={"estado": "Pendiente"}).status_code == 400
    assert cocinero.post("/api/pedidos/99999/estado", json={"estado": "Listo"}).status_code == 404


def test_CPI12_personalizacion_y_dos_tickets(admin):
    """CP-I12: término, extras e ingredientes quitados se guardan, suman al total y salen en los 2 tickets."""
    hamb = producto_id(admin, "Hamburguesa Clásica")
    r = admin.post("/api/pedidos", json={"forma_pago": "Efectivo", "recibido": "250", "cliente": "Luis", "productos": [
        {"producto_id": hamb, "cantidad": 2, "termino": "Bien cocida",
         "extras": [extra_id(admin, "Tocino"), extra_id(admin, "Queso extra")],
         "sin_ingredientes": ["Cebolla"], "notas": "pan sin tostar"}]})
    assert r.status_code == 201
    datos = r.get_json()
    assert datos["total"] == 22000 and datos["cambio"] == 3000   # (85+15+10) x 2 = 220, paga 250
    html = admin.get(f"/ticket/{datos['id']}").get_data(as_text=True)
    assert 'id="ticket-cliente"' in html and 'id="ticket-cocina"' in html
    cocina = html.split('id="ticket-cocina"')[1]
    for texto in ("BIEN COCIDA", "+ Tocino", "+ Queso extra", "SIN CEBOLLA", "pan sin tostar"):
        assert texto in cocina
    assert "$" not in cocina           # la comanda no lleva precios
    assert "$220.00" in html and "$30.00" in html


def test_CPI13_precio_de_combo(admin):
    """CP-I13: el combo se cobra a su precio de paquete."""
    combo = producto_id(admin, "Combo Clásico")
    r = admin.post("/api/pedidos", json={"forma_pago": "Transferencia", "productos": [
        {"producto_id": combo, "cantidad": 1, "termino": "Término medio"}]})
    assert r.status_code == 201 and r.get_json()["total"] == 13000


def test_CPI14_reporte_con_fechas_invalidas(admin):
    """CP-I14: el reporte rechaza fechas mal escritas o un rango al revés."""
    assert admin.get("/api/ventas?desde=2026-12-10&hasta=2026-12-01").status_code == 400
    assert admin.get("/api/ventas?desde=hoy").status_code == 400
    assert admin.get("/api/historial?desde=2026-13-01").status_code == 400


def test_CPI15_orden_de_llegada_en_cocina(admin, cocinero):
    """CP-I15: el cocinero ve los pedidos del más antiguo al más nuevo (RF-07)."""
    ids = [crear_pedido(admin).get_json()["id"] for _ in range(3)]
    assert ids_en_cocina(cocinero) == ids


def test_CPI16_hora_de_mexico_aunque_el_servidor_este_en_utc(admin, monkeypatch):
    """CP-I16: la fecha y hora del pedido son las de México aunque el servidor esté en otra zona (DEF-02)."""
    import time
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    monkeypatch.setenv("TZ", "UTC")
    if hasattr(time, "tzset"):
        time.tzset()
    try:
        pid = crear_pedido(admin).get_json()["id"]
        guardada = admin.get(f"/api/pedidos/{pid}").get_json()["pedido"]["creado_en"]
        mexico = datetime.now(ZoneInfo("America/Mexico_City")).replace(tzinfo=None)
        assert abs(datetime.fromisoformat(guardada) - mexico) < timedelta(minutes=1)
    finally:
        monkeypatch.delenv("TZ")
        if hasattr(time, "tzset"):
            time.tzset()


def test_CPI17_mensaje_claro_en_monto_recibido(admin):
    """CP-I17: si el monto con el que paga el cliente está mal escrito, el mensaje lo dice claramente (DEF-03)."""
    r = crear_pedido(admin, forma_pago="Efectivo", recibido="100.555")
    assert r.status_code == 400
    assert "monto con el que paga" in r.get_json()["error"]
