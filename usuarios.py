"""Herramienta para administrar usuarios desde la terminal.

Ejemplos:
  python usuarios.py lista
  python usuarios.py password admin NuevaClave123
  python usuarios.py nuevo maria "María López" cocinero ClaveSegura1
"""
import os
import sys

from werkzeug.security import generate_password_hash

import db

RUTA = os.environ.get("HAMBURGUESERIA_DB",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance", "hamburgueseria.db"))


def main(args):
    os.makedirs(os.path.dirname(RUTA), exist_ok=True)
    db.inicializar(RUTA)
    con = db.conectar(RUTA)
    if not args or args[0] == "lista":
        for u in con.execute("SELECT usuario, nombre, rol FROM usuarios ORDER BY id"):
            print(f"{u['usuario']:<15} {u['nombre']:<25} {u['rol']}")
    elif args[0] == "password" and len(args) == 3:
        if len(args[2]) < 8:
            sys.exit("La contraseña debe tener al menos 8 caracteres.")
        n = con.execute("UPDATE usuarios SET password_hash = ? WHERE usuario = ?",
                        (generate_password_hash(args[2]), args[1])).rowcount
        con.commit()
        print("Contraseña actualizada." if n else "Ese usuario no existe.")
    elif args[0] == "nuevo" and len(args) == 5:
        _, usuario, nombre, rol, password = args
        if rol not in ("admin", "cocinero"):
            sys.exit("El rol debe ser admin o cocinero.")
        if len(password) < 8:
            sys.exit("La contraseña debe tener al menos 8 caracteres.")
        con.execute("INSERT INTO usuarios (usuario, nombre, password_hash, rol) VALUES (?, ?, ?, ?)",
                    (usuario, nombre, generate_password_hash(password), rol))
        con.commit()
        print("Usuario creado.")
    else:
        print(__doc__)
    con.close()


if __name__ == "__main__":
    main(sys.argv[1:])
