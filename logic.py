"""Reglas de negocio (kernel) de la aplicación.

Aquí están las funciones que no dependen de la web ni de la base de datos,
para poder probarlas con pruebas de unidad (caja blanca).
Los importes se manejan en CENTAVOS (enteros) para evitar errores de redondeo.
"""

import re

ESTADOS = ["Pendiente", "En preparación", "Listo", "Entregado"]

# Qué rol puede hacer cada cambio de estado
TRANSICIONES = {
    ("Pendiente", "En preparación"): "cocinero",   # RP-05 enviar al parrillero
    ("En preparación", "Listo"): "cocinero",       # RF-09 avisar que está listo
    ("Listo", "Entregado"): "admin",               # RF-10 entregar pedido
}

FORMAS_PAGO = ["Efectivo", "Tarjeta", "Transferencia"]
TERMINOS = ["Término medio", "Tres cuartos", "Bien cocida"]
INGREDIENTES_QUITABLES = ["Cebolla", "Jitomate", "Lechuga", "Pepinillos", "Mayonesa", "Mostaza", "Cátsup"]
CATEGORIAS = ["Hamburguesas", "Complementos", "Bebidas", "Combos"]

CANTIDAD_MIN = 1
CANTIDAD_MAX = 50
PRECIO_MAX_CENTAVOS = 1_000_000  # $10,000.00


class ErrorValidacion(ValueError):
    """Error que se le muestra al usuario tal cual."""


def pesos_a_centavos(valor, campo="precio"):
    """Convierte una cantidad de dinero capturada (texto o número) a centavos enteros.
    campo: nombre que se usa en el mensaje de error (DEF-03)."""
    if valor is None or (isinstance(valor, str) and valor.strip() == ""):
        raise ErrorValidacion(f"El {campo} es obligatorio.")
    if isinstance(valor, bool):
        raise ErrorValidacion(f"El {campo} debe ser un número, por ejemplo 85 o 85.50.")
    texto = str(valor).strip().replace("$", "").replace(",", "")
    # DEF-01: solo dígitos con máximo 2 decimales; así "inf", "nan" o "1e3" ya no llegan a float()
    if not re.fullmatch(r"-?\d{1,9}(\.\d{1,2})?", texto):
        raise ErrorValidacion(f"El {campo} debe ser un número, por ejemplo 85 o 85.50.")
    entero, _, decimales = texto.lstrip("-").partition(".")
    centavos = int(entero) * 100 + int((decimales + "00")[:2])
    return -centavos if texto.startswith("-") else centavos


def validar_precio(centavos):
    if not isinstance(centavos, int) or isinstance(centavos, bool):
        raise ErrorValidacion("El precio debe ser un número entero de centavos.")
    if centavos <= 0:
        raise ErrorValidacion("El precio debe ser mayor a cero.")
    if centavos > PRECIO_MAX_CENTAVOS:
        raise ErrorValidacion("El precio es demasiado alto.")
    return centavos


def validar_cantidad(cantidad):
    if isinstance(cantidad, bool):
        raise ErrorValidacion("La cantidad debe ser un número entero.")
    try:
        if isinstance(cantidad, float) and not cantidad.is_integer():
            raise ValueError
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        raise ErrorValidacion("La cantidad debe ser un número entero.")
    if cantidad < CANTIDAD_MIN or cantidad > CANTIDAD_MAX:
        raise ErrorValidacion(f"La cantidad debe estar entre {CANTIDAD_MIN} y {CANTIDAD_MAX}.")
    return cantidad


def calcular_linea(precio_unitario, cantidad, precios_extras=()):
    """Subtotal de una línea: (precio + suma de extras) x cantidad."""
    validar_precio(precio_unitario)
    cantidad = validar_cantidad(cantidad)
    extras = sum(precios_extras)
    return (precio_unitario + extras) * cantidad


def calcular_total(lineas):
    """Suma los subtotales. Un pedido sin productos no es válido."""
    if not lineas:
        raise ErrorValidacion("El pedido debe tener al menos un producto.")
    return sum(lineas)


def validar_forma_pago(forma):
    if forma not in FORMAS_PAGO:
        raise ErrorValidacion("Selecciona una forma de pago: Efectivo, Tarjeta o Transferencia.")
    return forma


def calcular_cambio(total, forma_pago, recibido=None):
    """Regresa el cambio en centavos. Solo aplica para efectivo."""
    validar_forma_pago(forma_pago)
    if forma_pago != "Efectivo":
        return None
    if recibido is None:
        raise ErrorValidacion("Captura con cuánto paga el cliente.")
    if recibido < total:
        raise ErrorValidacion("El monto recibido es menor al total.")
    return recibido - total


def puede_cambiar(estado_actual, estado_nuevo, rol):
    """True si la transición existe y el rol tiene permiso de hacerla."""
    rol_permitido = TRANSICIONES.get((estado_actual, estado_nuevo))
    return rol_permitido is not None and rol_permitido == rol


def validar_transicion(estado_actual, estado_nuevo, rol):
    if estado_nuevo not in ESTADOS:
        raise ErrorValidacion("Estado no válido.")
    if (estado_actual, estado_nuevo) not in TRANSICIONES:
        raise ErrorValidacion(f"No se puede pasar de '{estado_actual}' a '{estado_nuevo}'.")
    if not puede_cambiar(estado_actual, estado_nuevo, rol):
        raise PermissionError("Tu rol no puede hacer este cambio.")
    return True


def formato_pesos(centavos):
    if centavos is None:
        return ""
    return f"${centavos / 100:,.2f}"
