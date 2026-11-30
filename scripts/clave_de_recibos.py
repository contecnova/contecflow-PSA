"""Genera ANALITICA_CLAVE_FIRMA en .env si falta (30-11-2026, motor analítico, D8).

Lo llaman setup.sh y setup.bat. La clave Ed25519 (base64 de la semilla de 32 bytes) firma los recibos
de las respuestas del motor analítico: una por despliegue. Solo se escribe si NO hay ya una (nunca
sustituye la existente: cambiarla deja los recibos antiguos sin verificar salvo que la pública anterior
vaya en ANALITICA_CLAVES_ANTERIORES; docs/DESPLIEGUE.md §E).

Imprime `CREATED` si la ha escrito y `OK` si ya existía (o no hay .env). Nunca imprime la clave.
Guarda una copia segura del .env: la clave no se puede recuperar si se pierde.
"""
from __future__ import annotations

import base64
import os
import sys


def main(ruta: str = ".env") -> int:
    if not os.path.exists(ruta):
        print("OK")
        return 0
    with open(ruta, encoding="utf-8", errors="replace", newline="") as f:
        texto = f.read()
    salto = "\r\n" if "\r\n" in texto else "\n"
    lineas = texto.splitlines()
    for linea in lineas:
        if linea.startswith("ANALITICA_CLAVE_FIRMA=") and linea.split("=", 1)[1].strip():
            print("OK")
            return 0
    nueva = "ANALITICA_CLAVE_FIRMA=" + base64.b64encode(os.urandom(32)).decode()
    sustituida = False
    for i, linea in enumerate(lineas):
        if linea.startswith("ANALITICA_CLAVE_FIRMA="):  # existe pero vacía
            lineas[i] = nueva
            sustituida = True
    if not sustituida:
        lineas.append(nueva)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        f.write(salto.join(lineas) + salto)
    print("CREATED")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
