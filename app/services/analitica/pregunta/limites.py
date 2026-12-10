"""Límites de la pregunta en lenguaje natural (docs/MOTOR_ANALITICO.md §11.5).

- **Ritmo**: `ANALITICA_PREGUNTAS_POR_MINUTO` por persona (por empresa). Se cuenta en la base
  (vale con varios procesos): filas de `analitica_preguntas` de la persona en los últimos 60 s
  con `respuesta` no nula, que es la marca de la fila FINAL de cada pregunta (los rechazos
  intermedios y las filas auxiliares no cuentan).
- **Gasto**: `ANALITICA_GASTO_DIARIO_USD` por empresa, sumando el `AIUsageLog` del módulo
  `analitica` desde las 00:00 UTC. Además `call_ai` aplica el tope general de la empresa
  (`AI_DAILY_BUDGET_USD`) y el interruptor/tope por persona del módulo (Gobierno de IA).
- **Ajustes del flujo**: reintentos, umbral de claridad, memoria, filas a la IA y tokens.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func

from app.services.analitica.ajustes import ajuste
from app.services.formato_regional import resolver_idioma
from app.services.traduccion.idiomas import IDIOMAS_DE_OPERADOR

#: Módulo de IA del motor (`MODULOS_DE_IA`): ruta de proveedor, interruptor y registro de uso.
MODULO_IA = "analitica"
#: Idiomas obligatorios de la respuesta (operadores es/en/zh).
IDIOMAS = IDIOMAS_DE_OPERADOR


@dataclass(frozen=True)
class AjustesPregunta:
    por_minuto: int
    gasto_diario: float
    reintentos: int
    umbral_claridad: int
    memoria_turnos: int
    filas_a_la_ia: int
    tokens_max: int


def ajustes_pregunta(db, org: str) -> AjustesPregunta:
    return AjustesPregunta(
        por_minuto=max(0, int(ajuste(db, "ANALITICA_PREGUNTAS_POR_MINUTO", org))),
        gasto_diario=max(0.0, float(ajuste(db, "ANALITICA_GASTO_DIARIO_USD", org))),
        reintentos=max(0, min(5, int(ajuste(db, "ANALITICA_REINTENTOS", org)))),
        umbral_claridad=max(0, min(10, int(ajuste(db, "ANALITICA_UMBRAL_CLARIDAD", org)))),
        memoria_turnos=max(0, min(30, int(ajuste(db, "ANALITICA_MEMORIA_TURNOS", org)))),
        filas_a_la_ia=max(0, min(200, int(ajuste(db, "ANALITICA_FILAS_A_LA_IA", org)))),
        tokens_max=max(200, int(ajuste(db, "ANALITICA_TOKENS_MAX", org))),
    )


def idioma_valido(idioma: Optional[str]) -> str:
    """`idioma` si es de operador; si no, la cadena (petición → instalación), PENDIENTE 64."""
    from app.core.idioma_de_la_peticion import actual
    return resolver_idioma(idioma, actual(), admitidos=IDIOMAS)


def preguntas_ultimo_minuto(db, org: str, user_id: str) -> int:
    from app.models.analitica import AnaliticaPregunta
    desde = datetime.now(timezone.utc) - timedelta(seconds=60)
    return int(db.query(func.count(AnaliticaPregunta.id)).filter(
        AnaliticaPregunta.organization_id == org, AnaliticaPregunta.user_id == user_id,
        AnaliticaPregunta.respuesta.isnot(None), AnaliticaPregunta.created_at >= desde).scalar() or 0)


def comprobar_ritmo(db, org: str, user_id: str, ajustes: AjustesPregunta) -> None:
    """429 `analitica_limite_por_minuto` si la persona pasó su cuota (0 = sin límite)."""
    from app.core.codigos_de_error import error
    if ajustes.por_minuto and preguntas_ultimo_minuto(db, org, user_id) >= ajustes.por_minuto:
        raise error(429, "analitica_limite_por_minuto", {"Retry-After": "60"}, n=ajustes.por_minuto)


def gasto_de_hoy(db, org: str) -> float:
    from app.db.session import sin_filtro_de_tenant
    from app.models.ai_providers import AIUsageLog
    inicio = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    with sin_filtro_de_tenant(db):
        return float(db.query(func.sum(AIUsageLog.cost_usd)).filter(
            AIUsageLog.organization_id == org, AIUsageLog.module == MODULO_IA,
            AIUsageLog.created_at >= inicio, AIUsageLog.success == True,  # noqa: E712  comparación SQL
        ).scalar() or 0)


def comprobar_gasto(db, org: str, ajustes: AjustesPregunta) -> None:
    """429 `analitica_tope_de_gasto` si la empresa llegó a su tope diario del motor (0 = sin tope)."""
    from app.core.codigos_de_error import error
    if ajustes.gasto_diario > 0 and gasto_de_hoy(db, org) >= ajustes.gasto_diario:
        raise error(429, "analitica_tope_de_gasto", tope=f"{ajustes.gasto_diario:.2f}")


def comprobar_modulo(db, org: str, user_id: str) -> None:
    """El interruptor y el tope por persona del módulo `analitica` en Gobierno de IA."""
    from app.core.modulos_ia import comprobar_modulo as _comprobar
    _comprobar(db, org, MODULO_IA, user_id)
