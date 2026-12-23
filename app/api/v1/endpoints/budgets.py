"""Presupuestos por departamento y ejercicio.

Auditoria 2026-08 (hallazgo 22). Estas rutas vivian en
`app/api/v1/endpoints/mfa.py`, un fichero de 640 lineas con **38 rutas de ocho
dominios** —MFA, organizaciones, Slack, presupuestos, planificacion asistida,
escenarios, PDF y tokens de BI— servidas por un router llamado «mfa».

La mala ubicacion no fue solo desorden: el CRUD de organizaciones estaba
escondido ahi, y por eso nadie noto que a esos endpoints les faltaba la guarda de
superadministrador que su propio `summary` anunciaba. Fue la causa proxima del P0
numero 1 de la auditoria.

**Los paths no han cambiado.** ABAC y GRC derivan el modulo de la ruta, asi que
tocarlos alteraria los permisos en silencio.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import app.services.budgets_service as _budgets
import app.services.presupuestos_seguir as _seguir
from app.core import timeutil
from app.core.deps import requiere_capacidad
from app.core.invalidacion_por_tablas import vigilar
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User
from app.core.topes_de_texto import TextoId, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional

router = APIRouter()

# Revisión 2026-11: presupuestos con partidas, real calculado, versiones y
# aprobación. Leer es de los responsables (`require_any_manager`); crear, editar
# y aprobar lo deciden `BUDGET_MANAGER_ROLES` y `BUDGET_APPROVER_ROLES` dentro
# del servicio. Ver `app/services/budgets_service.py`.


# PENDIENTE 86 (16-12-2026): la lista, el resumen y el cuadro recorren todo lo imputado, gastado y facturado del
# ejercicio: van a la caché del panel (`PANEL_CACHE_TTL_S`). Al confirmar un cambio en estas tablas se recalculan en el
# acto; las horas y el uso de IA, que se escriben sin parar, se ven al caducar. La ficha de uno se calcula siempre.
_CACHE = "presupuestos."
vigilar(_CACHE, {"budgets", "budget_lines", "budget_campaigns", "budget_commitments", "budget_closes",
                 "budget_variance_notes", "budget_transfers", "expenses", "expense_allocations", "invoices",
                 "alm_licenses", "alm_contracts", "exchange_rates"})


def _en_cache(nombre: str, db: Session, usuario: User, calcular, respuesta: Optional[Response] = None, **filtros):
    """PENDIENTE 147: el resumen precalculado (`resumenes_precalculados`) si vale; si no, en vivo y guardado. Sin
    resumen (apagado, sin Redis, vista de plataforma), la caché del panel de siempre. La hora del cálculo va en la
    cabecera `X-Calculado-En`."""
    from app.services import resumenes_precalculados as resumenes
    from app.services.dashboard_service import con_cache_del_panel
    datos, calculado_en = resumenes.servir(
        db, _CACHE + nombre, filtros,
        lambda: con_cache_del_panel(_CACHE + nombre, db, getattr(usuario, "organization_id", None), calcular,
                                    **filtros))
    if respuesta is not None:
        respuesta.headers.update(resumenes.cabecera(calculado_en))
    return datos


class PresupuestoIn(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    ambito: Optional[str] = Field(None, pattern="^(proyecto|proyecto_previsto|departamento|area)$", max_length=largo_de_columna("budgets.ambito"))
    department: Optional[str] = Field(None, max_length=100)
    area: Optional[str] = Field(None, max_length=255)
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.project_id"))
    cliente_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.cliente_id"))
    tipo_proyecto: Optional[str] = Field(None, max_length=30)
    periodo_desde: FechaOpcional = None
    periodo_hasta: FechaOpcional = None
    currency: Optional[str] = Field(None, max_length=3)
    notes: Optional[TextoLargo] = None
    # Revisión 2026-11 (preparar a fondo)
    area_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.area_id"))
    padre_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.padre_id"))
    techo: Optional[float] = Field(None, ge=0)
    responsable_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.responsable_id"))
    campana_id: Optional[str] = Field(None, max_length=largo_de_columna("budgets.campana_id"))
    escenario: Optional[str] = Field(None, max_length=40)
    supuestos: Optional[dict] = None
    plantilla_id: Optional[TextoId] = None
    copiar_de: Optional[TextoId] = None
    base: Optional[TextoLargo] = Field(None, pattern="^(plan|real)$")
    ajuste_pct: Optional[float] = Field(None, ge=-100, le=1000)


class PartidaIn(BaseModel):
    tipo: Optional[str] = Field(None, max_length=30)
    descripcion: Optional[str] = Field(None, max_length=500)
    user_id: Optional[str] = Field(None, max_length=largo_de_columna("budget_lines.user_id"))
    perfil: Optional[str] = Field(None, max_length=120)
    horas: Optional[float] = Field(None, ge=0)
    coste_hora: Optional[float] = Field(None, ge=0)
    importe: Optional[float] = Field(None, ge=0)
    meses: Optional[dict[str, float]] = None
    sentido: Optional[str] = Field(None, pattern="^(gasto|ingreso)$", max_length=largo_de_columna("budget_lines.sentido"))
    naturaleza: Optional[str] = Field(None, pattern="^(opex|capex)$", max_length=largo_de_columna("budget_lines.naturaleza"))
    vida_meses: Optional[int] = Field(None, ge=1, le=600)
    unidades: Optional[float] = Field(None, ge=0)
    precio_unitario: Optional[float] = Field(None, ge=0)
    recurrencia: Optional[str] = Field(None, pattern="^(unica|mensual|trimestral|anual)$", max_length=largo_de_columna("budget_lines.recurrencia"))
    # PENDIENTE 77: moneda del precio (vacío: la del presupuesto); cada mes, al tipo de ese mes.
    moneda: Optional[str] = Field(None, pattern="^[A-Za-z]{3}$", max_length=3)
    mes_desde: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}$", max_length=largo_de_columna("budget_lines.mes_desde"))
    mes_hasta: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}$", max_length=largo_de_columna("budget_lines.mes_hasta"))
    dedicacion_pct: Optional[float] = Field(None, gt=0, le=100)
    fecha_alta: FechaOpcional = None
    pais: Optional[str] = Field(None, min_length=2, max_length=2)
    salario_anual: Optional[float] = Field(None, ge=0)
    justificacion: Optional[str] = Field(None, max_length=4000)


class DecisionIn(BaseModel):
    aprobado: bool
    motivo: Optional[str] = Field(None, max_length=2000)


class VinculoIn(BaseModel):
    project_id: str = Field(max_length=largo_de_columna("budgets.project_id"))


@router.get("/budgets", summary="Presupuestos (última versión de cada uno) con plan, real y previsión")
def list_budgets(year: Optional[int] = None, ambito: Optional[str] = None, estado: Optional[str] = None,
                 project_id: Optional[str] = None, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar")),
                 response: Response = None):
    items = _en_cache("lista", db, current_user,
                      lambda: _budgets.listar(db, current_user, year=year, ambito=ambito, estado=estado,
                                              proyecto=project_id),
                      response, year=year, ambito=ambito, estado=estado, proyecto=project_id)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/budgets/names", summary="Presupuestos de todos los ejercicios, sin cifras: para elegir uno")
def budget_names(db: Session = Depends(get_db), _rol: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    items = _budgets.nombres_de_vigentes(db)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/budgets/summary", summary="Resumen del ejercicio: plan, real y previsión por mes")
def budget_summary(year: Optional[int] = Query(default=None), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("presupuestos.gestionar")), response: Response = None):
    # PENDIENTE 147: sin año es el ejercicio en curso (lo mismo que calcula el servicio): una sola clave.
    year = year or timeutil.today().year
    return APIResponse.ok(data=_en_cache("resumen", db, current_user, lambda: _budgets.resumen(db, current_user, year),
                                         response, year=year))


@router.get("/budgets/control-board", summary="Cuadro de control: un renglón por presupuesto con su semáforo")
def control_board(year: Optional[int] = Query(default=None), db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("presupuestos.gestionar")), response: Response = None):
    year = year or timeutil.today().year   # PENDIENTE 147: una sola clave para «sin año» y el año en curso
    items = _en_cache("cuadro", db, current_user, lambda: _seguir.cuadro(db, current_user, year), response, year=year)
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/budgets", summary="Crear presupuesto (proyecto, proyecto previsto, departamento o área)")
def create_budget(body: PresupuestoIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.crear(db, current_user, body.model_dump(exclude_unset=True)))


@router.get("/budgets/{budget_id}", summary="Ficha: partidas, seguimiento, versiones y aprobación")
def get_budget(budget_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.detalle(db, current_user, budget_id))


@router.patch("/budgets/{budget_id}", summary="Editar la cabecera (borrador o rechazado)")
def update_budget(budget_id: str, body: PresupuestoIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.editar(db, current_user, budget_id, body.model_dump(exclude_unset=True)))


@router.post("/budgets/{budget_id}/lines", summary="Añadir una partida")
def add_line(budget_id: str, body: PartidaIn, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.crear_linea(db, current_user, budget_id, body.model_dump(exclude_unset=True)))


@router.patch("/budgets/{budget_id}/lines/{line_id}", summary="Editar una partida")
def update_line(budget_id: str, line_id: str, body: PartidaIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.editar_linea(db, current_user, budget_id, line_id,
                                                     body.model_dump(exclude_unset=True)))


@router.delete("/budgets/{budget_id}/lines/{line_id}", summary="Quitar una partida")
def delete_line(budget_id: str, line_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.borrar_linea(db, current_user, budget_id, line_id))


@router.post("/budgets/{budget_id}/submit", summary="Enviar a aprobación")
def submit_budget(budget_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.enviar(db, current_user, budget_id))


@router.post("/budgets/{budget_id}/decision", summary="Aprobar o rechazar (BUDGET_APPROVER_ROLES)")
def decide_budget(budget_id: str, body: DecisionIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.decidir(db, current_user, budget_id, body.aprobado, body.motivo))


@router.post("/budgets/{budget_id}/new-version", summary="Reprevisión: versión nueva a partir de ésta")
def new_version(budget_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.nueva_version(db, current_user, budget_id))


@router.post("/budgets/{budget_id}/link-project", summary="Vincular un proyecto previsto al proyecto ya creado")
def link_project(budget_id: str, body: VinculoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.vincular_proyecto(db, current_user, budget_id, body.project_id))


# ── Preparar a fondo (revisión 2026-11) ──────────────────────────────────────

class EscenarioIn(BaseModel):
    nombre: str = Field(..., min_length=1, max_length=40)
    supuestos: Optional[dict] = None


class CompararIn(BaseModel):
    ids: list[TextoId] = Field(..., min_length=2, max_length=6)


class PlantillaIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=200)
    ambito: Optional[str] = Field(None, pattern="^(proyecto|proyecto_previsto|departamento|area)$", max_length=largo_de_columna("budget_templates.ambito"))
    tipo_proyecto: Optional[str] = Field(None, max_length=30)
    partidas: Optional[list[dict]] = None
    desde_presupuesto: Optional[TextoId] = None


class CampanaIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=200)
    year: Optional[int] = Field(None, ge=2000, le=2100)
    fecha_limite: FechaOpcional = None
    abierta: Optional[bool] = None
    instrucciones: Optional[str] = Field(None, max_length=4000)


@router.post("/budgets/{budget_id}/scenario", summary="Otro escenario (optimista, pesimista…) con sus supuestos")
def new_scenario(budget_id: str, body: EscenarioIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.crear_escenario(db, current_user, budget_id, body.nombre, body.supuestos))


@router.post("/budgets/compare", summary="Comparar versiones o escenarios: gasto, ingreso y margen por tipo y mes")
def compare_budgets(body: CompararIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    from app.services.presupuestos_preparar import comparar
    return APIResponse.ok(data=comparar(db, body.ids))


@router.get("/budget-templates", summary="Plantillas de presupuesto")
def list_templates(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    items = _budgets.listar_plantillas(db, current_user)
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/budget-templates", summary="Crear plantilla (o guardar un presupuesto como plantilla)")
def create_template(body: PlantillaIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.guardar_plantilla(db, current_user, body.model_dump(exclude_unset=True)))


@router.patch("/budget-templates/{template_id}", summary="Editar plantilla")
def update_template(template_id: str, body: PlantillaIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.guardar_plantilla(db, current_user, body.model_dump(exclude_unset=True), template_id))


@router.delete("/budget-templates/{template_id}", summary="Borrar plantilla")
def delete_template(template_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.borrar_plantilla(db, current_user, template_id))


@router.get("/budget-campaigns", summary="Campañas de presupuestos con su avance")
def list_campaigns(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    items = _budgets.listar_campanas(db, current_user)
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/budget-campaigns", summary="Abrir campaña (BUDGET_APPROVER_ROLES)")
def create_campaign(body: CampanaIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.guardar_campana(db, current_user, body.model_dump(exclude_unset=True)))


@router.patch("/budget-campaigns/{campaign_id}", summary="Editar o cerrar campaña (BUDGET_APPROVER_ROLES)")
def update_campaign(campaign_id: str, body: CampanaIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_budgets.guardar_campana(db, current_user, body.model_dump(exclude_unset=True), campaign_id))


# ── Seguir a fondo (revisión 2026-11) ─────────────────────────────────────────

class MesIn(BaseModel):
    mes: str = Field(..., pattern=r"^\d{4}-\d{2}$", max_length=largo_de_columna("budget_closes.mes"))


class ExplicacionIn(MesIn):
    tipo: str = Field(..., max_length=largo_de_columna("budget_variance_notes.tipo"))
    explicacion: str = Field(..., max_length=4000)


class PrevisionIn(BaseModel):
    tipo: str = Field(..., max_length=40)
    metodo: str = Field(..., max_length=10)
    meses: Optional[dict[str, float]] = None


class PedidoIn(BaseModel):
    tipo: str = Field(..., max_length=largo_de_columna("budget_commitments.tipo"))
    descripcion: str = Field(..., max_length=500)
    proveedor: Optional[str] = Field(None, max_length=200)
    referencia: Optional[str] = Field(None, max_length=100)
    importe: float = Field(..., gt=0)
    mes: str = Field(..., pattern=r"^\d{4}-\d{2}$", max_length=largo_de_columna("budget_commitments.mes"))


class PedidoEstadoIn(BaseModel):
    estado: str = Field(..., max_length=largo_de_columna("budget_commitments.estado"))
    fecha_factura: FechaOpcional = None
    importe_facturado: Optional[float] = Field(None, ge=0)


class TraspasoIn(BaseModel):
    desde_linea_id: Optional[str] = Field(None, max_length=largo_de_columna("budget_transfers.desde_linea_id"))
    hacia_linea_id: Optional[str] = Field(None, max_length=largo_de_columna("budget_transfers.hacia_linea_id"))
    hacia_tipo: Optional[str] = Field(None, max_length=largo_de_columna("budget_transfers.hacia_tipo"))
    hacia_descripcion: Optional[str] = Field(None, max_length=500)
    importe: float = Field(..., gt=0)
    motivo: str = Field(..., max_length=2000)


@router.post("/budgets/{budget_id}/close", summary="Cerrar un mes: congela su real (exige explicar las desviaciones)")
def close_month(budget_id: str, body: MesIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    _seguir.cerrar_mes(db, current_user, budget_id, body.mes)
    return APIResponse.ok(data=_budgets.detalle(db, current_user, budget_id))


@router.delete("/budgets/{budget_id}/close/{mes}", summary="Reabrir un mes cerrado (BUDGET_APPROVER_ROLES)")
def reopen_month(budget_id: str, mes: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    _seguir.reabrir_mes(db, current_user, budget_id, mes)
    return APIResponse.ok(data=_budgets.detalle(db, current_user, budget_id))


@router.post("/budgets/{budget_id}/variance-notes", summary="Explicar la desviación de un tipo en un mes")
def explain_variance(budget_id: str, body: ExplicacionIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    _seguir.explicar(db, current_user, budget_id, body.mes, body.tipo, body.explicacion)
    return APIResponse.ok(data=_budgets.detalle(db, current_user, budget_id))


@router.put("/budgets/{budget_id}/forecast", summary="Reprevisión de un tipo: plan, ritmo real o a mano")
def set_forecast(budget_id: str, body: PrevisionIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    _seguir.guardar_prevision(db, current_user, budget_id, body.tipo, body.metodo, body.meses)
    return APIResponse.ok(data=_budgets.detalle(db, current_user, budget_id))


@router.get("/budgets/{budget_id}/drilldown", summary="Lo que compone el real de un mes: imputaciones, gastos y pedidos")
def drilldown(budget_id: str, mes: str = Query(..., pattern=r"^\d{4}-\d{2}$"), tipo: Optional[str] = None,
              db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    items = _seguir.detalle_del_real(db, _budgets._cargar(db, budget_id), mes, tipo)
    return APIListResponse.ok(items=items, total=len(items))


from app.services.etiquetas_legibles import nombre_de_fichero as _nombre_de_fichero  # sin ids a la vista (30-11-2026


@router.get("/budgets/{budget_id}/export.csv", summary="Seguimiento por mes y tipo en CSV")
def export_csv(budget_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    b = _budgets._cargar(db, budget_id)
    return Response(_seguir.exportar_csv(db, b), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="'
                             + _nombre_de_fichero("presupuesto", b.year, b.name, extension="csv") + '"'})


@router.post("/budgets/{budget_id}/commitments", summary="Dar de alta un pedido (comprometido) contra el presupuesto")
def create_commitment(budget_id: str, body: PedidoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_seguir.crear_pedido(db, current_user, budget_id, body.model_dump()))


@router.patch("/budget-commitments/{commitment_id}", summary="Pedido facturado (pasa a real) o anulado")
def update_commitment(commitment_id: str, body: PedidoEstadoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_seguir.actualizar_pedido(db, current_user, commitment_id, body.model_dump(exclude_unset=True)))


@router.post("/budgets/{budget_id}/transfers", summary="Pedir un traspaso entre partidas o una ampliación")
def request_transfer(budget_id: str, body: TraspasoIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_seguir.solicitar_traspaso(db, current_user, budget_id, body.model_dump()))


@router.post("/budget-transfers/{transfer_id}/decision", summary="Aprobar o rechazar un traspaso (BUDGET_APPROVER_ROLES)")
def decide_transfer(transfer_id: str, body: DecisionIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("presupuestos.gestionar"))):
    return APIResponse.ok(data=_seguir.decidir_traspaso(db, current_user, transfer_id, body.aprobado, body.motivo))
