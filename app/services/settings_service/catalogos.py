"""Catalogos editables: tipos y estados de proyecto, estados de tarea, areas, departamentos y festivos.

Parte de `app.services.settings_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from typing import Optional
from sqlalchemy.orm import Session
from app.models.settings import CustomProjectType, CustomProjectStatus, Department, Holiday
# D-29 (01-12-2026, migración 250): el catálogo de estados de tarea son las filas de `WorkflowState`
# sin proyecto (un solo modelo de estados; el flujo de un proyecto son las filas con proyecto).
from app.models.custom_fields import WorkflowState
from app.core.codigos_de_error import ErrorConCodigo, error as error_con_codigo
from app.services.textos_de_salida import texto
from app.models.advanced_config import Office
from app.models.alm import ALMAsset, ALMCostCenter
from app.models.settings import Area


DEFAULT_PROJECT_TYPES = [
    ("development", "Desarrollo", "#00d4ff"),
    ("maintenance", "Mantenimiento", "#ffb800"),
    ("rd", "I+D", "#7c3aed"),
    ("internal", "Interno", "#7a8aaa"),
    ("consulting", "Consultoría", "#00e5a0"),
]

DEFAULT_PROJECT_STATUSES = [
    ("planning", "Planificación", "#7a8aaa", True),
    ("active", "Activo", "#00d4ff", False),
    ("paused", "Pausado", "#ffb800", False),
    ("closed", "Cerrado", "#00e5a0", False),
    ("cancelled", "Cancelado", "#ff4757", False),
]

DEFAULT_TASK_STATUSES = [
    ("todo", "Pendiente", "#7a8aaa", True),
    ("in_progress", "En progreso", "#00d4ff", False),
    ("blocked", "Bloqueada", "#ff4757", False),
    ("in_review", "En revisión", "#ffb800", False),
    ("done", "Completada", "#00e5a0", False),
]


# ── Project types ─────────────────────────────────────────────────────────────

def _exigir_propio(db: Session, item) -> None:
    """Auditoria 2026-11: las filas globales (organization_id NULL) se leen en
    todas las empresas; un PM de cualquiera las editaba o desactivaba para todas.
    Solo el superadmin toca las globales; cada empresa, las suyas."""
    if db.info.get("is_superadmin"):
        return
    org = db.info.get("organization_id")
    if item.organization_id is None:
        raise error_con_codigo(403, "valor_sistema_no_editable")
    if not org or item.organization_id != org:
        raise ValueError("not_found")


def _sellar(db: Session, datos: dict) -> dict:
    """Las altas son de la empresa de quien las crea (el sellado automatico
    excluye estos modelos porque incluyen las filas globales)."""
    return {**datos, "organization_id": db.info.get("organization_id")} if not db.info.get("is_superadmin") else datos


def get_project_types(db: Session) -> list:
    # 30-11-2026 (multitenant.md §7.5): los valores de fábrica son globales, nunca de la empresa que abre.
    # import tardío: ciclo con app.services.catalogos_de_fabrica
    from app.services.catalogos_de_fabrica import sembrar_globales_si_faltan
    sembrar_globales_si_faltan(db, CustomProjectType, (
        {"value": value, "label": label, "color": color, "sort_order": i}
        for i, (value, label, color) in enumerate(DEFAULT_PROJECT_TYPES)))
    return db.query(CustomProjectType).filter(
        CustomProjectType.is_active == True
    ).order_by(CustomProjectType.sort_order).all()


def create_project_type(payload_dict: dict, db: Session) -> CustomProjectType:
    if db.query(CustomProjectType).filter(
        CustomProjectType.value == payload_dict["value"],
        CustomProjectType.is_active == True
    ).first():
        raise ErrorConCodigo("tipo_ya_existe")
    item = CustomProjectType(**_sellar(db, payload_dict))
    db.add(item); db.commit(); db.refresh(item)
    return item


def update_project_type(item_id: str, payload_dict: dict, db: Session) -> CustomProjectType:
    item = db.query(CustomProjectType).filter(CustomProjectType.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    for k, v in payload_dict.items():
        setattr(item, k, v)
    db.commit(); db.refresh(item)
    return item


def delete_project_type(item_id: str, db: Session) -> dict:
    item = db.query(CustomProjectType).filter(CustomProjectType.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    item.is_active = False
    db.commit()
    return {"ok": True}


def _con_los_de_la_empresa(filas: list) -> list:
    """Un valor por clave: si la empresa personalizó uno del sistema (misma clave), manda el suyo."""
    por_clave: dict = {}
    for f in filas:
        if f.value not in por_clave or f.organization_id is not None:
            por_clave[f.value] = f
    return sorted(por_clave.values(), key=lambda f: f.sort_order or 0)


def _ya_es_propio(db: Session, consulta, modelo, valor: str) -> bool:
    """¿Hay ya un valor activo con esa clave en el mismo ámbito? Uno del sistema no estorba: se personaliza."""
    org = None if db.info.get("is_superadmin") else db.info.get("organization_id")
    return consulta.filter(modelo.value == valor, modelo.is_active == True,
                           modelo.organization_id == org).first() is not None


# ── Project statuses ──────────────────────────────────────────────────────────

def get_project_statuses(db: Session) -> list:
    # import tardío: ciclo con app.services.catalogos_de_fabrica
    from app.services.catalogos_de_fabrica import sembrar_globales_si_faltan
    sembrar_globales_si_faltan(db, CustomProjectStatus, (
        {"value": value, "label": label, "color": color, "is_default": is_default, "sort_order": i}
        for i, (value, label, color, is_default) in enumerate(DEFAULT_PROJECT_STATUSES)))
    return _con_los_de_la_empresa(db.query(CustomProjectStatus).filter(
        CustomProjectStatus.is_active == True
    ).order_by(CustomProjectStatus.sort_order).all())


def create_project_status(payload_dict: dict, db: Session) -> CustomProjectStatus:
    if _ya_es_propio(db, db.query(CustomProjectStatus), CustomProjectStatus, payload_dict["value"]):
        raise ErrorConCodigo("estado_ya_existe")
    item = CustomProjectStatus(**_sellar(db, payload_dict))
    db.add(item); db.commit(); db.refresh(item)
    return item


def update_project_status(item_id: str, payload_dict: dict, db: Session) -> CustomProjectStatus:
    item = db.query(CustomProjectStatus).filter(CustomProjectStatus.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    for k, v in payload_dict.items():
        setattr(item, k, v)
    db.commit(); db.refresh(item)
    return item


def delete_project_status(item_id: str, db: Session) -> dict:
    item = db.query(CustomProjectStatus).filter(CustomProjectStatus.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    item.is_active = False
    db.commit()
    return {"ok": True}


# ── Task statuses ─────────────────────────────────────────────────────────────

def _catalogo_de_estados(db: Session):
    """Consulta del catálogo de estados de tarea: las filas de `WorkflowState` sin proyecto."""
    return db.query(WorkflowState).filter(WorkflowState.project_id.is_(None))


def get_task_statuses(db: Session) -> list:
    # import tardío: ciclo con app.services.catalogos_de_fabrica
    from app.services.catalogos_de_fabrica import sembrar_globales_si_faltan
    sembrar_globales_si_faltan(db, WorkflowState, (
        {"value": value, "label": label, "color": color, "is_default": is_default, "sort_order": i}
        for i, (value, label, color, is_default) in enumerate(DEFAULT_TASK_STATUSES)),
        filtro=WorkflowState.project_id.is_(None))
    return _con_los_de_la_empresa(_catalogo_de_estados(db).filter(
        WorkflowState.is_active == True
    ).order_by(WorkflowState.sort_order).all())


def create_task_status(payload_dict: dict, db: Session) -> WorkflowState:
    if _ya_es_propio(db, _catalogo_de_estados(db), WorkflowState, payload_dict["value"]):
        raise ErrorConCodigo("estado_ya_existe")
    item = WorkflowState(**_sellar(db, {**payload_dict, "project_id": None}))
    db.add(item); db.commit(); db.refresh(item)
    return item


def update_task_status(item_id: str, payload_dict: dict, db: Session) -> WorkflowState:
    item = _catalogo_de_estados(db).filter(WorkflowState.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    for k, v in payload_dict.items():
        setattr(item, k, v)
    db.commit(); db.refresh(item)
    return item


def delete_task_status(item_id: str, db: Session) -> dict:
    item = _catalogo_de_estados(db).filter(WorkflowState.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _exigir_propio(db, item)
    item.is_active = False
    db.commit()
    return {"ok": True}


# ── Departments ───────────────────────────────────────────────────────────────

def get_areas(db: Session) -> list[dict]:
    """Áreas activas con los nombres de sus departamentos (revisión 2026-11)."""
    salida = []
    for a in db.query(Area).filter(Area.is_active.isnot(False)).order_by(Area.name).all():
        deps = [n for (n,) in db.query(Department.name).filter(Department.area_id == a.id,
                                                              Department.is_active == True).order_by(Department.name).all()]
        salida.append({"id": a.id, "name": a.name, "description": a.description, "manager_id": a.manager_id,
                       "is_active": True, "departamentos": deps})
    return salida


def guardar_area(db: Session, payload: dict, org_id, area_id: Optional[str] = None) -> dict:
    if area_id:
        a = db.query(Area).filter(Area.id == area_id).first()
        if a is None:
            raise ValueError("not_found")
    else:
        a = Area(organization_id=org_id)
        db.add(a)
    for k in ("name", "description", "manager_id"):
        if k in payload:
            setattr(a, k, payload[k])
    db.commit()
    return next(x for x in get_areas(db) if x["id"] == a.id)


def borrar_area(db: Session, area_id: str) -> dict:
    a = db.query(Area).filter(Area.id == area_id).first()
    if a is None:
        raise ValueError("not_found")
    a.is_active = False
    db.query(Department).filter(Department.area_id == area_id).update({"area_id": None})
    db.commit()
    return {"ok": True}


def get_departments(db: Session) -> list:
    return db.query(Department).filter(Department.is_active == True).order_by(Department.name).all()


def create_department(payload_dict: dict, db: Session) -> Department:
    if db.query(Department).filter(
        Department.name == payload_dict["name"],
        Department.is_active == True
    ).first():
        raise ErrorConCodigo("departamento_ya_existe")
    item = Department(**payload_dict)
    db.add(item); db.commit(); db.refresh(item)
    return item


def update_department(item_id: str, payload_dict: dict, db: Session) -> Department:
    item = db.query(Department).filter(Department.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    for k, v in payload_dict.items():
        setattr(item, k, v)
    db.commit(); db.refresh(item)
    return item


def delete_department(item_id: str, db: Session) -> dict:
    item = db.query(Department).filter(Department.id == item_id).first()
    if not item:
        raise ValueError("not_found")

    # Check for dependencies (will be automatically SET NULL per FK config)
    dependencies = _check_department_dependencies(item_id, db)

    item.is_active = False
    db.commit()

    if dependencies:
        return {"ok": True, "warning": "Dependencias limpiadas", "details": dependencies}
    return {"ok": True}


# ── Holidays ──────────────────────────────────────────────────────────────────

def get_holidays(db: Session) -> list:
    return db.query(Holiday).order_by(Holiday.date).all()


def _sede_valida(db: Session, payload_dict: dict) -> None:
    """Rev. 180: un festivo de sede apunta a una sede de la empresa."""
    oid = payload_dict.get("office_id")
    if oid and db.query(Office.id).filter(Office.id == oid).first() is None:
        raise error_con_codigo(422, "sede_no_existe")


def create_holiday(payload_dict: dict, db: Session) -> Holiday:
    _sede_valida(db, payload_dict)
    item = Holiday(**payload_dict)
    db.add(item); db.commit(); db.refresh(item)
    return item


def update_holiday(item_id: str, payload_dict: dict, db: Session) -> Holiday:
    item = db.query(Holiday).filter(Holiday.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    _sede_valida(db, payload_dict)
    for k, v in payload_dict.items():
        setattr(item, k, v)
    db.commit(); db.refresh(item)
    return item


def delete_holiday(item_id: str, db: Session) -> dict:
    item = db.query(Holiday).filter(Holiday.id == item_id).first()
    if not item:
        raise ValueError("not_found")
    db.delete(item); db.commit()
    return {"ok": True}


# ── Dependency validation before delete ────────────────────────────────────────

def _check_department_dependencies(department_id: str, db: Session) -> list[str]:
    """Check if department has active dependencies.

    Returns list of dependency descriptions if found, empty list otherwise.
    Dependencies are automatically SET NULL per FK config, but we validate
    for informational purposes.
    """

    dependencies = []

    # Check Cost Centers with this department
    center_count = db.query(ALMCostCenter).filter(ALMCostCenter.department_id == department_id).count()
    if center_count > 0:
        dependencies.append(texto("dependencia.centros_coste", n=center_count))

    # Check Assets with this department
    asset_count = db.query(ALMAsset).filter(ALMAsset.department_id == department_id).count()
    if asset_count > 0:
        dependencies.append(texto("dependencia.activos", n=asset_count))

    return dependencies
