"""Catálogo único de métricas: las fichas de producto que leen BI, alertas, motor y Nexus (F5, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §14. Antes había cuatro catálogos (las 14 del motor, las 110 del
registro Python con su ficha `CATALOGUE` en `analytics.py`, las 133 de las alertas en
`SUPPORTED_METRICS` y los textos en/zh solo en el frontend). Ahora hay uno, en la semilla:

- `metricas.yaml`: las declarativas del motor (compiladas) y dos calculadas;
- `metricas_registro.yaml`: las 108 restantes del registro Python (`calculada`, handler = id);
- `metricas_series.yaml`: las 133 series mensuales de las alertas (`serie_<clave>`).

Cada empresa recibe todas en `analitica_metricas` (`semilla.py`), donde se gobiernan (estado,
propietario, certificación, versión). Este módulo solo lee la semilla (sin base de datos) y da
las vistas que necesita cada consumidor con la forma de siempre:

- `catalogo_de_informes()`: la antigua `CATALOGUE` (id del registro → ficha del explorador);
- `metricas_de_alerta()`: el antiguo `SUPPORTED_METRICS` (clave de alerta → etiqueta en castellano);
- `capacidad_de(clave)`: capacidad extra de una métrica (datos salariales o personales).

No se importa nada de la aplicación: lo usan módulos de constantes que se cargan muy pronto.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

DIR_SEMILLA = Path(__file__).resolve().parents[3] / "data" / "analitica"

#: Ficheros de métricas de la semilla, en orden de sincronización.
FICHEROS_DE_METRICAS: tuple[str, ...] = ("metricas", "metricas_registro", "metricas_series")

#: Prefijo de las métricas de serie (las de las alertas) en el catálogo.
PREFIJO_SERIE = "serie_"


@lru_cache(maxsize=None)
def _leer(nombre: str) -> dict:
    import yaml
    with open(DIR_SEMILLA / f"{nombre}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def fichero(nombre: str) -> dict:
    """El fichero de métricas `nombre` de la semilla (con su `version`)."""
    if nombre not in FICHEROS_DE_METRICAS:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("valor_no_valido", detail=nombre, valor=nombre)
    return _leer(nombre)


def metricas_de_semilla() -> list[dict]:
    """Todas las métricas de producto, de los tres ficheros."""
    return [m for nombre in FICHEROS_DE_METRICAS for m in (_leer(nombre).get("metricas") or [])]


@lru_cache(maxsize=None)
def _por_clave() -> dict[str, dict]:
    return {m["clave"]: m for m in metricas_de_semilla()}


def ficha(clave: str) -> Optional[dict]:
    return _por_clave().get(clave)


def capacidad_de(clave: str) -> Optional[str]:
    """La capacidad que exige la métrica además de `analitica.metricas` (o None)."""
    m = ficha(clave)
    return (m or {}).get("capacidad_requerida") or None


@lru_cache(maxsize=None)
def catalogo_de_informes() -> dict[str, dict]:
    """La ficha del explorador de informes por id del registro Python (la antigua `CATALOGUE`).

    Mismas claves y campos que antes (`label`, `category`, `description`, `x_label`, `y_label`,
    `default_chart`) y en el mismo orden de la semilla. Solo las calculadas con `informe`.
    """
    salida: dict[str, dict] = {}
    for m in metricas_de_semilla():
        informe = m.get("informe")
        if m.get("tipo") != "calculada" or not informe or not m.get("handler"):
            continue
        etiqueta = (m.get("etiqueta") or {}).get("es") or m["clave"]
        descripcion = (m.get("descripcion") or {}).get("es") or ""
        salida[m["handler"]] = {
            "label": informe.get("etiqueta") or etiqueta,
            "category": informe["categoria"],
            "description": informe.get("descripcion") or descripcion,
            "x_label": informe.get("eje_x") or "",
            "y_label": informe.get("eje_y") or "",
            "default_chart": informe.get("grafico") or "bar",
        }
    return salida


def clave_de_informe(handler: str) -> Optional[str]:
    """La clave del catálogo del motor de un id del registro (casi siempre la misma)."""
    for m in metricas_de_semilla():
        if m.get("tipo") == "calculada" and m.get("handler") == handler:
            return m["clave"]
    return None


@lru_cache(maxsize=None)
def metricas_de_alerta() -> dict[str, str]:
    """Clave de alerta (sin prefijo) → etiqueta en castellano (el antiguo `SUPPORTED_METRICS`)."""
    return {m["alerta"]: (m.get("etiqueta") or {}).get("es") or m["alerta"]
            for m in (_leer("metricas_series").get("metricas") or []) if m.get("alerta")}


def clave_de_alerta(clave: str) -> str:
    """`serie_revenue` → `revenue`; una clave sin prefijo se devuelve igual (reglas guardadas antes de F5)."""
    if clave and clave.startswith(PREFIJO_SERIE) and clave[len(PREFIJO_SERIE):] in metricas_de_alerta():
        return clave[len(PREFIJO_SERIE):]
    return clave


def etiquetas_i18n(clave: str) -> dict:
    """Etiqueta es/en/zh de una métrica de producto (vacío si no es de la semilla)."""
    return dict((ficha(clave) or {}).get("etiqueta") or {})


def ocultas_para(db, usuario) -> set[str]:
    """Ids del registro que el explorador de informes no debe ofrecer a `usuario` (F5).

    Las que la empresa retiró en su catálogo y las que exigen una capacidad que no tiene. El
    superadministrador lo ve todo. Si la empresa aún no tiene catálogo sembrado, solo cuenta la
    capacidad (la semilla llega en el arranque).
    """
    if getattr(usuario, "is_superadmin", False):
        return set()
    from app.core.capacidades import capacidades_de
    caps = set(capacidades_de(db, usuario))
    ocultas: set[str] = set()
    por_clave = {}
    for handler in catalogo_de_informes():
        clave = clave_de_informe(handler) or handler
        por_clave[clave] = handler
        necesaria = capacidad_de(clave)
        if necesaria and necesaria not in caps:
            ocultas.add(handler)
    org = getattr(usuario, "organization_id", None)
    if org:
        from app.models.analitica import AnaliticaMetrica
        for (clave,) in db.query(AnaliticaMetrica.clave).filter(
                AnaliticaMetrica.organization_id == org, AnaliticaMetrica.estado == "retirada"):
            if clave in por_clave:
                ocultas.add(por_clave[clave])
    return ocultas
