"""Base de datos SQLite: creación de tablas y datos iniciales."""
import os
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario       TEXT    NOT NULL UNIQUE,
    nombre        TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    rol           TEXT    NOT NULL CHECK (rol IN ('admin', 'cocinero'))
);

CREATE TABLE IF NOT EXISTS productos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre          TEXT    NOT NULL,
    categoria       TEXT    NOT NULL CHECK (categoria IN ('Hamburguesas','Complementos','Bebidas','Combos')),
    precio          INTEGER NOT NULL CHECK (precio > 0),          -- centavos
    descripcion     TEXT    NOT NULL DEFAULT '',
    requiere_termino INTEGER NOT NULL DEFAULT 0,                  -- 1 = lleva carne
    activo          INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS extras (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT    NOT NULL,
    precio  INTEGER NOT NULL CHECK (precio > 0),                  -- centavos
    activo  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS pedidos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,             -- también es el folio
    cliente        TEXT    NOT NULL DEFAULT '',
    estado         TEXT    NOT NULL DEFAULT 'Pendiente'
                   CHECK (estado IN ('Pendiente','En preparación','Listo','Entregado')),
    forma_pago     TEXT    NOT NULL CHECK (forma_pago IN ('Efectivo','Tarjeta','Transferencia')),
    total          INTEGER NOT NULL CHECK (total > 0),            -- centavos
    recibido       INTEGER,                                       -- centavos (solo efectivo)
    cambio         INTEGER,                                       -- centavos (solo efectivo)
    creado_en      TEXT    NOT NULL,
    actualizado_en TEXT    NOT NULL,
    creado_por     INTEGER NOT NULL REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS pedido_detalle (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id       INTEGER NOT NULL REFERENCES pedidos(id),
    producto_id     INTEGER NOT NULL REFERENCES productos(id),
    producto_nombre TEXT    NOT NULL,                              -- copia por si luego cambia el menú
    precio_unitario INTEGER NOT NULL,
    cantidad        INTEGER NOT NULL CHECK (cantidad BETWEEN 1 AND 50),
    termino         TEXT,
    extras          TEXT    NOT NULL DEFAULT '[]',                 -- JSON [{nombre, precio}]
    sin_ingredientes TEXT   NOT NULL DEFAULT '[]',                 -- JSON ["Cebolla", ...]
    notas           TEXT    NOT NULL DEFAULT '',
    subtotal        INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS pedido_historial (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id    INTEGER NOT NULL REFERENCES pedidos(id),
    estado_antes TEXT,
    estado_nuevo TEXT    NOT NULL,
    usuario_id   INTEGER NOT NULL REFERENCES usuarios(id),
    usuario      TEXT    NOT NULL,
    fecha        TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos(estado);
CREATE INDEX IF NOT EXISTS idx_pedidos_fecha  ON pedidos(creado_en);
CREATE INDEX IF NOT EXISTS idx_historial_pedido ON pedido_historial(pedido_id);
"""

USUARIOS_INICIALES = [
    ("admin", "Administrador", "admin123", "admin"),
    ("cocinero", "Cocinero", "cocina123", "cocinero"),
]

PRODUCTOS_INICIALES = [
    # nombre, categoria, precio (pesos), descripcion, requiere_termino
    ("Hamburguesa Clásica", "Hamburguesas", 85, "Carne de res 150 g, queso americano, lechuga, jitomate, cebolla", 1),
    ("Hamburguesa Doble", "Hamburguesas", 115, "Doble carne, doble queso, pepinillos", 1),
    ("Hamburguesa BBQ", "Hamburguesas", 105, "Carne, tocino, aros de cebolla y salsa BBQ", 1),
    ("Hamburguesa Hawaiana", "Hamburguesas", 95, "Carne, piña asada, jamón y queso manchego", 1),
    ("Hamburguesa de Pollo", "Hamburguesas", 90, "Pechuga empanizada, lechuga y mayonesa de chipotle", 0),
    ("Papas a la francesa", "Complementos", 40, "Porción mediana", 0),
    ("Aros de cebolla", "Complementos", 45, "8 piezas", 0),
    ("Nuggets (6 pzas)", "Complementos", 55, "Con aderezo ranch", 0),
    ("Refresco", "Bebidas", 25, "Lata 355 ml", 0),
    ("Agua fresca", "Bebidas", 25, "Vaso 500 ml", 0),
    ("Malteada", "Bebidas", 55, "Vainilla, chocolate o fresa", 0),
    ("Combo Clásico", "Combos", 130, "Hamburguesa Clásica + papas + refresco", 1),
    ("Combo Doble", "Combos", 160, "Hamburguesa Doble + papas + refresco", 1),
]

EXTRAS_INICIALES = [
    ("Queso extra", 10),
    ("Tocino", 15),
    ("Carne extra", 30),
    ("Jalapeños", 8),
    ("Aguacate", 15),
]


def _zona():
    """DEF-02: la hora se toma siempre de la zona del negocio (México), no de la del servidor."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(os.environ.get("ZONA_HORARIA", "America/Mexico_City"))
    except Exception:   # sin base de zonas horarias: usar la hora local del equipo
        return None


def ahora():
    return datetime.now(_zona()).strftime("%Y-%m-%d %H:%M:%S")


def hoy():
    return datetime.now(_zona()).date().isoformat()


def conectar(ruta):
    con = sqlite3.connect(ruta, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def inicializar(ruta):
    """Crea las tablas y, si la base está vacía, carga usuarios y menú de ejemplo."""
    con = conectar(ruta)
    con.execute("PRAGMA journal_mode = WAL")
    con.executescript(SCHEMA)
    if con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        for usuario, nombre, password, rol in USUARIOS_INICIALES:
            con.execute(
                "INSERT INTO usuarios (usuario, nombre, password_hash, rol) VALUES (?, ?, ?, ?)",
                (usuario, nombre, generate_password_hash(password), rol),
            )
    if con.execute("SELECT COUNT(*) FROM productos").fetchone()[0] == 0:
        for nombre, cat, precio, desc, termino in PRODUCTOS_INICIALES:
            con.execute(
                "INSERT INTO productos (nombre, categoria, precio, descripcion, requiere_termino) VALUES (?, ?, ?, ?, ?)",
                (nombre, cat, precio * 100, desc, termino),
            )
        for nombre, precio in EXTRAS_INICIALES:
            con.execute("INSERT INTO extras (nombre, precio) VALUES (?, ?)", (nombre, precio * 100))
    con.commit()
    con.close()
