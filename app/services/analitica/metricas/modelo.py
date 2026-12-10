"""Contratos de las métricas: la definición gobernada y la intención que la consulta.

`MetricQuery` es lo que DECIDE quien pregunta (la pantalla, Nexus o el modelo de lenguaje
en F2): qué métrica, qué dimensiones, qué filtros, qué ventana temporal. No contiene SQL.
El SQL lo compone `compilador.py` desde la `DefinicionMetrica` guardada: misma intención,
mismo SQL, mismo número.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator
from app.core.topes_de_texto import TextoCodigo

FilterOp = Literal["eq", "ne", "lt", "lte", "gt", "gte", "in", "not_in", "between", "is_null"]
Granularity = Literal["day", "week", "month", "quarter", "year"]
GRANOS: tuple[str, ...] = ("day", "week", "month", "quarter", "year")


class _SinNulos(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def _null_es_ausente(cls, data: Any) -> Any:
        # Un `null` explícito significa «no aplica», igual que omitir la clave.
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if v is not None}
        return data


class MetricFilter(_SinNulos):
    """Una condición sobre una columna. El valor NUNCA se concatena: va como literal."""
    column: str = Field(max_length=200)
    op: FilterOp = "eq"
    values: list[Any] = Field(default_factory=list, max_length=500)


class TimeWindow(_SinNulos):
    """Ventana temporal (inicio y fin INCLUSIVOS, ISO o relativos) y grano de la serie."""
    column: Optional[str] = Field(None, max_length=200)   # vacío = la `columna_fecha` de la entidad base
    start: Optional[str] = Field(None, max_length=60)
    end: Optional[str] = Field(None, max_length=60)
    granularity: Optional[Granularity] = None


class MetricQuery(_SinNulos):
    metric: str = Field(max_length=80)
    dimensions: list[TextoCodigo] = Field(default_factory=list, max_length=10)
    filters: list[MetricFilter] = Field(default_factory=list, max_length=20)
    time: Optional[TimeWindow] = None
    order_by: Optional[str] = Field(None, max_length=200)
    descending: bool = True
    # 0 o negativo = sin límite pedido (se usa el máximo de la empresa), nunca «una fila».
    limit: int = 1000


@dataclass(frozen=True)
class DefinicionMetrica:
    """Lo que define QUÉ se calcula (la huella sale de aquí: `version.py`)."""
    clave: str
    tipo: str = "declarativa"
    expresion: str = ""
    entidad_base: Optional[str] = None
    dimensiones: tuple[str, ...] = ()
    filtros_defecto: dict = field(default_factory=dict)
    grano: Optional[str] = None
    handler: Optional[str] = None


def definicion_de_semilla(m: dict) -> DefinicionMetrica:
    return DefinicionMetrica(clave=m["clave"], tipo=m.get("tipo", "declarativa"), expresion=m.get("expresion") or "",
                             entidad_base=m.get("entidad_base"), dimensiones=tuple(m.get("dimensiones") or ()),
                             filtros_defecto=dict(m.get("filtros_defecto") or {}), grano=m.get("grano"),
                             handler=m.get("handler"))


def definicion_de_fila(fila) -> DefinicionMetrica:
    from app.services.analitica.ajustes import cargar
    return DefinicionMetrica(clave=fila.clave, tipo=fila.tipo or "declarativa", expresion=fila.expresion or "",
                             entidad_base=fila.entidad_base, dimensiones=tuple(cargar(fila.dimensiones, []) or ()),
                             filtros_defecto=dict(cargar(fila.filtros_defecto, {}) or {}), grano=fila.grano,
                             handler=fila.handler)


#: Lista blanca de gráficos (si no se sabe dibujar, tabla).
GRAFICOS: tuple[str, ...] = ("table", "bar_chart", "line_chart", "timeseries_line", "area_chart", "pie_chart",
                             "scatter_chart", "heatmap", "funnel_chart", "combo_chart", "kpi_card", "map_points")
