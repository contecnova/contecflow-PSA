from sqlalchemy.orm import Session, joinedload
from typing import Optional

from datetime import date

from app.models.pipeline import Contract, ContractStatus, WorkOrder
from app.models.clients import Client, ClientContractLink
from app.models.project import Project
from app.models.user import User
from app.services.numbering import next_numbered_code
import logging
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

def query_contracts(
    db: Session,
    current_user: User,
    project_id: Optional[str] = None,
    client_id: Optional[str] = None,
    status: Optional[str] = None,
):
    q = db.query(Contract).options(joinedload(Contract.work_orders), joinedload(Contract.project)).filter(Contract.is_active == True)
    q = scope_contract_query(q, db, current_user)
    if project_id:
        q = q.filter(Contract.project_id == project_id)
    if client_id:
        q = q.filter(Contract.client_id == client_id)
    if status:
        q = q.filter(Contract.status == status)
    return q.order_by(Contract.created_at.desc())
from sqlalchemy.orm import Session
from typing import Optional

from app.models.user import User


def _next_code(db: Session) -> str:
    return next_numbered_code(db, "contract", prefix="CTR", padding=4)


def _next_wo_code(db: Session) -> str:
    return next_numbered_code(db, "work_order", prefix="WO", padding=4)


def scope_contract_query(q, db: Session, current_user: User):
    if current_user.is_superadmin:
        return q
    if not current_user.organization_id:
        # Auditoría 22-11-2026 (A25): sin empresa, ningún contrato (antes, todos).
        from sqlalchemy import false
        return q.filter(false())
    return q.join(Project, Project.id == Contract.project_id).filter(
        Project.organization_id == current_user.organization_id
    )


def check_project_access(db: Session, project_id: str, organization_id: str) -> bool:
    """Returns True if the project belongs to the given organization."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.organization_id == organization_id,
    ).first()
    return project is not None


def _exigir_cliente(db: Session, client_id: Optional[str]):
    """El cliente de la ficha (de la empresa de la sesión) o `None` si no se indica."""
    from app.core.codigos_de_error import error
    if not client_id:
        return None
    cliente = db.query(Client).filter(Client.id == client_id).first()
    if cliente is None:
        raise error(404, "no_encontrado", que="cliente")
    return cliente


#: Lo que solo se cambia mientras el contrato es un borrador.
SOLO_EN_BORRADOR = ("client_id", "contract_type", "start_date")


def _cambiar_lo_del_borrador(db: Session, c: Contract, updates: dict) -> None:
    from app.core.codigos_de_error import error
    cambios = {k: updates[k] or None for k in SOLO_EN_BORRADOR if k in updates and (updates[k] or None) != getattr(c, k)}
    # Enlazar con su ficha un contrato que solo tenía el nombre del cliente vale en cualquier estado.
    bloqueados = [k for k in cambios if not (k == "client_id" and c.client_id is None)]
    if bloqueados and getattr(c.status, "value", c.status) != ContractStatus.draft.value:
        raise error(409, "solo_estado_borrador")
    if "client_id" in cambios:
        cliente = _exigir_cliente(db, cambios["client_id"])
        c.client_name = cliente.name if cliente else c.client_name
    for k, v in cambios.items():
        setattr(c, k, v)


def create_contract(db: Session, current_user_id: str, **kwargs) -> Contract:
    """Lanza IntegrityError si el código ya existe — el llamador debe manejarlo."""
    _exigir_cliente(db, kwargs.get("client_id"))
    c = Contract(code=_next_code(db), created_by=current_user_id, **kwargs)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def get_contract(db: Session, contract_id: str, current_user: User) -> Optional[Contract]:
    return (
        scope_contract_query(db.query(Contract), db, current_user)
        .filter(Contract.id == contract_id, Contract.is_active == True)
        .first()
    )


def update_contract(db: Session, c: Contract, updates: dict) -> Contract:
    # Solo permitir campos válidos
    allowed_fields = {
        "name", "status", "total_amount", "hourly_rate", "hours_bag", "monthly_retainer",
        "end_date", "signed_date", "payment_terms", "notes", "currency", "client_contact",
    }
    _cambiar_lo_del_borrador(db, c, updates)
    # Controlar transiciones de estado
    allowed_status_transitions = {
        "draft":    ["active", "cancelled"],
        "active":   ["expired", "cancelled"],
        "expired":  [],
        "cancelled": [],
    }
    old_status = str(c.status)
    for k, v in updates.items():
        if k not in allowed_fields:
            continue
        if k == "status":
            new_status = str(v)
            if new_status == old_status:
                continue
            if new_status not in allowed_status_transitions.get(old_status, []):
                raise ErrorConCodigo("transicion_no_permitida", detail=f"Transición de estado no permitida: {old_status} → {new_status}", desde=old_status, hasta=new_status)
        setattr(c, k, v)
    db.commit()
    db.refresh(c)
    return c


def delete_contract(db: Session, c: Contract) -> None:
    active_work_orders = db.query(WorkOrder).filter(WorkOrder.contract_id == c.id).count()
    if active_work_orders > 0:
        raise ErrorConCodigo("contrato_con_ordenes", n=active_work_orders)

    linked_clients = db.query(ClientContractLink).filter(
        ClientContractLink.contract_id == c.id,
        ClientContractLink.is_active == True,
    ).count()
    if linked_clients > 0:
        raise ErrorConCodigo("contrato_con_clientes", detail=f"No se puede eliminar: {linked_clients} vinculo(s) de cliente activos", n=linked_clients)

    c.is_active = False
    db.commit()


def create_work_order(
    db: Session,
    contract_id: str,
    project_id: str,
    **kwargs,
) -> WorkOrder:
    wo = WorkOrder(
        code=_next_wo_code(db),
        contract_id=contract_id,
        project_id=project_id,
        **kwargs,
    )
    db.add(wo)
    db.commit()
    db.refresh(wo)
    return wo


def _scoped_wo_query(db: Session, wo_id: str, contract_id: str, current_user: User):
    q = db.query(WorkOrder).filter(WorkOrder.id == wo_id, WorkOrder.contract_id == contract_id)
    if not current_user.is_superadmin and current_user.organization_id:
        q = (
            q.join(Contract, Contract.id == WorkOrder.contract_id)
            .join(Project, Project.id == Contract.project_id)
            .filter(Project.organization_id == current_user.organization_id)
        )
    return q


def get_work_order(db: Session, wo_id: str, contract_id: str, current_user: User) -> Optional[WorkOrder]:
    return _scoped_wo_query(db, wo_id, contract_id, current_user).first()


#: Lo que se edita de una orden de trabajo (PENDIENTE 18, 06-12-2026: antes `setattr` de cualquier campo que llegara,
#: también `contract_id`, `organization_id` o `status` saltándose su ruta). El estado va por su propia ruta.
CAMPOS_EDITABLES_DE_OT = ("name", "description", "amount", "hours", "start_date", "end_date")
ESTADOS_DE_OT = ("open", "in_progress", "completed", "invoiced")


def update_work_order(db: Session, wo: WorkOrder, updates: dict) -> WorkOrder:
    for k, v in updates.items():
        if k not in CAMPOS_EDITABLES_DE_OT:
            raise ErrorConCodigo("campo_no_editable")
        if k == "amount" and v is not None and v < 0:
            raise ErrorConCodigo("importe_negativo")
        if k == "hours" and v is not None and v < 0:
            raise ErrorConCodigo("horas_negativas")
        setattr(wo, k, v)
    if wo.start_date and wo.end_date and wo.end_date < wo.start_date:
        raise ErrorConCodigo("fecha_fin_anterior_a_inicio")
    db.commit()
    db.refresh(wo)
    return wo


def change_work_order_status(db: Session, wo: WorkOrder, status: str) -> None:
    if status not in ESTADOS_DE_OT:
        raise ErrorConCodigo("estado_no_valido")
    wo.status = status
    db.commit()


# ── Label constants + serialization helper ────────────────────────────────────

# 01-12-2026 (cierre del 12d): del catálogo (`etiqueta.contrato_tipo.*`), en el idioma de la petición.
from app.services.rotulos import Rotulos  # noqa: E402

CONTRACT_TYPE_LABELS = Rotulos("etiqueta.contrato_tipo", ("fixed_price", "time_material", "retainer", "hourly_bag"))


def horas_usadas(db: Session, contratos) -> dict:
    """Horas imputadas al proyecto de cada contrato dentro de su vigencia.

    Revisión 2026-11: `contracts.hours_used` no lo escribía nadie y la bolsa de
    horas marcaba siempre 0 %. Se calcula de las imputaciones —el dato ya está—
    en una consulta para toda la lista (por proyecto y día).

    PENDIENTE 18 (06-12-2026): solo imputaciones vivas (las borradas, `is_active = false`, sumaban) y cada día de
    imputación cuenta para UN contrato: con dos contratos del mismo proyecto que cubren esa fecha se sumaba en los
    dos. Cuenta para el que la cubre y empezó más tarde (el vigente más reciente; a igualdad, el creado después). Los
    contratos en borrador o dados de baja no consumen horas.
    """
    from sqlalchemy import func as _f
    from app.models.imputation import Imputation
    contratos = list(contratos)
    proyectos = {c.project_id for c in contratos if c.project_id}
    if not proyectos:
        return {c.id: 0.0 for c in contratos}
    filas = (db.query(Imputation.project_id, Imputation.date, _f.sum(Imputation.hours))
             .filter(Imputation.project_id.in_(proyectos), Imputation.is_active.is_(True))
             .group_by(Imputation.project_id, Imputation.date).all())
    # Todos los contratos de esos proyectos (no solo los pedidos): el reparto es el mismo se pida uno o la lista.
    candidatos = [c for c in db.query(Contract).filter(Contract.project_id.in_(proyectos)).all() if _consume_horas(c)]
    salida = {c.id: 0.0 for c in contratos}
    for pid, dia, horas in filas:
        cubren = [c for c in candidatos if c.project_id == pid
                  and (not c.start_date or dia >= c.start_date) and (not c.end_date or dia <= c.end_date)]
        if not cubren:
            continue
        elegido = max(cubren, key=lambda c: (c.start_date or date.min, str(c.created_at or ""), c.id))
        if elegido.id in salida:
            salida[elegido.id] += horas or 0
    return {k: round(v, 2) for k, v in salida.items()}


def _consume_horas(c) -> bool:
    estado = getattr(c.status, "value", c.status)
    return bool(c.is_active) and estado != ContractStatus.draft.value


def moneda_del_contrato(c, db=None) -> str:
    """`contracts.currency` (migracion 200) o, si no tiene, la moneda de su empresa."""
    if getattr(c, "currency", None):
        return str(c.currency).upper()
    from sqlalchemy.orm import object_session
    from app.services.settings_service.por_empresa import moneda_de_empresa
    return moneda_de_empresa(db or object_session(c), getattr(c, "organization_id", None))


def serialize_contract(c, horas: Optional[float] = None) -> dict:
    usadas = horas if horas is not None else (c.hours_used or 0)
    hours_pct = None
    if c.hours_bag and c.hours_bag > 0:
        hours_pct = round((usadas / c.hours_bag) * 100, 1)
    return {
        "id": c.id, "code": c.code, "name": c.name,
        "project_id": c.project_id,
        "project_code": c.project.code if c.project else None, "project_name": c.project.name if c.project else None,
        "client_id": c.client_id, "client_name": c.client_name, "client_contact": c.client_contact,
        "contract_type": c.contract_type,
        "contract_type_label": CONTRACT_TYPE_LABELS.get(c.contract_type, c.contract_type),
        "status": c.status,
        "total_amount": c.total_amount,
        # Migracion 200: moneda del contrato; sin ella, la de la empresa.
        "currency": moneda_del_contrato(c),
        "hourly_rate": c.hourly_rate,
        "hours_bag": c.hours_bag,
        "hours_used": usadas,
        "hours_pct": hours_pct,
        "monthly_retainer": c.monthly_retainer,
        "start_date": str(c.start_date) if c.start_date else None,
        "end_date": str(c.end_date) if c.end_date else None,
        "signed_date": str(c.signed_date) if c.signed_date else None,
        "payment_terms": c.payment_terms,
        "notes": c.notes,
        "work_orders": [{
            "id": wo.id, "code": wo.code, "name": wo.name, "description": wo.description,
            "amount": wo.amount, "hours": wo.hours, "status": wo.status,
            "start_date": str(wo.start_date) if wo.start_date else None,
            "end_date": str(wo.end_date) if wo.end_date else None,
        } for wo in (c.work_orders or [])],
    }
