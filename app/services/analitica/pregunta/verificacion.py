"""¿La respuesta responde a ESTA pregunta? (docs/MOTOR_ANALITICO.md §11.8).

Comprobaciones deterministas tras ejecutar, baratas y explicables. Cada una sale como
`{"nombre", "estado", "codigo", "datos"}` con `estado` en `ok`, `fallo`, `atencion` o
`sin_evaluar` y `codigo = "<nombre>.<estado>"` (la pantalla lo traduce: es/en/zh). Un
`sin_evaluar` no es un aprobado: dice que no se pudo mirar.

| Comprobación | Cuándo se evalúa | Qué mira |
|---|---|---|
| `gobernada` | siempre | métrica certificada (ok), calculada (ok) o SQL del modelo (atención) |
| `ventana_temporal` | la pregunta nombra un periodo | la consulta filtra por una fecha |
| `serie_temporal` | pide evolución | agrupa por fecha o grano; más de un punto |
| `desglose` | pide «por X» | el resultado tiene una columna de desglose |
| `ranking` | pide un top | ordena y limita |
| `escalar` | pide un total | una sola fila |
| `porcentaje`, `media`, `distintos` | lo pide (solo SQL) | división/AVG/DISTINCT |
| `vacio`, `truncado` | siempre | filas 0 o LIMIT alcanzado |
| `frescura` | siempre | en directo (ok) o antigüedad del almacén |

Los patrones de intención son datos por idioma: `app/data/analitica/verificacion/{es,en,zh}.yaml`.
Una pregunta se mira con los patrones de los tres idiomas (puede venir mezclada).
Los `fallo` de un plan del modelo disparan un intento de corrección (flujo.py).
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional
import yaml

logger = logging.getLogger("contecflow.analitica")

DIR_PATRONES = Path(__file__).resolve().parents[3] / "data" / "analitica" / "verificacion"
TIPOS = ("ventana_temporal", "serie_temporal", "desglose", "escalar", "porcentaje", "ranking", "distintos",
         "media", "cambio")
TIPOS_DE_FECHA = ("fecha", "fecha_hora")


@lru_cache(maxsize=1)
def _patrones() -> dict[str, re.Pattern]:
    por_tipo: dict[str, list[str]] = {t: [] for t in TIPOS}
    for fichero in sorted(DIR_PATRONES.glob("*.yaml")):
        try:
            datos = yaml.safe_load(fichero.read_text(encoding="utf-8")) or {}
        except Exception:  # un fichero roto no apaga la verificación
            logger.warning("analitica: patrones de verificación no legibles en %s", fichero, exc_info=True)
            continue
        for tipo, lista in (datos.get("patrones") or {}).items():
            if tipo in por_tipo:
                por_tipo[tipo].extend(str(p) for p in lista or [])
    return {t: re.compile("|".join(f"(?:{p})" for p in ps), re.IGNORECASE) for t, ps in por_tipo.items() if ps}


def intenciones(pregunta: str) -> set[str]:
    texto = pregunta or ""
    return {t for t, patron in _patrones().items() if patron.search(texto)}


def _c(nombre: str, estado: str, **datos) -> dict:
    return {"nombre": nombre, "estado": estado, "codigo": f"{nombre}.{estado}", "datos": datos}


# ── Lectura del SQL del modelo (sqlglot) ─────────────────────────────────────

def _arbol(sql: Optional[str]):
    if not sql:
        return None
    try:
        import sqlglot
        return sqlglot.parse_one(sql, read="postgres")
    except Exception:
        logger.debug("_arbol: excepcion ignorada", exc_info=True)
        return None


def _columnas_en(nodo) -> set[str]:
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp
    return {c.name.lower() for c in nodo.find_all(exp.Column)} if nodo is not None else set()


def _sql_filtra_por(arbol, columnas: set[str]) -> bool:
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp
    if arbol is None:
        return False
    return any(_columnas_en(w) & columnas for w in arbol.find_all(exp.Where))


def _sql_agrupa_por_fecha(arbol, columnas: set[str]) -> bool:
    # import tardío: sqlglot no se carga al arrancar
    from sqlglot import exp
    if arbol is None:
        return False
    for g in arbol.find_all(exp.Group):
        if _columnas_en(g) & columnas or any(isinstance(f, (exp.DateTrunc, exp.TimestampTrunc))
                                             for f in g.find_all(exp.Func)):
            return True
    return False


def _sql_tiene(arbol, *tipos) -> bool:
    if arbol is None:
        return False
    return any(True for _ in arbol.find_all(*tipos))


# ── Comprobaciones ───────────────────────────────────────────────────────────

def _columnas_de_fecha(esquema) -> set[str]:
    salida = set()
    for e in (esquema.activas() if esquema is not None else []):
        if e.columna_fecha:
            salida.add(e.columna_fecha.lower())
        salida |= {c.nombre.lower() for c in e.columnas if c.tipo in TIPOS_DE_FECHA}
    return salida


def _es_numero(v: Any) -> bool:
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, (int, float)):
        return True
    try:
        float(str(v))
        return True
    except ValueError:
        return False


def _edad_min(frescura: Optional[str]) -> Optional[float]:
    if not frescura:
        return None
    try:
        momento = datetime.fromisoformat(str(frescura).replace("Z", "+00:00"))
    except ValueError:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - momento).total_seconds() / 60)


@dataclass
class _Caso:
    """Lo que se mira de una respuesta: qué pide la pregunta y cómo se ha contestado."""
    pide: set
    es_metrica: bool
    arbol: Any            # árbol del SQL del modelo (None si es una métrica)
    fechas: set
    consulta: dict
    tiempo: dict          # la ventana temporal de la consulta
    dims: list            # dimensiones de la consulta, sin entidad y en minúsculas
    columnas: list
    filas: list


def _gobernada(caso: _Caso, metrica: Optional[dict]) -> dict:
    if not caso.es_metrica:
        return _c("gobernada", "atencion", origen="sql_del_modelo")
    estado = (metrica or {}).get("estado")
    return _c("gobernada", "ok" if estado == "certificada" else "atencion", metrica=(metrica or {}).get("clave"),
              version=(metrica or {}).get("version"))


def _ventana_temporal(caso: _Caso) -> Optional[dict]:
    if "ventana_temporal" not in caso.pide:
        return None
    if caso.es_metrica:
        ok = bool(caso.tiempo.get("start") or caso.tiempo.get("end")) or any(
            (f.get("column") or "").lower() in caso.fechas for f in caso.consulta.get("filters") or [])
    else:
        ok = _sql_filtra_por(caso.arbol, caso.fechas)
    return _c("ventana_temporal", "ok" if ok else "fallo")


def _serie_temporal(caso: _Caso) -> Optional[dict]:
    if "serie_temporal" not in caso.pide:
        return None
    if caso.es_metrica:
        ok = bool(caso.tiempo.get("granularity")) or bool(set(caso.dims) & caso.fechas)
    else:
        ok = _sql_agrupa_por_fecha(caso.arbol, caso.fechas)
    estado = "ok" if ok else "fallo"
    if ok and len(caso.filas) <= 1:
        estado = "atencion"
    return _c("serie_temporal", estado, puntos=len(caso.filas))


def _desglose(caso: _Caso) -> Optional[dict]:
    pide = caso.pide
    if "desglose" not in pide or "cambio" in pide or "serie_temporal" in pide:
        return None
    columnas, filas = caso.columnas, caso.filas
    hay_categoria = len(columnas) >= 2 and any(
        not all(_es_numero(f[i]) for f in filas if f[i] is not None) for i in range(len(columnas)) if filas)
    ok = bool(caso.dims) if caso.es_metrica else (len(columnas) >= 2 and (hay_categoria or not filas))
    return _c("desglose", "ok" if ok else "fallo", columnas=len(columnas))


def _ranking(caso: _Caso) -> Optional[dict]:
    if "ranking" not in caso.pide:
        return None
    if caso.es_metrica:
        ok = bool(caso.consulta.get("order_by")) or bool(caso.dims)
    else:
        # import tardío: sqlglot no se carga al arrancar
        from sqlglot import exp
        ok = _sql_tiene(caso.arbol, exp.Order) and _sql_tiene(caso.arbol, exp.Limit)
    return _c("ranking", "ok" if ok else "fallo")


def _escalar(caso: _Caso) -> Optional[dict]:
    if "escalar" not in caso.pide or caso.pide & {"desglose", "serie_temporal", "ranking"}:
        return None
    return _c("escalar", "ok" if len(caso.filas) <= 1 else "atencion", filas=len(caso.filas))


def _solo_en_sql(caso: _Caso) -> list[dict]:
    """Porcentaje, media, distintos (solo se pueden mirar en el SQL del modelo)."""
    salida = []
    for nombre in ("porcentaje", "media", "distintos"):
        if nombre not in caso.pide:
            continue
        if caso.es_metrica:
            salida.append(_c(nombre, "sin_evaluar"))
            continue
        # import tardío: sqlglot no se carga al arrancar
        from sqlglot import exp
        tipos = {"porcentaje": (exp.Div,), "media": (exp.Avg, exp.Div), "distintos": (exp.Distinct,)}[nombre]
        salida.append(_c(nombre, "ok" if _sql_tiene(caso.arbol, *tipos) else "atencion"))
    return salida


def _frescura(decision: Optional[dict], frescura_reciente_min: int) -> dict:
    decision = decision or {}
    if decision.get("en_directo", True):
        return _c("frescura", "ok", motor=decision.get("motor"))
    edad = _edad_min(decision.get("frescura"))
    estado = "atencion" if edad is None or edad > frescura_reciente_min else "ok"
    return _c("frescura", estado, motor=decision.get("motor"), minutos=None if edad is None else int(edad))


#: Comprobaciones de intención, en el orden en que salen (cada una, None si no aplica).
_DE_INTENCION = (_ventana_temporal, _serie_temporal, _desglose, _ranking, _escalar)


def verificar(pregunta: str, *, accion: str, consulta: Optional[dict], sql_modelo: Optional[str],
              columnas: list, filas: list, truncado: bool, decision: Optional[dict], metrica: Optional[dict],
              esquema=None, frescura_reciente_min: int = 60) -> list[dict]:
    pide = intenciones(pregunta)
    es_metrica = accion in ("metrica", "explicar")
    arbol = None if es_metrica else _arbol(sql_modelo)
    fechas = _columnas_de_fecha(esquema)
    consulta = consulta or {}
    caso = _Caso(pide=pide, es_metrica=es_metrica, arbol=arbol, fechas=fechas, consulta=consulta,
                 tiempo=consulta.get("time") or {},
                 dims=[str(d).split(".")[-1].lower() for d in consulta.get("dimensions") or []],
                 columnas=columnas, filas=filas)
    checks = [_gobernada(caso, metrica)]
    checks += [c for c in (comprobar(caso) for comprobar in _DE_INTENCION) if c is not None]
    checks += _solo_en_sql(caso)
    # Vacío y truncado
    checks.append(_c("vacio", "atencion" if not filas else "ok", filas=len(filas)))
    if truncado:
        checks.append(_c("truncado", "atencion", filas=len(filas)))
    checks.append(_frescura(decision, frescura_reciente_min))
    return checks


def fallos(checks: list[dict]) -> list[dict]:
    return [c for c in checks if c["estado"] == "fallo"]


_TEXTO_FALLO = {
    "ventana_temporal": "la pregunta nombra un periodo y el plan no filtra por fecha",
    "serie_temporal": "la pregunta pide una evolución y el plan no agrupa por fecha ni pide grano",
    "desglose": "la pregunta pide un desglose y el resultado no tiene columna de desglose",
    "ranking": "la pregunta pide un ranking y el plan no ordena y limita",
}


def texto_para_corregir(checks: list[dict]) -> str:
    """Los fallos explicados al modelo (en castellano: es el idioma de las instrucciones)."""
    return "; ".join(_TEXTO_FALLO.get(c["nombre"], c["nombre"]) for c in fallos(checks))
