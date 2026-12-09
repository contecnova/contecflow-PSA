"""Certificaciones: el texto oficial de una norma desde un fichero (PENDIENTE 39, 09-12-2026).

Antes la pantalla solo admitía CSV o JSON pegado. Ahora también un fichero subido
(`POST /certificaciones/catalogo/texto-oficial/fichero`):

- **Subida validada** en la ruta: tope de tamaño de la empresa (`MAX_FILE_SIZE_MB`, el mismo de
  `/documents/upload`) y perfil `TEXT_IMPORT` de `app/core/uploads.py` (solo `.csv`, `.txt` y `.json`;
  MIME declarado y bytes reales coherentes; ejecutables y comprimidos fuera).
- **Nada del fichero se ejecuta**: se decodifica como UTF-8 y se lee como datos con `json.loads` o el
  lector de CSV de la biblioteca estándar. Solo se toman las cuatro columnas conocidas, como texto y con
  su tope de longitud; lo demás se ignora.
- Formatos: JSON `[{marco, id_control, texto_oficial?, id_control_nuevo?}]` (o `{"filas": [...]}`) y CSV
  con `;`, `,` o tabulador, con o sin cabecera (`marco;id_control;texto_oficial[;id_control_nuevo]`).
- Lo importado va por `catalogo.importar_texto_oficial` (mismo cruce, misma auditoría en la cadena HMAC),
  y la licencia queda anotada con el nombre del fichero, su tamaño y su huella SHA-256.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Optional

from app.core.codigos_de_error import error

#: Columnas que se toman de cada fila (en este orden en un CSV sin cabecera) y su longitud máxima.
COLUMNAS: dict[str, int] = {"marco": 60, "id_control": 60, "texto_oficial": 20000, "id_control_nuevo": 60}

#: Filas por importación (la misma cota que la importación pegada, `TextoOficialIn`).
MAX_FILAS = 5000

_SEPARADORES = ";,\t"


def _texto(contenido: bytes) -> str:
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise error(422, "cert_texto_oficial_codificacion")


def _limpia(fila: dict) -> dict:
    """Solo las columnas conocidas, como texto y recortadas a su tope; vacías fuera."""
    salida = {}
    for clave, tope in COLUMNAS.items():
        valor = fila.get(clave)
        if valor is None or isinstance(valor, (dict, list)):
            continue
        texto = str(valor) if clave == "texto_oficial" else str(valor).strip()
        if texto != "":
            salida[clave] = texto[:tope]
    return salida


def _de_json(texto: str) -> list[dict]:
    try:
        datos = json.loads(texto)
    except ValueError:
        raise error(422, "cert_texto_oficial_formato")
    if isinstance(datos, dict):
        datos = datos.get("filas")
    if not isinstance(datos, list) or any(not isinstance(f, dict) for f in datos):
        raise error(422, "cert_texto_oficial_formato")
    return datos


def _de_csv(texto: str) -> list[dict]:
    primera = texto.split("\n", 1)[0]
    separador = max(_SEPARADORES, key=primera.count)
    lector = csv.reader(io.StringIO(texto), delimiter=separador)
    filas = [f for f in lector if any(c.strip() for c in f)]
    if filas and {c.strip().lower() for c in filas[0]} >= {"marco", "id_control"}:
        cabecera = [c.strip().lower() for c in filas[0]]
        return [dict(zip(cabecera, f, strict=False)) for f in filas[1:]]
    return [dict(zip(COLUMNAS, f, strict=False)) for f in filas]


def filas_de_fichero(nombre: str, contenido: bytes) -> list[dict]:
    """Las filas del fichero (ya validado en tamaño y tipo por la ruta), limpias. 422 si no se entiende."""
    texto = _texto(contenido)
    es_json = (nombre or "").lower().endswith(".json") or texto.lstrip()[:1] in ("[", "{")
    filas = _de_json(texto) if es_json else _de_csv(texto)
    if len(filas) > MAX_FILAS:
        raise error(422, "cert_texto_oficial_demasiadas_filas", maximo=MAX_FILAS)
    limpias = [_limpia(f) for f in filas]
    if not any(limpias):
        raise error(422, "cert_texto_oficial_formato")
    return limpias


def importar_fichero(db, usuario, nombre: str, contenido: bytes, licencia: Optional[dict] = None) -> dict:
    """Importa el texto oficial del fichero y anota en la licencia de qué fichero salió."""
    from app.services.certificaciones import catalogo
    filas = filas_de_fichero(nombre, contenido)
    datos_de_licencia = {**(licencia or {}), "fichero": (nombre or "")[:255], "bytes": len(contenido),
                         "sha256": hashlib.sha256(contenido).hexdigest()}
    return {**catalogo.importar_texto_oficial(db, usuario, filas, datos_de_licencia), "filas": len(filas)}
