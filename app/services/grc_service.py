"""
grc_service.py — Service layer for GRC (Governance, Risk & Compliance)

All database operations for the GRC module live here.
The router imports these functions and passes the db session.
"""
import uuid
import json
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy.orm import Session
from app.models.billing_reports import RolePermission, SodRule, SodViolation
from app.models.enterprise import AuditLog
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error


# NOTE (audit #110): an earlier version of this file used a ``_models()``
# function that returned the four model classes, ostensibly to avoid circular
# imports at module load. Verified: app.models.billing_reports only depends on
# app.db.base / sqlalchemy and nothing inside app.models imports this service,
# so there was never a real cycle. The classes are now imported eagerly at the
# top of the file and used directly by each function.


# ── Session helpers ───────────────────────────────────────────────────────────

def commit_db(db: Session) -> None:
    """Commit the current session."""
    db.commit()


# ── Audit log ─────────────────────────────────────────────────────────────────

def log_grc_entry(
    db: Session,
    user_id: Optional[str],
    action_type: str,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    detail=None,
    ip: Optional[str] = None,
    severity: str = "info",
    organization_id: Optional[str] = None,
) -> None:
    """Add a GRC audit log entry to the session (no commit).

    Auditoría 22-11-2026 (A32): la empresa va explícita. Sin ella, la del
    usuario (y si no, la de la sesión): antes las acciones de superadmin o de
    trabajos de fondo quedaban con empresa nula, invisibles en su registro.
    """
    if organization_id is None and user_id:
        from app.models.user import User
        organization_id = db.query(User.organization_id).filter(User.id == user_id).scalar()
    if organization_id is None:
        organization_id = db.info.get("organization_id")
    anotar_evento_grc(db, organization_id=organization_id, user_id=user_id, action_type=action_type,
                      resource_type=resource_type, resource_id=resource_id, detail=detail, ip=ip,
                      severity=severity)


#: `resource` de los eventos GRC en la auditoria comun (`audit_logs`).
RECURSO_GRC = "grc"


def anotar_evento_grc(db: Session, *, organization_id, user_id, action_type: str, resource_type=None,
                      resource_id=None, detail=None, ip=None, severity: str = "info") -> AuditLog:
    """El evento GRC en la auditoria comun encadenada (sin commit).

    D-15 (duplicados, 30-11-2026): antes iba a `grc_audit_log`, una tabla sin cadena
    de hash ni triggers de solo anadir; un cambio de permisos o una violacion SoD
    se podian borrar sin dejar rastro. Ahora: `resource` = ``grc``, `action` = el
    tipo tal cual, `resource_name` = el tipo de recurso, `new_values` = el detalle
    y en `metadata` el tipo, el recurso y la gravedad (por los que filtra la
    pantalla). El historico se copio en la migracion 229.
    """
    from app.services.audit import audit_log
    nombre = None
    if user_id:
        from app.models.user import User
        nombre = db.query(User.full_name).filter(User.id == user_id).scalar()
    return audit_log(
        db, None, action_type, RECURSO_GRC, resource_id, resource_type,
        new_values=detail if isinstance(detail, dict) or detail is None else {"detail": detail},
        metadata={"action_type": action_type, "resource_type": resource_type, "severity": severity or "info"},
        ip_address=ip, organization_id=organization_id, user_id=user_id, user_name=nombre or user_id,
        action_literal=True,
    )


def evento_grc_como_dict(e: AuditLog) -> dict:
    """La forma de siempre de un evento GRC (la de la pantalla y la API)."""
    from app.services.audit import metadatos, valores
    meta = metadatos(e)
    detalle = valores(e.new_values)
    return {
        "id": meta.get("id_original") or e.id,
        "timestamp": str(e.created_at)[:19] if e.created_at else None,
        "user_id": e.user_id,
        "user_name": (e.user.full_name if getattr(e, "user", None) else None) or (
            e.user_name if e.user_name not in (None, "System") else None),
        "action_type": meta.get("action_type") or e.action,
        "resource_type": meta.get("resource_type") or e.resource_name,
        "resource_id": e.resource_id,
        "detail": detalle,
        "ip_address": e.ip_address,
        "severity": meta.get("severity") or "info",
    }


# ── Permission matrix ─────────────────────────────────────────────────────────
#
# Revisión 2026-11 (multiempresa). La matriz era UNA para toda la plataforma,
# sembrada sin empresa, y se leía y escribía confiando en el filtro de la
# sesión: un administrador de empresa veía la matriz vacía (las filas globales
# no son de su empresa), cada visita volvía a sembrarla (contaba 0), lo que
# editaba quedaba en filas propias que la comprobación podía no leer, y lo que
# se restringía podía aplicarse a otras empresas. Ahora:
#
#   · filas globales (organization_id NULL) = valores por defecto, sembradas
#     una vez y ampliadas con los módulos nuevos;
#   · filas de una empresa = sus excepciones; ganan sobre las globales;
#   · leer, escribir y restablecer nombran la empresa explícitamente.

def _globales(db: Session):
    return db.query(RolePermission).filter(RolePermission.organization_id.is_(None))


def ensure_matrix_seeded(db: Session, default_matrix: dict) -> None:
    """Siembra los valores globales si no hay ninguno. Idempotente."""
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        if _globales(db).count():
            return
        db.bulk_save_objects([
            RolePermission(id=str(uuid.uuid4()), organization_id=None, role=role, module=module,
                           action=action, allowed=allowed)
            for role, modules in default_matrix.items()
            for module, actions in modules.items()
            for action, allowed in actions.items()])
        db.commit()


def ensure_matrix_covers_all_modules(db: Session, default_matrix: dict, fastapi_app) -> int:
    """Completa los valores globales para TODOS los módulos que expone la API.

    Auditoría 2026-08 (hallazgo 28): la lista de módulos se deriva del router
    (app/core/grc_catalog.py). Las casillas nuevas nacen con ``allowed=True``:
    la matriz es un control ADITIVO que solo puede quitar permiso. Devuelve
    cuántas filas creó. Idempotente. `fastapi_app` lo pasa la ruta
    (`request.app`): importar `app.main` desde un servicio invertía las capas.
    """
    from app.core.grc_catalog import discover_module_actions
    from app.db.session import sin_filtro_de_tenant

    por_modulo = discover_module_actions(fastapi_app)
    roles = list(default_matrix.keys())
    with sin_filtro_de_tenant(db):
        ids_por_celda = {(r.role, r.module, r.action): r.id for r in _globales(db).with_entities(
            RolePermission.id, RolePermission.role, RolePermission.module, RolePermission.action)}
        existentes = set(ids_por_celda)
        nuevas = []
        for modulo, acciones in por_modulo.items():
            for rol in roles:
                declarado = default_matrix.get(rol, {}).get(modulo, {})
                for accion in sorted(acciones):
                    if (rol, modulo, accion) not in existentes:
                        nuevas.append(RolePermission(id=str(uuid.uuid4()), organization_id=None, role=rol,
                                                     module=modulo, action=accion,
                                                     allowed=bool(declarado.get(accion, True))))
        if nuevas:
            db.bulk_save_objects(nuevas)
        # Revisión GRC 2026-11b: las casillas GLOBALES de módulos o acciones que
        # ya no tienen ruta (rutas borradas en las auditorías, módulos escritos a
        # mano como `service_desk` o `hr`) o de roles que no existen (`client`)
        # se pintaban en la pantalla sin gobernar nada. Se retiran; las
        # excepciones de una empresa no se tocan (la ruta las filtra al leer).
        muertas = [(r, m, a) for (r, m, a) in existentes
                   if r not in roles or a not in por_modulo.get(m, ())]
        # 10-12-2026: un solo DELETE por ids (antes uno por casilla: 133 consultas al abrir la matriz recién
        # sembrada, `GET /grc/permissions` con 145 consultas en tests/test_tope_de_consultas_por_ruta.py).
        ids_muertas = [ids_por_celda[c] for c in muertas]
        for i in range(0, len(ids_muertas), 500):   # trozos: tope de parámetros de SQLite
            _globales(db).filter(RolePermission.id.in_(ids_muertas[i:i + 500])).delete(synchronize_session=False)
        if nuevas or muertas:
            # PENDIENTE 55 [A2]: la sincronización de la matriz global deja rastro en la cadena (antes, ninguno).
            from app.services.audit import audit_log
            audit_log(db, None, "UPDATE", "role_permission_matrix", None, "global",
                      new_values={"creadas": len(nuevas),
                                  "retiradas": [f"{r}:{m}:{a}" for r, m, a in sorted(muertas)][:200]},
                      metadata={"accion": "sincronizar_con_las_rutas"})
            db.commit()
    return len(nuevas)


def celdas_vivas(fastapi_app, roles) -> set:
    """(rol, módulo, acción) que gobiernan algo hoy: el rol existe y la ruta también."""
    from app.core.grc_catalog import discover_module_actions
    return {(r, m, a) for m, acciones in discover_module_actions(fastapi_app).items()
            for a in acciones for r in roles}


def _descripcion_de_regla(db: Session, regla: dict, organization_id: Optional[str], idioma: Optional[str] = None) -> str:
    """La descripción que se guarda: las de serie son claves `sod.*` de `textos_de_salida` y se escriben
    en el idioma de la empresa (23-11-2026; antes castellano fijo). Una descripción propia se respeta."""
    d = regla["description"]
    if not d.startswith("sod."):
        return d
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    return texto(d, idioma or idioma_de_salida(db, org_id=organization_id))


def _clave_de_regla(regla: dict) -> Optional[str]:
    """La clave `sod.*` de la descripción de serie (migración 200), o None si es propia."""
    d = regla["description"]
    return d if d.startswith("sod.") else None


def _clave_de_nombre(regla: dict) -> Optional[str]:
    """La clave `sod_nombre.*` del nombre de serie (migración 379): la de la descripción con otro prefijo."""
    clave = _clave_de_regla(regla)
    return "sod_nombre." + clave[len("sod."):] if clave else None


def codigo_de_regla_sod(db: Session, organization_id: Optional[str], existe=None) -> str:
    """El siguiente código «SOD-001» de la empresa (numeración común, PENDIENTE 95a). `existe`: al sembrar una
    empresa sin reglas no hay códigos ocupados que buscar en la tabla (una consulta menos por regla)."""
    from app.services.numbering import PREFIJO_REGLA_SOD, siguiente_codigo
    return siguiente_codigo(db, "sod_rule", prefijo=PREFIJO_REGLA_SOD, relleno=3, org_id=organization_id,
                            existe=existe)


def _regla_de_serie(db: Session, r: dict, organization_id: str, idioma: Optional[str] = None,
                    existe=None) -> SodRule:
    """Una regla de `DEFAULT_SOD_RULES` para esa empresa, con su código y su nombre en el idioma de la empresa.
    `idioma` y `existe`: al sembrar varias, se resuelven una vez para todas (sin consultas por regla)."""
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    idioma = idioma or idioma_de_salida(db, org_id=organization_id)
    clave_nombre = _clave_de_nombre(r)
    return SodRule(id=str(uuid.uuid4()), organization_id=organization_id,
                   code=codigo_de_regla_sod(db, organization_id, existe),
                   name=texto(clave_nombre, idioma) if clave_nombre else r["description"][:200],
                   nombre_clave=clave_nombre,
                   module_a=r["module_a"], action_a=r["action_a"],
                   module_b=r["module_b"], action_b=r["action_b"],
                   risk=r["risk"], description=_descripcion_de_regla(db, r, organization_id, idioma),
                   texto_clave=_clave_de_regla(r),
                   roles_conflict=json.dumps(r["roles_conflict"]))


def ensure_sod_seeded(db: Session, default_sod_rules: list, organization_id: Optional[str] = None,
                      commit: bool = True) -> None:
    """Siembra las reglas SoD por defecto EN ESA EMPRESA si no tiene ninguna.

    Revisión 2026-11: contaba con el filtro de la sesión y sembraba sin empresa.
    Cada empresa tiene su copia, así que editar una regla no toca a las demás.
    `commit=False` (segunda auditoría 2026-11): sólo `flush`, para sembrar
    dentro de la transacción de quien comprueba la autoaprobación.

    24-11-2026 (migración 208): `grc_sod_rules.organization_id` es NOT NULL y
    no hay reglas globales; sin empresa (superadmin sin empresa elegida) no se
    siembra nada. `bulk_save_objects` no pasa por el sellado del flush, así que
    aquí no hay red: sembrar con NULL rompería con un IntegrityError.
    """
    if not organization_id:
        return
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        q = db.query(SodRule)
        q = q.filter(SodRule.organization_id == organization_id) if organization_id \
            else q.filter(SodRule.organization_id.is_(None))
        if q.count():
            _anadir_reglas_nuevas_una_vez(db, default_sod_rules, organization_id, commit)
            return
        # Empresa sin reglas: ningún código está ocupado y el idioma es uno para todas (95a: `/grc/sod-check` llegó
        # a 133 consultas buscando idioma y código ocupado regla a regla; ahora pasa el tope de 100).
        from app.services.formato_regional import idioma_de_salida
        idioma, usados = idioma_de_salida(db, org_id=organization_id), set()

        def _libre(codigo: str) -> bool:
            ocupado = codigo in usados
            usados.add(codigo)
            return ocupado
        db.bulk_save_objects([_regla_de_serie(db, r, organization_id, idioma, _libre) for r in default_sod_rules])
        if commit:
            db.commit()
        else:
            db.flush()


#: Reglas por defecto añadidas en la segunda auditoría 2026-11. Las empresas que
#: ya tenían reglas las reciben UNA vez (marca en app_settings), para no volver a
#: crear una regla que un administrador haya borrado a propósito.
_REGLAS_NUEVAS_2026_11 = {("budgets", "crear", "budgets", "aprobar"), ("sd", "crear", "sd", "aprobar")}
_MARCA_REGLAS_2026_11 = "grc.sod.reglas_2026_11"
#: Auditorías F2 (30-11-2026, docs/AUDITORIAS.md §11.7): las cinco reglas del módulo, también UNA vez.
_REGLAS_NUEVAS_AUDITORIAS = {("auditorias", "ser_auditado", "auditorias", "auditar"),
                             ("auditorias", "ejecutar", "auditorias", "cerrar"),
                             ("auditorias", "corregir", "auditorias", "cerrar_hallazgo"),
                             ("auditorias", "hacer_accion", "auditorias", "verificar"),
                             ("auditorias", "disenar", "auditorias", "publicar")}
_MARCA_REGLAS_AUDITORIAS = "grc.sod.reglas_auditorias_2026_11"
#: Auditorías F6 (30-11-2026, docs/AUDITORIAS.md §15.4): quien propone el programa no lo aprueba, también UNA vez.
_REGLAS_NUEVAS_AUDITORIAS_F6 = {("auditorias", "proponer_programa", "auditorias", "aprobar_programa")}
_MARCA_REGLAS_AUDITORIAS_F6 = "grc.sod.reglas_auditorias_f6_2026_11"
#: Lotes de reglas nuevas (cada uno con su marca en app_settings).
_LOTES_DE_REGLAS_NUEVAS = ((_REGLAS_NUEVAS_2026_11, _MARCA_REGLAS_2026_11),
                           (_REGLAS_NUEVAS_AUDITORIAS, _MARCA_REGLAS_AUDITORIAS),
                           (_REGLAS_NUEVAS_AUDITORIAS_F6, _MARCA_REGLAS_AUDITORIAS_F6))


def _anadir_reglas_nuevas_una_vez(db: Session, default_sod_rules: list, organization_id, commit: bool) -> None:
    for nuevas, marca in _LOTES_DE_REGLAS_NUEVAS:
        _anadir_lote_una_vez(db, default_sod_rules, organization_id, commit, nuevas, marca)


def _anadir_lote_una_vez(db: Session, default_sod_rules: list, organization_id, commit: bool, nuevas: set,
                         clave_marca: str) -> None:
    from app.models.settings import AppSetting
    marca = db.query(AppSetting).filter(AppSetting.key == clave_marca,
                                        AppSetting.organization_id == organization_id).first()
    if marca is not None:
        return
    existentes = {(r.module_a, r.action_a, r.module_b, r.action_b) for r in db.query(SodRule).filter(
        SodRule.organization_id == organization_id if organization_id else SodRule.organization_id.is_(None))}
    for r in default_sod_rules:
        clave = (r["module_a"], r["action_a"], r["module_b"], r["action_b"])
        if clave in nuevas and clave not in existentes:
            db.add(_regla_de_serie(db, r, organization_id))
    db.add(AppSetting(key=clave_marca, value="1", organization_id=organization_id))
    db.commit() if commit else db.flush()


class _Casilla:
    __slots__ = ("role", "module", "action", "allowed", "organization_id")

    def __init__(self, role, module, action, allowed, organization_id=None):
        self.role, self.module, self.action, self.allowed = role, module, action, allowed
        self.organization_id = organization_id   # None: la casilla global


def get_all_permissions(db: Session, organization_id: Optional[str] = None) -> list:
    """La matriz efectiva de la empresa: lo global, con sus excepciones encima."""
    from sqlalchemy import or_
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        q = db.query(RolePermission)
        q = q.filter(or_(RolePermission.organization_id.is_(None), RolePermission.organization_id == organization_id)) \
            if organization_id else _globales(db)
        filas = q.all()
    efectiva = {}
    for f in sorted(filas, key=lambda f: f.organization_id is not None):   # globales primero
        efectiva[(f.role, f.module, f.action)] = f.allowed
    return [_Casilla(r, m, a, v) for (r, m, a), v in efectiva.items()]


def get_role_permission(db: Session, role: str, module: str, action: str,
                        organization_id: Optional[str] = None):
    """La casilla efectiva (excepción de la empresa, si no la global), o None.

    PENDIENTE 14 (06-12-2026): se evalúa en cada petición; caché corta por empresa, que se vacía al guardar la
    matriz (app/core/cache_de_politicas.py). `_Casilla` es un valor simple, no una fila del ORM.
    """
    from app.core import cache_de_politicas as _cp
    return _cp.obtener(_cp.GRC, (organization_id, role, module, action),
                       lambda: _casilla_sin_cache(db, role, module, action, organization_id))


def _casilla_sin_cache(db: Session, role: str, module: str, action: str, organization_id: Optional[str]):
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        base = db.query(RolePermission).filter(RolePermission.role == role, RolePermission.module == module,
                                               RolePermission.action == action)
        # Una sola consulta (se evalúa en cada petición): la de la empresa y la
        # global; manda la de la empresa.
        if organization_id:
            filas = base.filter((RolePermission.organization_id == organization_id)
                                | RolePermission.organization_id.is_(None)).all()
            fila = (next((f for f in filas if f.organization_id == organization_id), None)
                    or next((f for f in filas if f.organization_id is None), None))
        else:
            fila = base.filter(RolePermission.organization_id.is_(None)).first()
    return _Casilla(fila.role, fila.module, fila.action, fila.allowed, fila.organization_id) if fila else None


def upsert_permission(
    db: Session,
    role: str, module: str, action: str,
    allowed: bool, updated_by: Optional[str],
    organization_id: Optional[str] = None,
):
    """Guarda la excepción de la empresa (sin empresa: el valor global). Devuelve (fila, valor anterior)."""
    from app.db.session import sin_filtro_de_tenant
    anterior = get_role_permission(db, role, module, action, organization_id)
    with sin_filtro_de_tenant(db):
        q = db.query(RolePermission).filter(RolePermission.role == role, RolePermission.module == module,
                                            RolePermission.action == action)
        q = q.filter(RolePermission.organization_id == organization_id) if organization_id \
            else q.filter(RolePermission.organization_id.is_(None))
        row = q.first()
        if row:
            row.allowed, row.updated_by = allowed, updated_by
        else:
            row = RolePermission(id=str(uuid.uuid4()), organization_id=organization_id, role=role, module=module,
                                 action=action, allowed=allowed, updated_by=updated_by)
            db.add(row)
    return row, (anterior.allowed if anterior else None)


def reset_permission_matrix(db: Session, default_matrix: dict, organization_id: Optional[str] = None) -> None:
    """Con empresa: quita sus excepciones (vuelve a los valores globales).
    Sin empresa (superadmin de plataforma): rehace los valores globales."""
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        if organization_id:
            db.query(RolePermission).filter(RolePermission.organization_id == organization_id).delete()
            db.commit()
            return
        # Baja (auditoría 22-11-2026): borrar y volver a sembrar en la MISMA
        # transacción (antes dos commits: entre uno y otro la matriz global
        # quedaba vacía y cualquier comprobación de permiso la veía así).
        _globales(db).delete()
        db.bulk_save_objects([
            RolePermission(id=str(uuid.uuid4()), organization_id=None, role=role, module=module,
                           action=action, allowed=allowed)
            for role, modules in default_matrix.items()
            for module, actions in modules.items()
            for action, allowed in actions.items()])
        db.commit()


# ── SoD Rules CRUD ────────────────────────────────────────────────────────────

def _sod_de(db: Session, organization_id: Optional[str]):
    # Migración 262: las reglas retiradas no se listan ni se evalúan (siguen en la base como rastro).
    q = db.query(SodRule).filter(SodRule.retired_at.is_(None))
    return q.filter(SodRule.organization_id == organization_id) if organization_id else q


def list_sod_rules_db(db: Session, organization_id: Optional[str] = None):
    """Las reglas SoD de la empresa, por código (PENDIENTE 95a; antes por riesgo, que ordenaba por el texto)."""
    return _sod_de(db, organization_id).order_by(SodRule.code).all()


def create_sod_rule_db(
    db: Session,
    name: str,
    module_a: str, action_a: str,
    module_b: str, action_b: str,
    risk: str, description: Optional[str],
    roles_conflict: List[str],
    mitigated_by_workflow_id: Optional[str],
    created_by: Optional[str],
    organization_id: Optional[str] = None,
):
    """Create and persist a new SodRule. Returns the new rule (before commit).

    Revisión GRC 16-11-2026: la empresa se nombra (antes dependía de que la
    sesión la sellara al hacer flush). PENDIENTE 95a: nombre propio y código de la serie común.
    """
    rule = SodRule(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        code=codigo_de_regla_sod(db, organization_id), name=name,
        module_a=module_a, action_a=action_a,
        module_b=module_b, action_b=action_b,
        risk=risk, description=description,
        roles_conflict=json.dumps(roles_conflict),
        mitigated_by_workflow_id=mitigated_by_workflow_id or None,
        created_by=created_by,
    )
    db.add(rule)
    return rule


def validar_regla_sod(db: Session, fastapi_app, roles, organization_id: Optional[str], datos: dict) -> None:
    """422 si la regla no puede gobernar nada; 404 si el flujo de mitigación no es de la empresa.

    Revisión GRC 16-11-2026. Antes se guardaba cualquier módulo, acción o rol
    (texto libre): una regla con un módulo inexistente no se dispara nunca y
    `/sod-check` la daba por buena. Y el flujo de mitigación era un id sin
    comprobar, así que podía apuntar a un flujo de otra empresa.
    `datos` trae lo que se fija: en un alta, todo; en un PATCH, las dos
    operaciones completas (guardadas + enviadas) sólo si se cambia alguna, y
    roles o flujo sólo si se envían; así desactivar una regla antigua no exige
    revalidarla entera.
    """
    from app.core.grc_catalog import GRC_ACTIONS, discover_module_actions
    from app.models.billing_reports import ApprovalWorkflow
    catalogo = discover_module_actions(fastapi_app)
    for lado in ("a", "b"):
        modulo, accion = datos.get(f"module_{lado}"), datos.get(f"action_{lado}")
        if modulo is not None and modulo not in catalogo:
            raise error(422, "modulo_desconocido", modulo=modulo)
        # La acción es del vocabulario GRC, no necesariamente una casilla de la
        # matriz: «aprobar» una factura o un gasto no tiene ruta propia en su
        # módulo y es justo lo que vigila el registro de autoaprobaciones
        # (`grc_sod`). `/sod-check` dice qué reglas no puede evaluar.
        if accion is not None and accion not in GRC_ACTIONS:
            raise error(422, "accion_desconocida_valor", accion=accion)
    if "module_a" in datos and             (datos["module_a"], datos.get("action_a")) == (datos.get("module_b"), datos.get("action_b")):
        raise error(422, "sod_dos_operaciones", detail="Una regla SoD necesita dos operaciones distintas")
    desconocidos = sorted(set(datos.get("roles_conflict") or ()) - set(roles))
    if desconocidos:
        raise error(422, "roles_desconocidos", roles=', '.join(desconocidos))
    flujo = datos.get("mitigated_by_workflow_id")
    if flujo:
        q = db.query(ApprovalWorkflow.id).filter(ApprovalWorkflow.id == flujo)
        if organization_id:
            q = q.filter(ApprovalWorkflow.organization_id == organization_id)
        if q.first() is None:
            raise error(404, "no_encontrado", detail="El flujo de mitigación no existe", que="flujo_de_mitigacion")


def exigir_regla_sod_unica(db: Session, organization_id: Optional[str], datos: dict,
                           rule_id: Optional[str] = None) -> None:
    """409 `sod_regla_repetida` si la empresa ya tiene una regla viva con el mismo par de operaciones.

    Revisión 21-12-2026 (PENDIENTE 94 D): se aceptaban duplicados, y cada uno contaba aparte en
    `/sod-check` y en las infracciones. El par no tiene orden: A–B es la misma regla que B–A.
    Solo mira si `datos` trae las cuatro operaciones (alta, o PATCH que cambia alguna).
    """
    if not all(datos.get(k) for k in ("module_a", "action_a", "module_b", "action_b")):
        return
    a, b = (datos["module_a"], datos["action_a"]), (datos["module_b"], datos["action_b"])
    q = _sod_de(db, organization_id)
    if rule_id:
        q = q.filter(SodRule.id != rule_id)
    for r in q.all():
        if {(r.module_a, r.action_a), (r.module_b, r.action_b)} == {a, b}:
            raise error(409, "sod_regla_repetida")


def _de_la_empresa(db: Session, modelo, organization_id: Optional[str]):
    """Consulta de `modelo` acotada a la empresa nombrada explícitamente.

    Segunda auditoría 2026-11: las lecturas de reglas, infracciones y auditoría
    GRC dependían sólo del filtro de tenant de la sesión; un superadministrador
    (filtro apagado) o un trabajo sin empresa veía las de todas. Ahora nombran
    la empresa; sin empresa se mantiene el comportamiento anterior.
    """
    q = db.query(modelo)
    return q.filter(modelo.organization_id == organization_id) if organization_id else q


def get_sod_rule_or_404(db: Session, rule_id: str, organization_id: Optional[str] = None):
    """Return SodRule by id (de esa empresa) or raise HTTP 404."""
    rule = _de_la_empresa(db, SodRule, organization_id).filter(SodRule.id == rule_id,
                                                              SodRule.retired_at.is_(None)).first()
    if not rule:
        raise ErrorDeDominio(status_code=404)
    return rule


#: Campos de una regla SoD que se pueden cambiar (revisión GRC 16-11-2026:
#: también los módulos y acciones, que la pantalla de edición deja cambiar).
CAMPOS_EDITABLES_SOD = ("name", "module_a", "action_a", "module_b", "action_b", "risk", "description", "is_active",
                        "roles_conflict", "mitigated_by_workflow_id")


def update_sod_rule_db(db: Session, rule, payload: dict) -> None:
    """Apply allowed field updates to a SodRule and commit."""
    for k, v in payload.items():
        if k in CAMPOS_EDITABLES_SOD and not _sin_cambio(rule, k, v):
            if k == "roles_conflict":
                v = json.dumps(v or [])
            if k == "mitigated_by_workflow_id":
                v = v or None
            _soltar_texto_de_serie(rule, k)
            setattr(rule, k, v)
    db.commit()


def _sin_cambio(rule, campo: str, valor) -> bool:
    """Nombre vacío (no se borra) o texto igual al que se ve: no se toca, y la regla de serie sigue traduciéndose
    (la pantalla de edición reenvía el nombre y la descripción pintados aunque no se cambien)."""
    if campo == "name":
        return not valor or valor == nombre_de_regla_sod(rule)
    if campo == "description":
        from app.services.textos_guardados import pintar_campo
        return bool(rule.texto_clave) and valor == pintar_campo(rule, "description", clave="texto_clave",
                                                                params="texto_params")
    return False


def _soltar_texto_de_serie(rule, campo: str) -> None:
    """Migraciones 200 y 379: un texto escrito a mano deja de ser el de serie (y de traducirse)."""
    if campo == "description":
        rule.texto_clave = None
        rule.texto_params = None
    elif campo == "name":
        rule.nombre_clave = None


def delete_sod_rule_db(db: Session, rule, user_id: Optional[str] = None) -> None:
    """Retira la regla SoD (PENDIENTE 6, migración 262): deja de evaluarse pero no se borra.

    Antes se borraba de verdad: se perdía qué se vigilaba y desde cuándo, y con infracciones registradas
    el borrado chocaba con su FK RESTRICT (500).
    """
    rule.is_active = False
    rule.retired_at = datetime.now(timezone.utc)
    rule.retired_by = user_id
    db.commit()


# ── SoD Check ─────────────────────────────────────────────────────────────────

def get_active_sod_rules(db: Session, organization_id: Optional[str] = None):
    """Las reglas SoD activas de la empresa."""
    return _sod_de(db, organization_id).filter(SodRule.is_active == True).all()


# ── SoD Violations ────────────────────────────────────────────────────────────

def list_violations_db(db: Session, resolved: Optional[bool], limit: int,
                       organization_id: Optional[str] = None):
    """Return SodViolation rows (de esa empresa), optionally filtered by resolved status."""
    from sqlalchemy.orm import joinedload
    q = _de_la_empresa(db, SodViolation, organization_id).options(joinedload(SodViolation.user),
                                                                  joinedload(SodViolation.rule))
    if resolved is not None:
        q = q.filter(SodViolation.resolved == resolved)
    return q.order_by(SodViolation.detected_at.desc()).limit(limit).all()


def get_violation_or_404(db: Session, violation_id: str, organization_id: Optional[str] = None):
    """Return SodViolation by id (de esa empresa) or raise HTTP 404."""
    v = _de_la_empresa(db, SodViolation, organization_id).filter(SodViolation.id == violation_id).first()
    if not v:
        raise ErrorDeDominio(status_code=404)
    return v


def resolve_violation_db(db: Session, v, resolution_note: Optional[str], user_id: Optional[str] = None) -> None:
    """Marca la infracción SoD como resuelta, con quién la resolvió (migración 262)."""
    v.resolved = True
    v.resolved_at = datetime.now(timezone.utc)
    v.resolution_note = resolution_note
    v.resolved_by = user_id
    db.commit()


# ── Audit Log ─────────────────────────────────────────────────────────────────

def list_audit_log_db(
    db: Session,
    severity: Optional[str],
    action_type: Optional[str],
    limit: int,
    organization_id: Optional[str] = None,
):
    """Eventos GRC (de esa empresa) de la auditoria comun, con filtros. D-15."""
    from sqlalchemy.orm import joinedload
    from app.services.audit import filtro_de_metadato, metadatos
    q = _de_la_empresa(db, AuditLog, organization_id).options(joinedload(AuditLog.user)).filter(
        AuditLog.resource == RECURSO_GRC)
    if severity:
        q = q.filter(filtro_de_metadato("severity", severity))
    if action_type:
        q = q.filter(filtro_de_metadato("action_type", action_type))
    filas = q.order_by(AuditLog.created_at.desc()).limit(limit).all()
    # El LIKE es un prefiltro: aqui la comprobacion exacta.
    return [e for e in filas
            if (not severity or (metadatos(e).get("severity") or "info") == severity)
            and (not action_type or metadatos(e).get("action_type") == action_type)]


# ── Permission check (internal utility) ──────────────────────────────────────

# ── Serialization helpers ───────────────────────────────────────────────────────────

def nombre_de_regla_sod(r) -> Optional[str]:
    """El nombre de la regla en el idioma de quien mira (las de serie, por `nombre_clave`)."""
    from app.services.textos_guardados import pintar_campo
    return pintar_campo(r, "name", clave="nombre_clave") if r is not None else None


def serialize_sod_rule(r) -> dict:
    import json as _json
    from app.services.textos_guardados import pintar_campo as _pintar_campo
    return {
        "id": r.id, "code": r.code, "name": nombre_de_regla_sod(r), "module_a": r.module_a, "action_a": r.action_a,
        "module_b": r.module_b, "action_b": r.action_b,
        "risk": r.risk, "description": _pintar_campo(r, "description", clave="texto_clave", params="texto_params"),
        "is_active": r.is_active,
        "roles_conflict": _json.loads(r.roles_conflict or "[]"),
        "mitigated_by_workflow_id": r.mitigated_by_workflow_id,
        "created_at": str(r.created_at)[:10] if r.created_at else None,
    }


def serialize_violation(v) -> dict:
    return {
        "id": v.id, "rule_id": v.rule_id,
        # PENDIENTE 95a: la regla incumplida por su código y nombre (nunca su id en pantalla).
        "rule_code": v.rule.code if v.rule else None, "rule_name": nombre_de_regla_sod(v.rule),
        "user_id": v.user_id,
        "user_name": v.user.full_name if v.user else None,
        "role": v.role,
        "context_type": v.context_type, "context_id": v.context_id,
        "detected_at": str(v.detected_at)[:19] if v.detected_at else None,
        "resolved": v.resolved,
        "resolved_at": str(v.resolved_at)[:19] if v.resolved_at else None,
        "resolution_note": v.resolution_note,
        "resolved_by_name": v.resolutor.full_name if getattr(v, "resolutor", None) else None,
    }
