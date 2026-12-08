"""Pruebas de UNIDAD - caja blanca. Revisan cada función de logic.py y sus caminos."""
import itertools

import pytest

import logic
from logic import ErrorValidacion


def test_CPU01_subtotal_con_extras():
    """CP-U01: el subtotal de una línea suma precio + extras y multiplica por la cantidad."""
    # Hamburguesa $85 + tocino $15, 2 piezas = $200
    assert logic.calcular_linea(8500, 2, [1500]) == 20000
    assert logic.calcular_linea(8500, 1) == 8500
    assert logic.calcular_linea(8500, 1, [1000, 1500]) == 11000


def test_CPU02_total_del_pedido():
    """CP-U02: el total es la suma de los subtotales (ejemplo del RF-04: 2x$85 + $25 = $195)."""
    lineas = [logic.calcular_linea(8500, 2), logic.calcular_linea(2500, 1)]
    assert logic.calcular_total(lineas) == 19500


def test_CPU03_pedido_vacio_no_es_valido():
    """CP-U03: un pedido sin productos lanza error."""
    with pytest.raises(ErrorValidacion):
        logic.calcular_total([])


@pytest.mark.parametrize("valor,esperado", [(1, 1), (50, 50), ("3", 3), (2.0, 2)])
def test_CPU04_cantidad_valida_limites(valor, esperado):
    """CP-U04: cantidades válidas, incluyendo los límites 1 y 50."""
    assert logic.validar_cantidad(valor) == esperado


@pytest.mark.parametrize("valor", [0, 51, -1, "abc", None, 2.5, True, ""])
def test_CPU05_cantidad_invalida(valor):
    """CP-U05: cantidades fuera de rango o que no son enteros se rechazan."""
    with pytest.raises(ErrorValidacion):
        logic.validar_cantidad(valor)


@pytest.mark.parametrize("texto,centavos", [("85", 8500), ("85.50", 8550), ("$1,200", 120000), (99.9, 9990), ("0.01", 1)])
def test_CPU06_conversion_de_precios(texto, centavos):
    """CP-U06: los precios capturados se convierten bien a centavos."""
    assert logic.pesos_a_centavos(texto) == centavos


@pytest.mark.parametrize("texto", ["", "   ", None, "abc", "1.234", "1.2.3", "inf", "-inf", "nan", "1e3", True])
def test_CPU07_precio_mal_escrito(texto):
    """CP-U07: textos que no son precio se rechazan (incluye inf/nan, ver DEF-01)."""
    with pytest.raises(ErrorValidacion):
        logic.pesos_a_centavos(texto)


@pytest.mark.parametrize("centavos,ok", [(0, False), (-100, False), (1, True),
                                         (logic.PRECIO_MAX_CENTAVOS, True), (logic.PRECIO_MAX_CENTAVOS + 1, False),
                                         (10.5, False), (True, False)])
def test_CPU08_validar_precio_limites(centavos, ok):
    """CP-U08: el precio debe ser mayor a 0 y no pasar del máximo."""
    if ok:
        assert logic.validar_precio(centavos) == centavos
    else:
        with pytest.raises(ErrorValidacion):
            logic.validar_precio(centavos)


@pytest.mark.parametrize("forma", ["Efectivo", "Tarjeta", "Transferencia"])
def test_CPU09_formas_de_pago_validas(forma):
    """CP-U09: las tres formas de pago permitidas se aceptan."""
    assert logic.validar_forma_pago(forma) == forma


@pytest.mark.parametrize("forma", ["Bitcoin", "", None, "efectivo", "Vales"])
def test_CPU10_formas_de_pago_invalidas(forma):
    """CP-U10: cualquier otra forma de pago se rechaza (RF-05)."""
    with pytest.raises(ErrorValidacion):
        logic.validar_forma_pago(forma)


def test_CPU11_calculo_de_cambio():
    """CP-U11: cambio en efectivo; camino exacto, con cambio, insuficiente, sin monto y otras formas."""
    assert logic.calcular_cambio(19500, "Efectivo", 20000) == 500
    assert logic.calcular_cambio(19500, "Efectivo", 19500) == 0
    assert logic.calcular_cambio(19500, "Tarjeta", None) is None
    assert logic.calcular_cambio(19500, "Transferencia", 50000) is None
    with pytest.raises(ErrorValidacion):
        logic.calcular_cambio(19500, "Efectivo", 19499)
    with pytest.raises(ErrorValidacion):
        logic.calcular_cambio(19500, "Efectivo", None)


def test_CPU12_transiciones_validas():
    """CP-U12: solo existen las 3 transiciones del flujo y cada una con su rol."""
    assert logic.validar_transicion("Pendiente", "En preparación", "cocinero")
    assert logic.validar_transicion("En preparación", "Listo", "cocinero")
    assert logic.validar_transicion("Listo", "Entregado", "admin")


def test_CPU13_transiciones_invalidas_todas_las_combinaciones():
    """CP-U13: se prueban TODAS las combinaciones de estados; las que no son del flujo se rechazan."""
    validas = set(logic.TRANSICIONES)
    revisadas = 0
    for a, b in itertools.product(logic.ESTADOS, logic.ESTADOS):
        if (a, b) in validas:
            continue
        for rol in ("admin", "cocinero"):
            with pytest.raises(ErrorValidacion):
                logic.validar_transicion(a, b, rol)
            revisadas += 1
    assert revisadas == (16 - 3) * 2
    with pytest.raises(ErrorValidacion):
        logic.validar_transicion("Pendiente", "Cancelado", "admin")


@pytest.mark.parametrize("a,b,rol", [("Pendiente", "En preparación", "admin"),
                                     ("En preparación", "Listo", "admin"),
                                     ("Listo", "Entregado", "cocinero")])
def test_CPU14_transicion_con_rol_incorrecto(a, b, rol):
    """CP-U14: una transición válida hecha por el rol equivocado lanza PermissionError."""
    assert logic.puede_cambiar(a, b, rol) is False
    with pytest.raises(PermissionError):
        logic.validar_transicion(a, b, rol)


def test_CPU15_formato_de_pesos():
    """CP-U15: los centavos se muestran como pesos con 2 decimales."""
    assert logic.formato_pesos(19500) == "$195.00"
    assert logic.formato_pesos(123456) == "$1,234.56"
    assert logic.formato_pesos(None) == ""
