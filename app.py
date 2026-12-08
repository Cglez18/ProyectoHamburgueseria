"""Aplicación web para administrar pedidos de una hamburguesería.

Ejecutar:  python app.py      (abre http://localhost:5000)
"""
import json
import os
import secrets
from datetime import date, timedelta  # noqa: F401
from functools import wraps

from flask import (Flask, abort, g, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

import db
import logic
from logic import ErrorValidacion

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _secret_key(instance_dir):
    """Usa SECRET_KEY del entorno o genera una y la guarda, para que las sesiones
    sigan siendo válidas aunque se reinicie el servidor."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    ruta = os.path.join(instance_dir, "secret_key")
    if not os.path.exists(ruta):
        with open(ruta, "w") as f:
            f.write(secrets.token_hex(32))
    with open(ruta) as f:
        return f.read().strip()


def create_app(config=None):
    app = Flask(__name__)
    instance_dir = os.path.join(BASE_DIR, "instance")
    os.makedirs(instance_dir, exist_ok=True)
    app.config.update(
        DATABASE=os.environ.get("HAMBURGUESERIA_DB", os.path.join(instance_dir, "hamburgueseria.db")),
        NOMBRE_NEGOCIO=os.environ.get("NOMBRE_NEGOCIO", "Hamburguesería La Brasa"),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_AS_ASCII=False,
    )
    if config:
        app.config.update(config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _secret_key(instance_dir)

    db.inicializar(app.config["DATABASE"])
    registrar_rutas(app)
    return app


# --------------------------------------------------------------------------- utilidades

def get_db():
    if "db" not in g:
        from flask import current_app
        g.db = db.conectar(current_app.config["DATABASE"])
    return g.db


def usuario_actual():
    if "usuario_id" not in session:
        return None
    return {"id": session["usuario_id"], "usuario": session["usuario"],
            "nombre": session["nombre"], "rol": session["rol"]}


def pagina_con_rol(rol):
    """Protege una página HTML: sin sesión -> login; rol incorrecto -> 403."""
    def deco(f):
        @wraps(f)
        def envoltura(*a, **kw):
            u = usuario_actual()
            if not u:
                return redirect(url_for("login"))
            if rol and u["rol"] not in (rol if isinstance(rol, tuple) else (rol,)):
                return render_template("error.html", codigo=403,
                                       mensaje="No tienes permiso para ver esta página."), 403
            return f(*a, **kw)
        return envoltura
    return deco


def api_con_rol(*roles):
    """Protege un endpoint JSON: sin sesión -> 401; rol incorrecto -> 403."""
    def deco(f):
        @wraps(f)
        def envoltura(*a, **kw):
            u = usuario_actual()
            if not u:
                return jsonify(error="Tu sesión terminó. Vuelve a iniciar sesión."), 401
            if roles and u["rol"] not in roles:
                return jsonify(error="No tienes permiso para esta operación."), 403
            if request.method in ("POST", "PUT", "DELETE") and not request.is_json:
                return jsonify(error="La petición debe enviarse en formato JSON."), 415
            return f(*a, **kw)
        return envoltura
    return deco


def datos_json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ErrorValidacion("Datos inválidos.")
    return data


def texto(valor, campo, maximo, obligatorio=False):
    if valor is None:
        valor = ""
    if not isinstance(valor, str):
        raise ErrorValidacion(f"El campo {campo} no es válido.")
    valor = valor.strip()
    if obligatorio and not valor:
        raise ErrorValidacion(f"El campo {campo} es obligatorio.")
    if len(valor) > maximo:
        raise ErrorValidacion(f"El campo {campo} admite máximo {maximo} caracteres.")
    return valor


def fecha_param(nombre, defecto):
    valor = request.args.get(nombre) or defecto
    try:
        return date.fromisoformat(valor).isoformat()
    except ValueError:
        raise ErrorValidacion(f"La fecha '{nombre}' no es válida (usa AAAA-MM-DD).")


def pedido_a_dict(con, fila, con_historial=False):
    p = dict(fila)
    p["folio"] = f"{p['id']:04d}"
    detalle = con.execute("SELECT * FROM pedido_detalle WHERE pedido_id = ? ORDER BY id", (p["id"],)).fetchall()
    p["productos"] = []
    for d in detalle:
        d = dict(d)
        d["extras"] = json.loads(d["extras"])
        d["sin_ingredientes"] = json.loads(d["sin_ingredientes"])
        p["productos"].append(d)
    if con_historial:
        p["historial"] = [dict(h) for h in con.execute(
            "SELECT estado_antes, estado_nuevo, usuario, fecha FROM pedido_historial WHERE pedido_id = ? ORDER BY id",
            (p["id"],)).fetchall()]
    return p


def producto_desde_datos(data):
    nombre = texto(data.get("nombre"), "nombre", 60, obligatorio=True)
    categoria = data.get("categoria")
    if categoria not in logic.CATEGORIAS:
        raise ErrorValidacion("Selecciona una categoría válida.")
    precio = logic.validar_precio(logic.pesos_a_centavos(data.get("precio")))
    descripcion = texto(data.get("descripcion"), "descripción", 120)
    requiere_termino = 1 if data.get("requiere_termino") else 0
    return nombre, categoria, precio, descripcion, requiere_termino


# --------------------------------------------------------------------------- rutas

def registrar_rutas(app):

    @app.teardown_appcontext
    def cerrar_db(_exc):
        con = g.pop("db", None)
        if con is not None:
            con.close()

    @app.after_request
    def cabeceras_seguridad(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; frame-ancestors 'none'")
        if not request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(ErrorValidacion)
    def error_validacion(e):
        return jsonify(error=str(e)), 400

    @app.errorhandler(PermissionError)
    def error_permiso(e):
        return jsonify(error=str(e)), 403

    @app.errorhandler(404)
    def no_encontrado(e):
        if request.path.startswith("/api/"):
            return jsonify(error="No encontrado."), 404
        return render_template("error.html", codigo=404, mensaje="La página no existe."), 404

    @app.errorhandler(500)
    def error_interno(e):
        if request.path.startswith("/api/"):
            return jsonify(error="Ocurrió un error en el servidor. Intenta de nuevo."), 500
        return render_template("error.html", codigo=500, mensaje="Ocurrió un error en el servidor."), 500

    @app.context_processor
    def globales():
        return {"negocio": app.config["NOMBRE_NEGOCIO"], "usuario": usuario_actual()}

    # ---------------------------------------------------------------- sesión (RF-01)
    @app.route("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="favicon.svg"))

    @app.route("/")
    def inicio():
        u = usuario_actual()
        if not u:
            return redirect(url_for("login"))
        return redirect(url_for("panel_admin" if u["rol"] == "admin" else "panel_cocina"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            usuario = (request.form.get("usuario") or "").strip()
            password = request.form.get("password") or ""
            fila = get_db().execute("SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()
            if fila and check_password_hash(fila["password_hash"], password):
                session.clear()
                session.permanent = True
                session.update(usuario_id=fila["id"], usuario=fila["usuario"],
                               nombre=fila["nombre"], rol=fila["rol"])
                return redirect(url_for("inicio"))
            error = "Usuario o contraseña incorrectos."
        return render_template("login.html", error=error), (401 if error else 200)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/admin")
    @pagina_con_rol("admin")
    def panel_admin():
        return render_template("admin.html")

    @app.route("/cocina")
    @pagina_con_rol("cocinero")
    def panel_cocina():
        return render_template("cocina.html")

    # ---------------------------------------------------------------- menú y productos (RF-02, RP-01)
    @app.route("/api/menu")
    @api_con_rol("admin")
    def api_menu():
        con = get_db()
        productos = [dict(p) for p in con.execute(
            "SELECT * FROM productos WHERE activo = 1 ORDER BY categoria, nombre").fetchall()]
        extras = [dict(e) for e in con.execute(
            "SELECT * FROM extras WHERE activo = 1 ORDER BY nombre").fetchall()]
        return jsonify(categorias=logic.CATEGORIAS, productos=productos, extras=extras,
                       terminos=logic.TERMINOS, ingredientes=logic.INGREDIENTES_QUITABLES,
                       formas_pago=logic.FORMAS_PAGO)

    @app.route("/api/productos", methods=["GET", "POST"])
    @api_con_rol("admin")
    def api_productos():
        con = get_db()
        if request.method == "GET":
            filas = con.execute("SELECT * FROM productos ORDER BY activo DESC, categoria, nombre").fetchall()
            return jsonify(productos=[dict(f) for f in filas])
        nombre, categoria, precio, descripcion, termino = producto_desde_datos(datos_json())
        cur = con.execute(
            "INSERT INTO productos (nombre, categoria, precio, descripcion, requiere_termino) VALUES (?, ?, ?, ?, ?)",
            (nombre, categoria, precio, descripcion, termino))
        con.commit()
        return jsonify(id=cur.lastrowid, mensaje="Producto agregado."), 201

    @app.route("/api/productos/<int:pid>", methods=["PUT", "DELETE"])
    @api_con_rol("admin")
    def api_producto(pid):
        con = get_db()
        if not con.execute("SELECT id FROM productos WHERE id = ?", (pid,)).fetchone():
            abort(404)
        if request.method == "DELETE":
            con.execute("UPDATE productos SET activo = 0 WHERE id = ?", (pid,))
            con.commit()
            return jsonify(mensaje="Producto dado de baja.")
        data = datos_json()
        nombre, categoria, precio, descripcion, termino = producto_desde_datos(data)
        activo = 0 if data.get("activo") is False else 1
        con.execute(
            "UPDATE productos SET nombre=?, categoria=?, precio=?, descripcion=?, requiere_termino=?, activo=? WHERE id=?",
            (nombre, categoria, precio, descripcion, termino, activo, pid))
        con.commit()
        return jsonify(mensaje="Producto actualizado.")

    # ---------------------------------------------------------------- pedidos (RF-03 a RF-06, RP-02 a RP-04)
    @app.route("/api/pedidos", methods=["GET", "POST"])
    @api_con_rol("admin", "cocinero")
    def api_pedidos():
        con = get_db()
        u = usuario_actual()
        if request.method == "GET":
            if u["rol"] == "cocinero":
                filas = con.execute(
                    "SELECT * FROM pedidos WHERE estado IN ('Pendiente','En preparación') ORDER BY creado_en, id").fetchall()
            else:
                filas = con.execute(
                    "SELECT * FROM pedidos WHERE estado != 'Entregado' ORDER BY creado_en, id").fetchall()
            return jsonify(pedidos=[pedido_a_dict(con, f) for f in filas])

        if u["rol"] != "admin":
            return jsonify(error="No tienes permiso para esta operación."), 403
        data = datos_json()
        cliente = texto(data.get("cliente"), "cliente", 60)
        productos = data.get("productos")
        if not isinstance(productos, list) or not productos:
            raise ErrorValidacion("El pedido debe tener al menos un producto.")
        if len(productos) > 30:
            raise ErrorValidacion("El pedido tiene demasiados productos.")
        forma_pago = logic.validar_forma_pago(data.get("forma_pago"))

        lineas = []
        for item in productos:
            if not isinstance(item, dict):
                raise ErrorValidacion("Producto inválido.")
            try:
                pid = int(item.get("producto_id"))
            except (TypeError, ValueError):
                raise ErrorValidacion("Producto inválido.")
            prod = con.execute("SELECT * FROM productos WHERE id = ? AND activo = 1", (pid,)).fetchone()
            if not prod:
                raise ErrorValidacion("Uno de los productos ya no está disponible.")
            cantidad = logic.validar_cantidad(item.get("cantidad"))
            es_hamburguesa = prod["categoria"] in ("Hamburguesas", "Combos")

            termino = None
            if prod["requiere_termino"]:
                termino = item.get("termino")
                if termino not in logic.TERMINOS:
                    raise ErrorValidacion(f"Elige el término de la carne para '{prod['nombre']}'.")

            extras = []
            ids_extras = item.get("extras") or []
            if not isinstance(ids_extras, list):
                raise ErrorValidacion("Extras inválidos.")
            if ids_extras and not es_hamburguesa:
                raise ErrorValidacion(f"'{prod['nombre']}' no admite extras.")
            for eid in ids_extras:
                ex = con.execute("SELECT * FROM extras WHERE id = ? AND activo = 1", (eid,)).fetchone()
                if not ex:
                    raise ErrorValidacion("Uno de los extras no está disponible.")
                extras.append({"nombre": ex["nombre"], "precio": ex["precio"]})

            sin = item.get("sin_ingredientes") or []
            if not isinstance(sin, list) or any(s not in logic.INGREDIENTES_QUITABLES for s in sin):
                raise ErrorValidacion("Ingrediente a quitar no válido.")
            if sin and not es_hamburguesa:
                raise ErrorValidacion(f"'{prod['nombre']}' no permite quitar ingredientes.")

            notas = texto(item.get("notas"), "notas", 120)
            # El precio SIEMPRE se toma de la base de datos, nunca del navegador
            subtotal = logic.calcular_linea(prod["precio"], cantidad, [e["precio"] for e in extras])
            lineas.append(dict(prod=prod, cantidad=cantidad, termino=termino, extras=extras,
                               sin=sorted(set(sin)), notas=notas, subtotal=subtotal))

        total = logic.calcular_total([l["subtotal"] for l in lineas])
        recibido = None
        if forma_pago == "Efectivo":
            if data.get("recibido") in (None, ""):
                raise ErrorValidacion("Captura con cuánto paga el cliente.")
            recibido = logic.pesos_a_centavos(data.get("recibido"), "monto con el que paga")
        cambio = logic.calcular_cambio(total, forma_pago, recibido)

        momento = db.ahora()
        cur = con.execute(
            "INSERT INTO pedidos (cliente, estado, forma_pago, total, recibido, cambio, creado_en, actualizado_en, creado_por) "
            "VALUES (?, 'Pendiente', ?, ?, ?, ?, ?, ?, ?)",
            (cliente, forma_pago, total, recibido, cambio, momento, momento, u["id"]))
        pedido_id = cur.lastrowid
        for l in lineas:
            con.execute(
                "INSERT INTO pedido_detalle (pedido_id, producto_id, producto_nombre, precio_unitario, cantidad, termino, "
                "extras, sin_ingredientes, notas, subtotal) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (pedido_id, l["prod"]["id"], l["prod"]["nombre"], l["prod"]["precio"], l["cantidad"], l["termino"],
                 json.dumps(l["extras"], ensure_ascii=False), json.dumps(l["sin"], ensure_ascii=False),
                 l["notas"], l["subtotal"]))
        con.execute(
            "INSERT INTO pedido_historial (pedido_id, estado_antes, estado_nuevo, usuario_id, usuario, fecha) "
            "VALUES (?, NULL, 'Pendiente', ?, ?, ?)", (pedido_id, u["id"], u["usuario"], momento))
        con.commit()
        return jsonify(id=pedido_id, folio=f"{pedido_id:04d}", total=total, cambio=cambio,
                       mensaje=f"Pedido #{pedido_id:04d} enviado a cocina."), 201

    @app.route("/api/pedidos/<int:pid>")
    @api_con_rol("admin", "cocinero")
    def api_pedido(pid):
        con = get_db()
        fila = con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()
        if not fila:
            abort(404)
        return jsonify(pedido=pedido_a_dict(con, fila, con_historial=True))

    # ---------------------------------------------------------------- estados (RF-08, RF-09, RF-10, RP-05)
    @app.route("/api/pedidos/<int:pid>/estado", methods=["POST"])
    @api_con_rol("admin", "cocinero")
    def api_cambiar_estado(pid):
        con = get_db()
        u = usuario_actual()
        fila = con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()
        if not fila:
            abort(404)
        nuevo = datos_json().get("estado")
        logic.validar_transicion(fila["estado"], nuevo, u["rol"])
        momento = db.ahora()
        cur = con.execute("UPDATE pedidos SET estado = ?, actualizado_en = ? WHERE id = ? AND estado = ?",
                          (nuevo, momento, pid, fila["estado"]))
        if cur.rowcount == 0:
            return jsonify(error="El pedido cambió mientras tanto. Actualiza la pantalla."), 409
        con.execute(
            "INSERT INTO pedido_historial (pedido_id, estado_antes, estado_nuevo, usuario_id, usuario, fecha) "
            "VALUES (?, ?, ?, ?, ?, ?)", (pid, fila["estado"], nuevo, u["id"], u["usuario"], momento))
        con.commit()
        return jsonify(mensaje=f"Pedido #{pid:04d}: {nuevo}.", estado=nuevo)

    @app.route("/api/avisos")
    @api_con_rol("admin")
    def api_avisos():
        """Avisos de pedidos listos (RF-09). El navegador pregunta cada 3 segundos."""
        con = get_db()
        ultimo = con.execute("SELECT COALESCE(MAX(id), 0) FROM pedido_historial").fetchone()[0]
        desde = request.args.get("desde", type=int)
        if desde is None:
            return jsonify(avisos=[], ultimo_id=ultimo)
        filas = con.execute(
            "SELECT h.id, h.pedido_id, h.fecha, p.cliente FROM pedido_historial h JOIN pedidos p ON p.id = h.pedido_id "
            "WHERE h.id > ? AND h.estado_nuevo = 'Listo' ORDER BY h.id", (desde,)).fetchall()
        avisos = [dict(f, folio=f"{f['pedido_id']:04d}") for f in filas]
        return jsonify(avisos=avisos, ultimo_id=ultimo)

    # ---------------------------------------------------------------- historial y ventas (RF-11)
    @app.route("/api/ventas")
    @api_con_rol("admin")
    def api_ventas():
        hoy = db.hoy()
        desde = fecha_param("desde", hoy)
        hasta = fecha_param("hasta", hoy)
        if desde > hasta:
            raise ErrorValidacion("La fecha inicial no puede ser mayor que la final.")
        con = get_db()
        rango = "substr(creado_en, 1, 10) BETWEEN ? AND ?"
        total_hist = con.execute(
            "SELECT COALESCE(SUM(total),0) t, COUNT(*) n FROM pedidos WHERE estado = 'Entregado'").fetchone()
        periodo = con.execute(
            f"SELECT COALESCE(SUM(total),0) t, COUNT(*) n FROM pedidos WHERE estado = 'Entregado' AND {rango}",
            (desde, hasta)).fetchone()
        por_dia = con.execute(
            f"SELECT substr(creado_en,1,10) fecha, SUM(total) total, COUNT(*) pedidos FROM pedidos "
            f"WHERE estado = 'Entregado' AND {rango} GROUP BY fecha ORDER BY fecha", (desde, hasta)).fetchall()
        por_pago = con.execute(
            f"SELECT forma_pago, SUM(total) total, COUNT(*) pedidos FROM pedidos "
            f"WHERE estado = 'Entregado' AND {rango} GROUP BY forma_pago ORDER BY forma_pago", (desde, hasta)).fetchall()
        return jsonify(desde=desde, hasta=hasta,
                       total_historico=total_hist["t"], pedidos_historico=total_hist["n"],
                       total_periodo=periodo["t"], pedidos_periodo=periodo["n"],
                       por_dia=[dict(r) for r in por_dia], por_forma_pago=[dict(r) for r in por_pago])

    @app.route("/api/historial")
    @api_con_rol("admin")
    def api_historial():
        hoy = db.hoy()
        desde = fecha_param("desde", hoy)
        hasta = fecha_param("hasta", hoy)
        if desde > hasta:
            raise ErrorValidacion("La fecha inicial no puede ser mayor que la final.")
        con = get_db()
        filas = con.execute(
            "SELECT * FROM pedidos WHERE substr(creado_en,1,10) BETWEEN ? AND ? ORDER BY id DESC LIMIT 500",
            (desde, hasta)).fetchall()
        return jsonify(pedidos=[pedido_a_dict(con, f, con_historial=True) for f in filas])

    # ---------------------------------------------------------------- tickets (RF-06)
    @app.route("/ticket/<int:pid>")
    @pagina_con_rol("admin")
    def ticket(pid):
        con = get_db()
        fila = con.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()
        if not fila:
            abort(404)
        return render_template("ticket.html", p=pedido_a_dict(con, fila), pesos=logic.formato_pesos,
                               imprimir=request.args.get("imprimir") == "1")


app = create_app()

if __name__ == "__main__":
    # host 0.0.0.0 permite entrar desde otro dispositivo de la misma red (por ejemplo, la tablet de cocina)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
