"""Ficha única de tercero (D-19, 01-12-2026, migración `255_terceros_maestro_unico`).

Un tercero es UNA fila de `subcontractors` con sus `roles` (`tipos.ROLES`):

- `subcontrata`: trabaja para la empresa (personas, tarifas, contratos y paquetes de Proveedores);
- `fabricante`: vende licencias, activos o SaaS (ALM y el catálogo de software), con sus datos de
  soporte y de cuenta (`category`, `support_*`, `account_*`, antes en `alm_vendors`);
- `certificacion`: entidad certificadora, consultora o laboratorio (Certificaciones; los atributos
  del papel están en `cert_entidades`);
- `proveedor`: cualquier otro proveedor (p. ej., uno crítico de NIS2 sin más relación).

Todas las pantallas leen y escriben la misma ficha con la misma forma
(`enterprise_service.subcontratas.serialize_subcontractor`): Proveedores, la pestaña de
proveedores de ALM (`/alm/vendors`, solo los que tienen el rol `fabricante`), las empresas
colaboradoras y los proveedores críticos de Certificaciones. Las evaluaciones
(`supplier_risk_assessments`, incluida la autoevaluación de Auditorías F5; `cert_proveedores`;
`vendor_scores`) cuelgan del tercero (`evaluaciones`).
"""
from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import String, cast, func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.audit import audit_log
from app.services.proveedores.tipos import CATEGORIAS_DE_FABRICANTE, ROL_POR_DEFECTO, ROLES
from app.models.activity import VendorScore
from app.models.certificaciones import CertProveedor
from app.models.enterprise import Subcontractor
from app.models.proveedores import SupplierRiskAssessment
from app.services.settings_service.por_empresa import moneda_de_empresa

#: Campos comunes de la ficha que una pantalla puede escribir.
CAMPOS_DE_FICHA = ("name", "company", "email", "phone", "country", "vat_number", "website", "address", "notes",
                   "legal_name")
#: Datos del rol `fabricante` (antes columnas de `alm_vendors`).
CAMPOS_DE_FABRICANTE = ("category", "support_email", "support_phone", "support_url", "account_manager",
                        "account_number")
_LARGOS = {"name": 255, "company": 255, "email": 255, "phone": 50, "country": 100, "vat_number": 50,
           "website": 500, "legal_name": 255, "category": 20, "support_email": 200, "support_phone": 50,
           "support_url": 500, "account_manager": 200, "account_number": 100}


def _modelo():
    return Subcontractor


# ── Roles ─────────────────────────────────────────────────────────────────────

def roles_de(sub) -> list[str]:
    """Los roles del tercero (una fila sin roles, anterior a la 255, es una subcontrata)."""
    r = getattr(sub, "roles", None)
    return [x for x in r if x in ROLES] if isinstance(r, list) and r else [ROL_POR_DEFECTO]


def tiene_rol(sub, rol: str) -> bool:
    return rol in roles_de(sub)


def filtro_de_rol(rol: str):
    """Condición SQL «tiene el rol» (la lista JSON como texto; igual en SQLite y PostgreSQL)."""
    return cast(_modelo().roles, String).like(f'%"{rol}"%')


def validar_roles(lista: Optional[Iterable[str]]) -> list[str]:
    salida: list[str] = []
    for r in lista or []:
        if r not in ROLES:
            raise error(422, "proveedor_rol_no_valido", rol=r)
        if r not in salida:
            salida.append(r)
    if not salida:
        raise error(422, "proveedor_sin_roles")
    return salida


def anadir_rol(sub, rol: str) -> bool:
    if rol not in ROLES:
        raise error(422, "proveedor_rol_no_valido", rol=rol)
    actuales = roles_de(sub)
    if rol in actuales:
        return False
    sub.roles = actuales + [rol]
    return True


def quitar_rol(sub, rol: str) -> bool:
    actuales = roles_de(sub)
    if rol not in actuales:
        return False
    sub.roles = [r for r in actuales if r != rol]
    return True


def validar_categoria(valor) -> Optional[str]:
    if valor in (None, ""):
        return None
    if valor not in CATEGORIAS_DE_FABRICANTE:
        raise error(422, "proveedor_categoria_no_valida", categoria=valor)
    return valor


def limpiar(datos: dict, campos: Iterable[str]) -> dict:
    """Solo los campos permitidos, con '' → None y recortados a su columna."""
    salida = {}
    for k in campos:
        if k not in datos:
            continue
        v = datos[k]
        if isinstance(v, str):
            v = v.strip() or None
        if isinstance(v, str) and k in _LARGOS:
            v = v[:_LARGOS[k]]
        salida[k] = v
    if "category" in salida:
        salida["category"] = validar_categoria(salida["category"])
    return salida


# ── Alta, búsqueda y lectura ──────────────────────────────────────────────────

def exigir(db: Session, tercero_id: Optional[str], rol: Optional[str] = None, *, campo: str = "subcontractor_id"):
    """El tercero de la empresa (la sesión filtra por empresa) o 422 con el campo; con `rol`, que lo tenga."""
    if not tercero_id:
        raise error(422, "campo_obligatorio", campo=campo)
    # TenantSession: la sesión acota por empresa.
    s = db.query(_modelo()).filter(_modelo().id == tercero_id).first()
    if s is None:
        raise error(404, "no_encontrado", detail="Proveedor no encontrado", que="proveedor")
    if rol is not None and not tiene_rol(s, rol):
        raise error(422, "proveedor_sin_el_rol", proveedor=s.name, rol=rol)
    return s


def buscar_por_nombre(db: Session, nombre: str):
    """El tercero de la empresa con ese nombre (sin distinguir mayúsculas; si hay varios, el activo más antiguo)."""
    clave = " ".join((nombre or "").split()).lower()
    if not clave:
        return None
    S = _modelo()
    # TenantSession: la sesión acota por empresa.
    return (db.query(S).filter(func.lower(func.trim(S.name)) == clave)
            .order_by(S.is_active.is_(False), S.created_at, S.id).first())


def alta(db: Session, *, nombre: str, rol: str, actor, datos: Optional[dict] = None):
    """Tercero nuevo con un rol (código y moneda de la empresa); deja su entrada de auditoría."""
    # import tardío: ciclo con app.services.enterprise_service.subcontratas
    from app.services.enterprise_service.subcontratas import next_sub_code
    nombre = " ".join((nombre or "").split())
    if not nombre:
        raise error(422, "campo_obligatorio", campo="name")
    if rol not in ROLES:
        raise error(422, "proveedor_rol_no_valido", rol=rol)
    valores = limpiar(datos or {}, CAMPOS_DE_FICHA + CAMPOS_DE_FABRICANTE)
    valores.pop("name", None)
    s = _modelo()(code=next_sub_code(db), name=nombre[:255], currency=moneda_de_empresa(db), roles=[rol],
                  kind="company", lifecycle_status="active", is_active=True,
                  organization_id=getattr(actor, "organization_id", None), **valores)
    db.add(s)
    db.flush()
    audit_log(db, actor, "CREATE", "subcontractors", s.id, s.name, new_values={"roles": [rol], **valores})
    return s


def de_nombre_o_alta(db: Session, nombre: str, rol: str, actor, datos: Optional[dict] = None):
    """El tercero con ese nombre (con el rol añadido) o uno nuevo: no se repite la ficha."""
    s = buscar_por_nombre(db, nombre)
    if s is None:
        return alta(db, nombre=nombre, rol=rol, actor=actor, datos=datos)
    if anadir_rol(s, rol):
        audit_log(db, actor, "UPDATE", "subcontractors", s.id, s.name, new_values={"roles": roles_de(s)})
    return s


def actualizar(db: Session, s, datos: dict, actor, campos: Iterable[str]) -> dict:
    """Escribe en la ficha los campos permitidos y deja la auditoría (antes/después)."""
    cambios = limpiar(datos, campos)
    if "name" in cambios and not cambios["name"]:
        raise error(422, "campo_obligatorio", campo="name")
    antes = {k: getattr(s, k, None) for k in cambios}
    for k, v in cambios.items():
        setattr(s, k, v)
    if cambios:
        audit_log(db, actor, "UPDATE", "subcontractors", s.id, s.name, old_values=antes, new_values=cambios)
    return cambios


def nombre(db: Session, tercero_id: Optional[str]) -> Optional[str]:
    if not tercero_id:
        return None
    s = db.get(_modelo(), tercero_id)
    return s.name if s is not None else None


def referencia(s) -> Optional[dict]:
    """Lo mínimo para pintar el tercero en otra pantalla (selector, chip, enlace a la ficha)."""
    if s is None:
        return None
    return {"id": s.id, "code": s.code, "name": s.name, "roles": roles_de(s)}


# ── Evaluaciones del tercero (una sola vista de las tres) ─────────────────────

def evaluaciones(db: Session, sub) -> dict:
    """Las evaluaciones que cuelgan del tercero, cada una con su pregunta.

    - `risk`: riesgo y diligencia debida (`supplier_risk_assessments`; incluye la autoevaluación
      o auditoría de Auditorías F5, con su `auditoria_id`);
    - `certification`: alcance en programas de certificación / proveedor crítico de NIS2
      (`cert_proveedores`);
    - `performance`: desempeño periódico como fabricante (`vendor_scores`).
    """
    # import tardío: ciclo con app.services.proveedores.serializar
    from app.services.proveedores import serializar as ser
    # TenantSession: la sesión acota por empresa.
    riesgo = (db.query(SupplierRiskAssessment).filter(SupplierRiskAssessment.subcontractor_id == sub.id)
              .order_by(SupplierRiskAssessment.assessed_at.desc()).limit(20).all())
    # TenantSession: la sesión acota por empresa.
    cert = (db.query(CertProveedor).filter(CertProveedor.subcontractor_id == sub.id)
            .order_by(CertProveedor.evaluado_en.desc()).all())
    # TenantSession: la sesión acota por empresa.
    desempeno = (db.query(VendorScore).filter(VendorScore.subcontractor_id == sub.id)
                 .order_by(VendorScore.evaluated_at.desc()).limit(20).all())
    return {
        "risk": [ser.evaluacion(a) for a in riesgo],
        "certification": [{"id": c.id, "programa_id": c.programa_id, "criticidad": c.criticidad,
                           "resultado": c.resultado, "evaluado_en": c.evaluado_en.isoformat() if c.evaluado_en else None,
                           "proxima_evaluacion": c.proxima_evaluacion.isoformat() if c.proxima_evaluacion else None}
                          for c in cert],
        "performance": [{"id": v.id, "period": v.period, "composite_score": v.composite_score,
                         "evaluated_at": v.evaluated_at.isoformat() if v.evaluated_at else None} for v in desempeno],
    }
