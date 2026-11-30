"""«¿Por qué ha subido X?»: descomposición del cambio de una métrica (docs/MOTOR_ANALITICO.md §11.10).

Determinista y gobernada: la métrica (certificada) se consulta DOS veces por el camino
único (`servicio.consultar_metrica`: enrutada, auditada y con recibo cada una), una por
periodo, y si se pide una dimensión, desglosada por ella. Después:

- total A, total B, diferencia y variación %;
- por cada valor de la dimensión: A, B, diferencia y **aporte** al cambio total (la suma
  de aportes es el 100 %), ordenado por el tamaño de la diferencia;
- lo que aparece o desaparece entre periodos cuenta con 0 en el otro.

Vale para métricas aditivas (sumas, recuentos). En ratios y medias el aporte por dimensión
no suma el total: se avisa (`avisos`) y se enseñan A, B y la diferencia sin aporte.
El modelo de lenguaje no calcula nada: como mucho elige métrica, periodos y dimensión.
"""
from __future__ import annotations

from typing import Optional

from app.services.analitica.metricas.modelo import MetricQuery, TimeWindow

MAX_CONTRIBUCIONES = 15
_NO_ADITIVAS = ("AVG(", "/", "PERCENTILE", "MEDIAN")


def _valor(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _pct(a: float, b: float) -> Optional[float]:
    return None if a == 0 else round((b - a) / abs(a) * 100, 2)


def explicar(db, usuario, clave: str, periodo_a: dict, periodo_b: dict, *, dimension: Optional[str] = None,
             org_id: Optional[str] = None, canal: str = "api", pregunta: Optional[str] = None,
             conversacion_id: Optional[str] = None, idioma: str = "es", preferencia: str = "auto") -> dict:
    from app.core.codigos_de_error import error
    from app.services.analitica import servicio
    from app.services.analitica.ajustes import cargar
    from app.services.analitica.metricas.gobierno import cargar_metrica

    org = servicio._org_de(usuario, org_id)
    m = cargar_metrica(db, org, clave)
    dims = [str(d) for d in (cargar(m.dimensiones, []) or [])]
    if dimension and dimension not in dims:
        raise error(422, "analitica_dimension_no_valida", dimension=dimension, clave=clave)
    for nombre, p in (("periodo_a", periodo_a), ("periodo_b", periodo_b)):
        if not isinstance(p, dict) or not (p.get("start") or p.get("end")):
            raise error(422, "analitica_campo_no_valido", campo=nombre)
    texto = pregunta or f"explicar {clave}"
    resultados = []
    for etiqueta, p in (("a", periodo_a), ("b", periodo_b)):
        consulta = MetricQuery(metric=clave, dimensions=[dimension] if dimension else [],
                               time=TimeWindow(start=p.get("start"), end=p.get("end")), limit=0)
        resultados.append(servicio.consultar_metrica(
            db, usuario, clave, consulta, org_id=org, canal=canal, preferencia=preferencia,
            pregunta=f"{texto} [periodo {etiqueta}: {p.get('start') or ''}..{p.get('end') or ''}]",
            idioma=idioma, conversacion_id=conversacion_id))
    ra, rb = resultados

    def mapa(r) -> dict:
        if not r["filas"]:
            return {}
        if dimension:
            # 30-11-2026: una dimensión-id llega como código y nombre (varias columnas, `metricas/compilador.py`):
            # la clave es la etiqueta entera y las filas con la misma etiqueta se suman (no se pisan).
            salida: dict = {}
            for f in r["filas"]:
                clave_fila = " · ".join(str(x) for x in f[:-1] if x is not None) or "∅"
                salida[clave_fila] = salida.get(clave_fila, 0.0) + _valor(f[-1])
            return salida
        return {"total": sum(_valor(f[-1]) for f in r["filas"])}

    va, vb = mapa(ra), mapa(rb)
    total_a, total_b = sum(va.values()), sum(vb.values())
    diferencia = total_b - total_a
    aditiva = not any(t in (m.expresion or "").upper() for t in _NO_ADITIVAS) and m.tipo == "declarativa"
    avisos = [] if aditiva else ["analitica_cambio_no_aditivo"]
    filas = []
    for k in set(va) | set(vb):
        a, b = va.get(k, 0.0), vb.get(k, 0.0)
        aporte = round((b - a) / diferencia * 100, 2) if aditiva and diferencia else None
        filas.append([k, a, b, round(b - a, 6), aporte])
    filas.sort(key=lambda f: -abs(f[3]))
    columnas = [dimension or "total", "periodo_a", "periodo_b", "diferencia", "aporte_pct"]
    return {
        "metrica": {**(rb.get("metrica") or {}), "clave": m.clave},
        "periodo_a": periodo_a, "periodo_b": periodo_b, "dimension": dimension,
        "resumen": {"total_a": total_a, "total_b": total_b, "diferencia": round(diferencia, 6),
                    "variacion_pct": _pct(total_a, total_b), "aditiva": aditiva},
        "columnas": columnas, "filas": filas[:MAX_CONTRIBUCIONES], "truncado": len(filas) > MAX_CONTRIBUCIONES,
        "motor": rb["motor"], "alcance": rb["alcance"],
        "recibos": [r["recibo"] for r in resultados if r.get("recibo")],
        "recibo": rb.get("recibo"), "pregunta_ids": [ra["pregunta_id"], rb["pregunta_id"]],
        "pregunta_id": rb["pregunta_id"], "sql": rb.get("sql"), "avisos": [*avisos, *rb.get("avisos", [])],
        "ms": (ra.get("ms") or 0) + (rb.get("ms") or 0),
    }
