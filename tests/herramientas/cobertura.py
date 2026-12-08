"""Mide la cobertura de líneas (caja blanca) de logic.py al correr las pruebas de unidad.
Solo usa la librería estándar de Python. Uso:  python tests/herramientas/cobertura.py
"""
import dis
import os
import sys
import types

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests"))
ARCHIVO = os.path.join(RAIZ, "logic.py")
ejecutadas = set()


def rastreo(frame, evento, arg):
    if frame.f_code.co_filename == ARCHIVO:
        if evento in ("call", "line"):
            ejecutadas.add(frame.f_lineno)
        return rastreo
    return rastreo if evento == "call" and frame.f_code.co_filename == ARCHIVO else None


def lineas_ejecutables(codigo):
    lineas = {l for _, _, l in codigo.co_lines() if l}
    for c in codigo.co_consts:
        if isinstance(c, types.CodeType):
            lineas |= lineas_ejecutables(c)
    return lineas


if __name__ == "__main__":
    import pytest
    sys.settrace(rastreo)
    import logic  # noqa: F401  (se importa con el rastreo activo)
    codigo = pytest.main(["-q", "-p", "no:cacheprovider", os.path.join(RAIZ, "tests", "test_unidad.py")])
    sys.settrace(None)
    with open(ARCHIVO, encoding="utf-8") as f:
        fuente = f.read().splitlines()
    todas = lineas_ejecutables(compile("\n".join(fuente), ARCHIVO, "exec"))
    todas = {l for l in todas if fuente[l - 1].strip() and not fuente[l - 1].strip().startswith(("#", '"""'))}
    faltan = sorted(todas - ejecutadas)
    pct = 100 * (len(todas) - len(faltan)) / len(todas)
    print(f"\nCOBERTURA DE LÍNEAS logic.py: {len(todas) - len(faltan)}/{len(todas)} = {pct:.1f}%")
    print("Líneas sin ejecutar:", faltan if faltan else "ninguna")
    for l in faltan:
        print(f"  {l}: {fuente[l - 1].strip()}")
    sys.exit(codigo)
