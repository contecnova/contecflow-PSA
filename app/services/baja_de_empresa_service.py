"""Baja definitiva de una empresa: cuarentena, exportación y borrado.

Revisión multitenant 2026-11 (como contecpos, ADR-019):

1. **Pedir la baja** suspende la empresa en el acto (nadie entra, las sesiones
   abiertas se cortan) y abre una cuarentena de `TENANT_DELETION_QUARANTINE_DAYS`.
2. Durante la cuarentena se puede **deshacer**, y se puede **descargar** todo lo
   suyo (un ZIP con un JSON por tabla).
3. Al vencer, el trabajo diario **borra** sus filas de todas las tablas, en
   orden de dependencias y en una sola transacción: o se borra todo o nada.
   Tras el `commit`, sus ficheros de los almacenes (PENDIENTE 99, `app/services/ficheros_de_empresa.py`).

Los usuarios cuya ficha es de la empresa pero que pertenecen a otras no se
borran: su ficha pasa a otra de sus empresas y solo pierden esta.
"""
from __future__ import annotations

import io
import json
import logging
import zipfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import Base
from app.models.mfa import Organization
from app.models.user import User, UserOrganizationMembership
from app.core.codigos_de_error import error
from app.core.codigos_de_error import ErrorConCodigo
import base64
from app.db.auditoria_inmutable import purgar_registro_de_empresa
from app.db.bloqueo_legal import bloqueos_activos
from app.db.session import sin_filtro_de_tenant
from app.services.trabajos_de_fondo import FalloEnOrganizaciones

_log = logging.getLogger(__name__)


def _dias_de_cuarentena(db: Session) -> int:
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    return int(get_runtime_int(db, "TENANT_DELETION_QUARANTINE_DAYS") or settings.TENANT_DELETION_QUARANTINE_DAYS)


def pedir_baja(db: Session, org: Organization, motivo: str, actor) -> Organization:
    if not (motivo or "").strip():
        raise ValueError("motivo_requerido")
    ahora = datetime.now(timezone.utc)
    org.is_active = False
    org.suspension_reason = f"Baja: {motivo.strip()}"
    # M57 (auditoría 22-11-2026): pedirla otra vez no reinicia la cuarentena
    # (antes cada repetición movía la fecha de purga hacia delante).
    if org.deletion_requested_at is None:
        org.deletion_requested_at = ahora
        org.deletion_purge_after = ahora + timedelta(days=_dias_de_cuarentena(db))
        org.deletion_requested_by = getattr(actor, "id", None)
    db.commit()
    return org


def deshacer_baja(db: Session, org: Organization) -> Organization:
    """Cancela la baja; la empresa sigue suspendida hasta que se reactive."""
    if org.deletion_requested_at is None:
        raise ValueError("sin_baja")
    org.deletion_requested_at = org.deletion_purge_after = org.deletion_requested_by = None
    db.commit()
    return org


# ── Qué es de la empresa ─────────────────────────────────────────────────────

def _tablas_con_organizacion():
    return [t for t in Base.metadata.sorted_tables if "organization_id" in t.c]


def _tablas_con_org_id():
    """Tablas cuya columna de empresa se llama `org_id` (con FK a organizations)."""
    return [t for t in Base.metadata.sorted_tables
            if "organization_id" not in t.c and "org_id" in t.c
            and any(fk.column.table.name == "organizations" for fk in t.c.org_id.foreign_keys)]


def _tablas_de_sus_usuarios():
    """Tablas sin `organization_id` que cuelgan de `users`: (tabla, columnas hacia users)."""
    out = []
    for t in Base.metadata.sorted_tables:
        if "organization_id" in t.c:
            continue
        cols = [fk.parent for fk in t.foreign_keys if fk.column.table.name == "users"]
        if cols:
            out.append((t, cols))
    return out


def _usuarios_que_se_van(db: Session, org_id: str) -> tuple[set, dict]:
    """(los que se borran, {usuario: otra empresa} de los que solo pierden esta)."""
    # Los superadmins de la plataforma nunca se borran: se quedan sin empresa.
    de_ficha = {u for (u,) in db.execute(sa.select(User.id).where(
        User.organization_id == org_id, User.is_superadmin.isnot(True)))}
    otras = {}
    for uid, otra in db.execute(sa.select(UserOrganizationMembership.user_id, UserOrganizationMembership.organization_id)
                                .where(UserOrganizationMembership.user_id.in_(de_ficha),
                                       UserOrganizationMembership.organization_id != org_id)):
        otras.setdefault(uid, otra)
    return de_ficha - set(otras), otras


#: M57: columnas con secretos que NO salen en la copia de la empresa (claves de
#: API, tokens, contraseñas, secretos cifrados): se exportan como «[REDACTED]».
_PARTES_SECRETAS = ("password", "secret", "token", "api_key", "_enc", "private_key", "otp")


def _es_secreta(columna: str) -> bool:
    c = columna.lower()
    return any(p in c for p in _PARTES_SECRETAS)


def _a_json(valor):
    """M57 (auditoría 22-11-2026): `Decimal` como texto exacto (antes `float`, que
    perdía céntimos) y binarios en base64 (antes se perdían: `None`)."""
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, (bytes, bytearray, memoryview)):
        return {"base64": base64.b64encode(bytes(valor)).decode()}
    return valor


def _fila(f) -> dict:
    # Solo textos: `tokens_in` o `token_count` (números) no son secretos.
    return {k: ("[REDACTED]" if (isinstance(v, str) and v and _es_secreta(k)) else _a_json(v))
            for k, v in f._mapping.items()}


def exportar(db: Session, org_id: str) -> bytes:
    """ZIP con un JSON por tabla con todas las filas de la empresa."""
    borrar, _ = _usuarios_que_se_van(db, org_id)
    buf = io.BytesIO()
    with sin_filtro_de_tenant(db), zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        resumen = {}
        for t in _tablas_con_organizacion():
            filas = [_fila(f) for f in db.execute(sa.select(t).where(t.c.organization_id == org_id))]
            if t.name == "users":
                for f in filas:
                    f.pop("hashed_password", None)
                    f.pop("mfa_secret", None)
            if filas:
                zf.writestr(f"{t.name}.json", json.dumps(filas, ensure_ascii=False, indent=1, default=str))
                resumen[t.name] = len(filas)
        # Revision multitenant 2026-11b: las tablas cuya columna de empresa es
        # `org_id` (seguridad, ABAC, guardarrailes de IA) tambien son suyas: la
        # purga ya las borraba, pero el export no las llevaba.
        for t in _tablas_con_org_id():
            filas = [_fila(f) for f in db.execute(sa.select(t).where(t.c.org_id == org_id))]
            if filas:
                zf.writestr(f"{t.name}.json", json.dumps(filas, ensure_ascii=False, indent=1, default=str))
                resumen[t.name] = len(filas)
        for t, cols in _tablas_de_sus_usuarios():
            if not borrar or t.name in resumen:
                continue
            cond = sa.or_(*[c.in_(borrar) for c in cols])
            filas = [_fila(f) for f in db.execute(sa.select(t).where(cond))]
            if filas:
                zf.writestr(f"{t.name}.json", json.dumps(filas, ensure_ascii=False, indent=1, default=str))
                resumen[t.name] = len(filas)
        zf.writestr("_resumen.json", json.dumps({"organization_id": org_id, "tablas": resumen,
                                                  "exportado": datetime.now(timezone.utc).isoformat()}, indent=1))
    return buf.getvalue()


# Columnas que solo dicen quien creo o asigno algo: al irse el usuario se vacian
# (la fila es de otro, p. ej. una politica global de la plataforma).
_SOLO_AUTORIA = {"created_by", "assigned_by", "lead_analyst", "assigned_to"}


def _soltar_referencias_externas(db: Session, org_id: str, borrar: set, borrados: dict) -> None:
    for t in Base.metadata.sorted_tables:
        for fk in t.foreign_keys:
            madre = fk.column.table
            if "organization_id" not in madre.c or madre.name == "organizations":
                continue
            if madre.name == "users":
                if not borrar:
                    continue
                ids = sa.select(madre.c.id).where(madre.c.id.in_(borrar))
            else:
                ids = sa.select(fk.column).where(madre.c.organization_id == org_id)
            col = fk.parent
            fuera = col.in_(ids)
            if "organization_id" in t.c:
                fuera = sa.and_(fuera, sa.or_(t.c.organization_id.is_(None), t.c.organization_id != org_id))
            if col.nullable and not col.primary_key:
                db.execute(sa.update(t).where(fuera).values({col.name: None}))
            else:
                n = db.execute(sa.delete(t).where(fuera)).rowcount
                if n:
                    borrados[t.name] = borrados.get(t.name, 0) + n


class BloqueoLegalImpidePurga(RuntimeError):
    """La empresa tiene bloqueos legales activos: sus datos no se pueden borrar."""


def _borrar_lo_de_sus_usuarios(db: Session, borrar: set, borrados: dict) -> None:
    """Lo que cuelga de sus usuarios sin columna de empresa: lo que es suyo se
    borra; si la columna admite NULL (quien lo creo) se vacia."""
    if not borrar:
        return
    for t, cols in _tablas_de_sus_usuarios():
        vaciables = [c for c in cols if c.nullable and c.name in _SOLO_AUTORIA]
        for c in vaciables:
            db.execute(sa.update(t).where(c.in_(borrar)).values({c.name: None}))
        suyas = [c for c in cols if c not in vaciables]
        if suyas:
            n = db.execute(sa.delete(t).where(sa.or_(*[c.in_(borrar) for c in suyas]))).rowcount
            if n:
                borrados[t.name] = n


def _mover_superadmins(db: Session, org_id: str) -> None:
    """Los superadmins que viven en ella pasan a otra empresa (la columna no
    admite NULL en Postgres). Si no queda ninguna, no se borra."""
    if not db.execute(sa.select(User.id).where(User.organization_id == org_id, User.is_superadmin.is_(True))).first():
        return
    otra = db.execute(sa.select(Organization.id).where(Organization.id != org_id)
                      .order_by(Organization.created_at)).scalar()
    if otra is None:
        raise ErrorConCodigo("empresa_unica_no_borrable", detail="Es la única empresa y en ella vive el superadmin: no se puede borrar")
    db.execute(sa.update(User.__table__).where(User.organization_id == org_id, User.is_superadmin.is_(True))
               .values(organization_id=otra))


def _borrar_tablas_de_la_empresa(db: Session, org_id: str, borrar: set, borrados: dict) -> None:
    """Las tablas de la empresa, de hijas a madres (de `users`, solo los que se van)."""
    for t in reversed(_tablas_con_organizacion()):
        # `audit_logs` ya la borró `purgar_registro_de_empresa` (PENDIENTE 107); los permisos son de la purga.
        if t.name in ("organizations", "audit_log_purge_permits", "audit_logs"):
            continue
        cond = t.c.organization_id == org_id
        if t.name == "users":
            cond = sa.and_(cond, t.c.id.in_(borrar)) if borrar else sa.false()
        n = db.execute(sa.delete(t).where(cond)).rowcount
        if n:
            borrados[t.name] = n


def _borrar_por_otra_columna_de_empresa(db: Session, org_id: str, borrados: dict) -> None:
    """Lo que apunta a la empresa por otra columna (p. ej. `org_id`) tambien es suyo."""
    for t in reversed(Base.metadata.sorted_tables):
        for fk in t.foreign_keys:
            if fk.column.table.name == "organizations" and fk.parent.name != "organization_id":
                n = db.execute(sa.delete(t).where(fk.parent == org_id)).rowcount
                if n:
                    borrados[t.name] = borrados.get(t.name, 0) + n


def purgar(db: Session, org_id: str) -> dict:
    """Borra todo lo de la empresa en una transacción y después sus ficheros.

    Devuelve `{"filas": {tabla: n}, "ficheros": {...}}` (`ficheros_de_empresa.borrar`).

    Revisión 2026-11: con un bloqueo legal activo no se borra nada (la purga se
    niega y la empresa sigue en cuarentena hasta que se levante).

    PENDIENTE 99 (21-12-2026, RGPD): antes se quedaban sus ficheros en los almacenes. Ahora, ANTES de borrar las
    filas se recogen sus claves y sus destinos (el propio de la empresa incluido); tras el `commit` se borran y se
    barren sus carpetas. Un fichero que no se puede borrar no deshace la purga: queda registrado y contado.
    """
    from app.services import ficheros_de_empresa
    activos = bloqueos_activos(db, org_id)
    if activos:
        raise BloqueoLegalImpidePurga(", ".join(sorted({b.case_reference for b in activos})))
    borrados: dict = {}
    # 23-11-2026: `audit_logs` es de solo añadir en la base (triggers de la
    # migración 199, `app/db/auditoria_inmutable.py`). La purga es el único
    # borrado. PENDIENTE 107 (22-12-2026): en PostgreSQL lo hace la función del
    # dueño del esquema (el rol de la aplicación ya no tiene DELETE sobre
    # `audit_logs` ni puede abrir permisos), que exige la baja vencida.
    with sin_filtro_de_tenant(db):
        recogido = ficheros_de_empresa.recoger(db, org_id)
        destinos = ficheros_de_empresa.destinos(db, org_id)
        n_registro = purgar_registro_de_empresa(db, org_id)
        if n_registro:
            borrados["audit_logs"] = n_registro
        borrar, se_quedan = _usuarios_que_se_van(db, org_id)
        # Los que tienen otra empresa: su ficha pasa a ella.
        for uid, otra in se_quedan.items():
            db.execute(sa.update(User.__table__).where(User.id == uid).values(organization_id=otra))
        _borrar_lo_de_sus_usuarios(db, borrar, borrados)
        _mover_superadmins(db, org_id)
        # Lo de FUERA de la empresa (otras empresas, filas globales) que apunta a
        # algo suyo: se vacia la referencia si admite NULL, si no la fila se va.
        # Medido en Postgres: registros de IA globales apuntaban a sus usuarios.
        _soltar_referencias_externas(db, org_id, borrar, borrados)
        _borrar_tablas_de_la_empresa(db, org_id, borrar, borrados)
        _borrar_por_otra_columna_de_empresa(db, org_id, borrados)
        db.execute(sa.delete(Organization.__table__).where(Organization.id == org_id))
    db.commit()
    return {"filas": borrados, "ficheros": ficheros_de_empresa.borrar(org_id, recogido, destinos)}


def _hecha(org_id: str, resultado: dict, fallos: dict) -> dict:
    """El resumen de una purga (filas y ficheros) para el registro y el resultado de la tarea."""
    filas = sum(resultado["filas"].values())
    ficheros = resultado["ficheros"]
    _log.warning("Empresa %s borrada tras su cuarentena: %d filas; ficheros: %d borrados, %d en sus carpetas, "
                 "%d fallidos, %d carpetas fallidas", org_id, filas, ficheros["borrados"], ficheros["en_carpetas"],
                 ficheros["fallidos"], ficheros["carpetas_fallidas"])
    if ficheros["fallidos"] or ficheros["carpetas_fallidas"]:
        # Las filas ya no están (no se reintenta): la tarea no queda en SUCCESS y las claves están en el registro.
        fallos[org_id] = (f"ficheros sin borrar: {ficheros['fallidos']}, "
                          f"carpetas sin barrer: {ficheros['carpetas_fallidas']}")
    return {"organization_id": org_id, "rows": filas, "files": ficheros}


def purgar_caducadas(db: Session) -> list:
    """Trabajo diario: borra las empresas cuya cuarentena ha vencido."""
    ahora = datetime.now(timezone.utc)
    hechas = []
    vencidas = [o for (o,) in db.query(Organization.id).filter(
        Organization.deletion_purge_after.isnot(None), Organization.deletion_purge_after <= ahora).all()]
    fallos: dict = {}
    for org_id in vencidas:
        try:
            hechas.append(_hecha(org_id, purgar(db, org_id), fallos))
        except BloqueoLegalImpidePurga as exc:
            # Esperado: sigue en cuarentena hasta que se levante el bloqueo.
            db.rollback()
            _log.warning("Empresa %s con bloqueo legal (%s): no se borra", org_id, exc)
        except Exception as exc:
            db.rollback()
            _log.exception("No se pudo borrar la empresa %s; se reintenta mañana", org_id)
            fallos[org_id] = f"{type(exc).__name__}: {exc}"[:300]
    if fallos:
        # Revision multitenant 2026-11b: se registraba y la tarea quedaba en
        # SUCCESS (regla #37 del worker). Las demas ya se borraron.
        raise FalloEnOrganizaciones("purgar_empresas_caducadas", fallos, {"hechas": hechas})
    return hechas


def purgar_caducadas_job() -> list:
    # import tardío: los tests sustituyen `worker_db_session`
    from app.db.session import worker_db_session
    with worker_db_session() as db:
        return purgar_caducadas(db)


def obtener(db: Session, org_id: str) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise ValueError("not_found")
    return org


def usuario_de(db: Session, user_id: str) -> User:
    with sin_filtro_de_tenant(db):
        usuario = db.get(User, user_id)
    if usuario is None:
        raise ValueError("not_found")
    return usuario


# ── Lo que hacen los endpoints de superadmin: auditar y confirmar ─────────────

def _obtener_o_404(db: Session, org_id: str) -> Organization:
    try:
        return obtener(db, org_id)
    except ValueError:
        raise error(404, "no_encontrado", detail="Empresa no encontrada", que="empresa")


def pedir_baja_auditada(db: Session, org_id: str, motivo: str, actor) -> Organization:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    org = _obtener_o_404(db, org_id)
    try:
        pedir_baja(db, org, motivo, actor)
    except ValueError:
        raise error(422, "baja_requiere_motivo")
    audit_log(db, actor, "ORG_DELETION_REQUESTED", "organizations", org.id, motivo[:200])
    db.commit()
    return org


def deshacer_baja_auditada(db: Session, org_id: str, actor) -> Organization:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    org = _obtener_o_404(db, org_id)
    try:
        deshacer_baja(db, org)
    except ValueError:
        raise error(409, "empresa_sin_baja_pedida")
    audit_log(db, actor, "ORG_DELETION_CANCELLED", "organizations", org.id, org.name)
    db.commit()
    return org


def exportar_auditado(db: Session, org_id: str, actor) -> tuple[Organization, bytes]:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    org = _obtener_o_404(db, org_id)
    contenido = exportar(db, org.id)
    audit_log(db, actor, "ORG_EXPORTED", "organizations", org.id, org.name)
    db.commit()
    return org, contenido
