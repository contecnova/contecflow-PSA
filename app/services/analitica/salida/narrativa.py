"""El texto de la respuesta, en el idioma de quien pregunta (docs/MOTOR_ANALITICO.md §11.9).

- Con `ANALITICA_FILAS_A_LA_IA` > 0 lo redacta el modelo de la empresa con una muestra de
  como mucho esas filas (ya filtradas por la política: sin columnas que la persona no pueda
  ver) y pasa por los guardarraíles de salida de `call_ai`.
- Con 0, o si la IA falla, el texto es **determinista** (plantillas es/en/zh): no se envía
  ningún dato al modelo y la respuesta sigue llegando.
"""
from __future__ import annotations

from typing import Any, Optional
from app.services.formato_regional import IDIOMA_DE_RESPALDO

_PLANTILLAS = {
    "es": {"vacio": "No hay datos para esta pregunta con los filtros aplicados. Prueba a ampliar el periodo o los filtros.",
           "uno": "{col}: {valor}.",
           "filas": "{n} filas de resultado.",
           "filas_trunc": "{n} filas de resultado (truncado al máximo permitido).",
           "metrica": "Calculado con la métrica certificada «{m}».",
           "metrica_borrador": "Calculado con la métrica «{m}» (sin certificar).",
           "sql": "Calculado con una consulta validada por la política de seguridad.",
           "cambio": "{m} pasa de {a} a {b} ({d}; {p}).",
           "periodo": "Periodo: {p}.",
           "total": "Total de {col}: {valor}."},
    "en": {"vacio": "There is no data for this question with the filters applied. Try widening the period or the filters.",
           "uno": "{col}: {valor}.",
           "filas": "{n} result rows.",
           "filas_trunc": "{n} result rows (truncated to the allowed maximum).",
           "metrica": "Calculated with the certified metric «{m}».",
           "metrica_borrador": "Calculated with the metric «{m}» (not certified).",
           "sql": "Calculated with a query validated by the security policy.",
           "cambio": "{m} goes from {a} to {b} ({d}; {p}).",
           "periodo": "Period: {p}.",
           "total": "Total {col}: {valor}."},
    "zh": {"vacio": "在当前筛选条件下没有此问题的数据。请尝试扩大时间范围或放宽筛选条件。",
           "uno": "{col}：{valor}。",
           "filas": "共 {n} 行结果。",
           "filas_trunc": "共 {n} 行结果（已截断至允许的最大值）。",
           "metrica": "使用已认证指标「{m}」计算。",
           "metrica_borrador": "使用指标「{m}」计算（未认证）。",
           "sql": "使用经安全策略验证的查询计算。",
           "cambio": "{m} 从 {a} 变为 {b}（{d}；{p}）。",
           "periodo": "期间：{p}。",
           "total": "{col}合计：{valor}。"},
}


def plantilla(idioma: str, clave: str, **datos: Any) -> str:
    textos = _PLANTILLAS.get(idioma) or _PLANTILLAS[IDIOMA_DE_RESPALDO]
    try:
        return textos[clave].format(**datos)
    except (KeyError, ValueError):
        return textos.get(clave, "")


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}".rstrip("0").rstrip(".") if abs(v) < 1e15 else str(v)
    return str(v)


def determinista(idioma: str, *, accion: str, metrica: Optional[dict], columnas: list, filas: list,
                 truncado: bool, periodo: str = "", totales: Optional[dict] = None) -> str:
    """Sin modelo. `columnas` con su etiqueta de negocio y filas sin ids (`salida/legible.py`)."""
    partes = []
    if periodo:
        partes.append(plantilla(idioma, "periodo", p=periodo))
    if not filas:
        partes.append(plantilla(idioma, "vacio"))
    elif len(filas) == 1 and len(columnas) <= 3:
        partes.append(" ".join(plantilla(idioma, "uno", col=c, valor=_fmt(v)) for c, v in zip(columnas, filas[0], strict=False)))
    else:
        partes.append(plantilla(idioma, "filas_trunc" if truncado else "filas", n=len(filas)))
        for col, valor in (totales or {}).items():
            partes.append(plantilla(idioma, "total", col=col, valor=_fmt(valor)))
    if accion in ("metrica", "explicar") and metrica:
        clave = "metrica" if metrica.get("estado") == "certificada" else "metrica_borrador"
        partes.append(plantilla(idioma, clave, m=metrica.get("etiqueta") or metrica.get("clave")))
    elif accion == "sql":
        partes.append(plantilla(idioma, "sql"))
    return " ".join(p for p in partes if p)


def redactar(db, usuario, org: str, idioma: str, ajustes, *, pregunta: str, como: str, columnas: list,
             filas: list, truncado: bool, verificacion: list, respaldo: str, periodo: str = "",
             totales: Optional[dict] = None, unidades: Optional[dict] = None):
    """(texto, uso): el del modelo si se puede; si no, `respaldo` (determinista) y uso vacío."""
    from app.services.analitica.pregunta import ia, prompts
    if ajustes.filas_a_la_ia <= 0 or not filas:
        return respaldo, ia.Uso()
    from app.services.analitica.motor.ejecutar import filas_json
    muestra = filas_json(filas[:ajustes.filas_a_la_ia])
    try:
        texto, uso = ia.llamar(db, usuario, org, prompts.sistema_respuesta(idioma),
                               prompts.mensaje_respuesta(pregunta, como, columnas, muestra, len(filas), truncado,
                                                         verificacion, periodo=periodo, totales=totales,
                                                         unidades=unidades), ajustes)
    except ia.IANoDisponible:
        return respaldo, ia.Uso()
    texto = (texto or "").strip()
    return (texto[:4000] if texto else respaldo), uso
