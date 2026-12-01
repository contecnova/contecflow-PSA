"""Certificaciones en el idioma de quien mira (24-11-2026, barrido de traducciones).

El contenido de `app/data/certificaciones/` (marcos, controles, plantillas y
esqueletos de documentos) está redactado en castellano y se siembra por empresa
en castellano. Antes la Biblioteca salía en castellano aunque el usuario tuviera
la interfaz en inglés o chino. Ahora:

* Textos cortos (YAML): catálogo por texto de origen, como gettext, en
  `app/data/certificaciones/i18n/<idioma>.yaml` (`«texto es»: «traducción»`).
  Elegido frente a campos `*_i18n` dentro de cada YAML porque (1) traduce lo ya
  sembrado en la base de datos sin migrar nada: lo que sigue igual que la semilla
  se traduce y lo que la empresa editó (texto propio) se muestra tal cual; (2) no
  ensucia los YAML de origen; (3) se comprueba entero con un test
  (`tests/test_certificaciones_traduccion_2026_11.py`): ningún texto sin traducir.
* Esqueletos de documentos: `documentos/<idioma>/<clave>.md` (misma estructura y
  mismos marcadores `{{...}}` que el original).
* Respaldo: lo que falte sale en castellano.

`traducir(obj, idioma)` recorre la respuesta (dict/list) y sustituye las cadenas
que están en el catálogo, salvo las de campos que son claves (`clave`, `marco`,
`nivel`, `id_control`...). Lo aplica la ruta del API (`RutaTraducida`) a todas las
respuestas JSON del router de Certificaciones según la cabecera `X-Idioma` (que
manda el cliente con el idioma de la interfaz) o `Accept-Language`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

import yaml
from app.services.formato_regional import IDIOMA_DE_RESPALDO

logger = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2] / "data" / "certificaciones"
IDIOMAS = ("en", "zh")

# Campos cuyo valor es un identificador (nunca se traduce aunque coincida con un texto).
_CAMPOS_CLAVE = frozenset({
    "id", "clave", "clave_comun", "marco", "marcos", "nivel", "niveles", "id_control", "id_semilla", "dominio",
    "estado", "tipo", "codigo", "plantilla_clave", "origen", "resultado", "sede", "organization_id",
})

_CACHE: dict[str, tuple[float, dict[str, str]]] = {}


def normalizar(idioma: Optional[str]) -> str:
    cod = (idioma or "").strip().replace("_", "-").split(",")[0].split("-")[0].lower()
    return cod or IDIOMA_DE_RESPALDO


def catalogo_de(idioma: str) -> dict[str, str]:
    """`{texto es: traducción}` del idioma (vacío para `es` o si no hay fichero). Se cachea por fecha."""
    idioma = normalizar(idioma)
    if idioma not in IDIOMAS:
        return {}
    ruta = RAIZ / "i18n" / f"{idioma}.yaml"
    try:
        fecha = ruta.stat().st_mtime
    except OSError:
        return {}
    guardado = _CACHE.get(idioma)
    if guardado and guardado[0] == fecha:
        return guardado[1]
    try:
        with ruta.open(encoding="utf8") as f:
            datos = yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError):
        logger.warning("Certificaciones: no se pudo leer %s", ruta, exc_info=True)
        datos = {}
    datos = {str(k): str(v) for k, v in datos.items() if v}
    _CACHE[idioma] = (fecha, datos)
    return datos


def texto(valor: Optional[str], idioma: Optional[str]) -> Optional[str]:
    if not valor:
        return valor
    return catalogo_de(idioma or IDIOMA_DE_RESPALDO).get(valor, valor)


def traducir(obj: Any, idioma: Optional[str], *, campo: Optional[str] = None) -> Any:
    """Copia de `obj` con los textos del catálogo en `idioma` (los identificadores no se tocan)."""
    cat = catalogo_de(idioma or IDIOMA_DE_RESPALDO)
    if not cat:
        return obj
    return _recorrer(obj, cat, campo)


def _recorrer(obj: Any, cat: dict[str, str], campo: Optional[str]) -> Any:
    if isinstance(obj, str):
        return obj if campo in _CAMPOS_CLAVE else cat.get(obj, obj)
    if isinstance(obj, dict):
        return {k: _recorrer(v, cat, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_recorrer(v, cat, campo) for v in obj]
    return obj


def documento(clave: str, idioma: Optional[str], original: str = "") -> str:
    """Esqueleto `documentos/<idioma>/<clave>.md`; si no hay, el original en castellano."""
    idioma = normalizar(idioma)
    if idioma in IDIOMAS:
        ruta = RAIZ / "documentos" / idioma / f"{clave}.md"
        if ruta.is_file():
            try:
                return ruta.read_text(encoding="utf8")
            except OSError:
                logger.warning("Certificaciones: no se pudo leer %s", ruta, exc_info=True)
    return original


def idioma_de_cabeceras(cabeceras) -> str:
    """`X-Idioma` (idioma de la interfaz, lo manda el cliente) → `Accept-Language` → `es`."""
    return normalizar(cabeceras.get("x-idioma") or cabeceras.get("accept-language"))


def traducir_cuerpo_json(cuerpo: bytes, idioma: str) -> Optional[bytes]:
    """El cuerpo JSON de una respuesta con la biblioteca en `idioma`; None si no hay nada que traducir.

    La ruta del API (`RutaTraducida`, en app/api/v1/endpoints/certificaciones.py) lo aplica a cada
    respuesta JSON del router; aquí no se toca la petición ni la respuesta HTTP.
    """
    if idioma not in IDIOMAS or not catalogo_de(idioma):
        return None
    try:
        datos = json.loads(cuerpo)
    except (TypeError, ValueError):
        return None
    return json.dumps(traducir(datos, idioma), ensure_ascii=False, separators=(",", ":")).encode("utf8")
