"""Generador ÚNICO de informes sobre el catálogo del motor (24-11-2026, cierre de F5).

Docs: docs/MOTOR_ANALITICO.md §15.1. La lógica está en `app/services/analitica/informes.py`.
Sustituye a `/reports/*` (constructor de entidades), `/bi/reports/v2/*` (presets, plantillas y
diseños), `/bi/intelligence/reports/*` y `/billing-reports/report-catalog/*`.

Capacidades: ver y ejecutar con `analitica.metricas` e `informes.usar`; guardar y borrar con
`informes.gestionar`; exportar además con `exportar.usar`. Dentro, el motor aplica el alcance de
quien pide, la certificación y la capacidad de cada métrica.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.services.analitica import informes
from app.services.formato_regional import IDIOMA_DE_RESPALDO

router = APIRouter()


def _idioma(request: Request) -> str:
    valor = (request.headers.get("x-idioma") or request.headers.get("accept-language") or IDIOMA_DE_RESPALDO)[:2].lower()
    return valor if valor in ("es", "en", "zh") else IDIOMA_DE_RESPALDO


class BloqueIn(BaseModel):
    metrica: str = Field(..., min_length=1, max_length=80)
    dimensiones: list[str] = Field(default_factory=list, max_length=10)
    periodo: Literal["sin_periodo", "mes_en_curso", "ultimos_3_meses", "ultimos_12_meses",
                     "proximas_12_semanas"] = "sin_periodo"
    grano: Optional[Literal["day", "week", "month", "quarter", "year"]] = None
    limite: int = Field(0, ge=0, le=100000)
    filtros: list[dict[str, Any]] = Field(default_factory=list, max_length=20)


class InformeIn(BaseModel):
    #: Con la clave de un informe de sistema se guarda la personalización de la empresa.
    clave: Optional[str] = Field(None, max_length=120)
    nombre: str = Field("", max_length=255)
    descripcion: str = Field("", max_length=500)
    categoria: str = Field("otros", max_length=50)
    grafico: str = Field("table", max_length=30)
    is_public: bool = False
    bloques: list[BloqueIn] = Field(..., min_length=1, max_length=informes.MAX_BLOQUES)


def _datos(body: InformeIn) -> dict:
    d = body.model_dump()
    d["bloques"] = [b.model_dump(exclude_none=True) for b in body.bloques]
    return d


@router.get("/informes", summary="Informes del generador único (de sistema y guardados)")
def listar_informes(request: Request, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                    _uso: User = Depends(requiere_capacidad("informes.usar"))):
    return APIListResponse.ok(items=informes.listar(db, current_user, idioma=_idioma(request)))


@router.get("/informes/{clave}", summary="Un informe (clave de sistema, alias de preset antiguo o id)")
def ver_informe(clave: str, request: Request, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                _uso: User = Depends(requiere_capacidad("informes.usar"))):
    return APIResponse.ok(data=informes.obtener(db, current_user, clave, idioma=_idioma(request)))


@router.post("/informes", summary="Guardar un informe (o personalizar uno de sistema)", status_code=201)
def crear_informe(body: InformeIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                  _gestion: User = Depends(requiere_capacidad("informes.gestionar"))):
    return APIResponse.ok(data=informes.guardar(db, current_user, _datos(body)))


@router.put("/informes/{informe_id}", summary="Cambiar un informe guardado")
def cambiar_informe(informe_id: str, body: InformeIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                    _gestion: User = Depends(requiere_capacidad("informes.gestionar"))):
    return APIResponse.ok(data=informes.guardar(db, current_user, _datos(body), informe_id=informe_id))


@router.delete("/informes/{informe_id}", summary="Borrar un informe guardado (o volver al de sistema)")
def borrar_informe(informe_id: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                   _gestion: User = Depends(requiere_capacidad("informes.gestionar"))):
    informes.borrar(db, current_user, informe_id)
    return APIResponse.ok(data={"ok": True, "id": informe_id})


def _registrar_acceso(db: Session, request: Request, usuario: User, ficha: dict, accion: str) -> None:
    """Ver y exportar un informe queda en el registro de accesos de Gobierno del dato.

    01-12-2026: al retirar `/reports/*` nadie llamaba ya a `registrar_acceso`, y la pantalla de
    accesos BI (`/bi/governance/audit/access`) se quedó vacía. Con el nombre legible, nunca el id.
    """
    from app.services.bi_governance_service import registrar_acceso
    registrar_acceso(db, request, usuario, "report", str(ficha.get("clave") or ficha.get("id") or ""), accion,
                     etiqueta=ficha.get("nombre") or None)


@router.post("/informes/{clave}/ejecutar", summary="Ejecutar un informe (cada bloque auditado y con recibo)")
def ejecutar_informe(clave: str, request: Request, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                     _uso: User = Depends(requiere_capacidad("informes.usar"))):
    resultado = informes.ejecutar(db, current_user, clave, idioma=_idioma(request))
    _registrar_acceso(db, request, current_user, resultado["informe"], "view")
    return APIResponse.ok(data=resultado)


@router.post("/informes/{clave}/exportar", summary="Exportar un informe (CSV, XLSX o PDF; auditado)")
def exportar_informe(clave: str, request: Request, formato: Literal["csv", "xlsx", "pdf"] = Query("csv"),
                     db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.metricas")),
                     _uso: User = Depends(requiere_capacidad("informes.usar")),
                     _exportar: User = Depends(requiere_capacidad("exportar.usar"))):
    from app.api.descargas import respuesta_de_descarga
    idioma = _idioma(request)
    descarga = informes.exportar_informe(db, current_user, clave, formato, idioma=idioma)
    _registrar_acceso(db, request, current_user, informes.obtener(db, current_user, clave, idioma=idioma), "export")
    return respuesta_de_descarga(descarga)
