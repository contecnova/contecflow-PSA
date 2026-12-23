from datetime import datetime, timezone
from app.db.buscar_texto import empieza_por
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import is_postgres
from app.models.advanced_config import NumberingSequence
import logging
import re
from app.db.session import _org_del_superadmin, sin_filtro_de_tenant

logger = logging.getLogger(__name__)



#: Prefijos de serie por defecto (solo al crear la secuencia de una empresa; la
#: configurada manda). Ronda 2 auditoria 2026-11-22, §6: antes "PRJ"/"INV" en
#: cada llamante.
PREFIJO_PROYECTO = "PRJ"
PREFIJO_FACTURA = "INV"
PREFIJO_RECTIFICATIVA = "REC"

def _current_year(db: Optional[Session] = None, org_id: Optional[str] = None) -> int:
    """El año en la zona horaria de la empresa (`DEFAULT_TIMEZONE`).

    Auditoria 2026-11-22 (03, bajos m-p): antes en UTC; en Madrid una factura
    del 1 de enero a las 00:30 salia con el año anterior (y el reinicio anual
    llegaba una hora tarde). Sin sesion, o si no se puede leer, UTC."""
    if db is not None:
        try:
            from app.core.timeutil import resolve_zone
            from app.services.settings_service.por_empresa import zona_de_empresa
            return datetime.now(resolve_zone(zona_de_empresa(db, org_id))).year
        except Exception:  # motivo: zona o carrera de creacion: se usa UTC / la secuencia de la otra transaccion
            logger.debug("numbering: zona de la empresa no disponible, año en UTC", exc_info=True)
    return datetime.now(timezone.utc).year


def _render_sequence(sequence: NumberingSequence, number: int, year: int, year_separator: str = "") -> str:
    year_part = str(year) if sequence.include_year else ""
    padded = str(number).zfill(sequence.padding or 4)
    middle = f"{year_part}{year_separator}{padded}" if year_part else padded
    if sequence.prefix:
        return f"{sequence.prefix}{sequence.separator}{middle}{sequence.suffix}"
    return f"{middle}{sequence.suffix}"


def _org(db: Session) -> Optional[str]:
    """La empresa de la secuencia: la misma que el sello pondrá en la fila nueva.

    Revisión 2026-11. Un superadmin no tiene empresa en la sesión, pero al
    insertar la secuencia el sello le pone la suya propia: se buscaba la de
    «sin empresa», nunca aparecía, y crear una factura daba 500.
    """
    info = db.info
    if info.get("organization_id") is not None or info.get("fila_global"):
        return info.get("organization_id")
    return _org_del_superadmin(info)


def _lock_sequence(db: Session, entity: str, org_id: Optional[str] = None):
    """La secuencia de la organizacion, bloqueada hasta el final de la transaccion.

    El filtro va explicito y sin el de tenant: en una sesion de worker no hay
    filtro, y con el de tenant una fila global (sin organizacion) no se ve.
    """

    with sin_filtro_de_tenant(db):
        q = db.query(NumberingSequence).filter(
            NumberingSequence.entity == entity,
            NumberingSequence.organization_id.is_(None) if org_id is None
            else NumberingSequence.organization_id == org_id,
        )
        if is_postgres():
            q = q.with_for_update()
        return q.first()


def _heredada(db: Session, entity: str, org_id: Optional[str]):
    """La secuencia antigua sin organizacion, de la que parte la nueva.

    Antes de 2026-11 habia una sola secuencia por entidad para toda la base.
    Una organizacion que numeraba con ella sigue desde su valor: arrancar de
    cero repetiria numeros que ya existen.
    """
    if org_id is None:
        return None
    return _lock_sequence(db, entity, None)


# ── Dónde vive el código de cada entidad (D-05, 30-11-2026) ──────────────────
#
# Fallo visto: «Certificaciones › contecflow como proveedor» daba 500 (UNIQUE
# projects.organization_id+code con PRJ-0001): la secuencia de la empresa se
# creaba en 0 aunque la empresa ya tuviera PRJ-0001 (sembrado o dado de alta a
# mano), y nada saltaba un código ya usado. Afectaba a TODAS las altas de
# proyecto (cartera, demanda, pipeline, plantillas, proyectos, contecflow como
# proveedor) y a cualquier entidad numerada por aquí. Ahora, para las entidades
# de este registro, la secuencia nueva arranca en el mayor número ya usado en
# la empresa y cualquier código ya ocupado se salta (como `siguiente_codigo`).
CODIGO_DE_ENTIDAD: dict[str, tuple[str, str, str]] = {
    # entidad: (módulo, clase, columna)
    "project": ("app.models.project", "Project", "code"),
    "task": ("app.models.task", "Task", "code"),
    "invoice": ("app.models.billing_reports", "Invoice", "number"),
    "credit_note": ("app.models.billing_reports", "Invoice", "number"),   # facturas rectificativas (PENDIENTE 85)
    "change_request": ("app.models.resources", "ChangeRequest", "code"),
    "deliverable": ("app.models.resources", "Deliverable", "code"),
    "contract": ("app.models.pipeline", "Contract", "code"),
    "work_order": ("app.models.pipeline", "WorkOrder", "code"),
    "opportunity": ("app.models.pipeline", "Opportunity", "code"),
    "risk": ("app.models.pipeline", "Risk", "code"),
    "expense": ("app.models.expenses", "Expense", "code"),
    "demand_request": ("app.models.demanda", "DemandRequest", "code"),
    "itsm_change": ("app.models.service_desk.changes", "ITSMChangeRequest", "number"),
    "major_incident": ("app.models.service_desk.problems", "MajorIncident", "number"),
    "lesson": ("app.models.lecciones", "Leccion", "codigo"),
    "pir": ("app.models.pir", "PirRevision", "codigo"),
    "subcontractor": ("app.models.enterprise", "Subcontractor", "code"),
    "portal_feature_request": ("app.models.client_portal", "FeatureRequest", "code"),
    # 30-11-2026: `portal_change_request` ya no existe; el portal numera sus cambios con
    # `change_request` (una sola secuencia `CR-` por empresa, migración 240).
    "portal_uat_session": ("app.models.client_portal", "UATSession", "code"),
    "internal_charge": ("app.models.clientes_internos", "InternalCharge", "number"),
    # PENDIENTE 75 (docs/FDE.md): contecflow para FDE.
    "fde_despliegue": ("app.models.fde", "ClienteDespliegue", "codigo"),
    "fde_valor": ("app.models.fde", "ValorResultado", "codigo"),
    "fde_necesidad": ("app.models.fde", "NecesidadDeProducto", "codigo"),
    "fde_activo": ("app.models.fde", "ActivoReutilizable", "codigo"),
    "fde_incorporacion": ("app.models.fde", "IncorporacionFuente", "codigo"),
    "fde_estancia": ("app.models.fde", "EstanciaEnCliente", "codigo"),
    # PENDIENTE 76 (docs/portal/PORTAL_DE_VALOR.md): portal de valor del cliente.
    "portal_informe": ("app.models.portal_valor", "InformeEjecutivo", "codigo"),
    "portal_aprobacion": ("app.models.portal_valor", "AprobacionDelCliente", "codigo"),
    "portal_pago": ("app.models.portal_valor", "PagoDelPortal", "codigo"),
    # PENDIENTE 76, bloques 5-7 (docs/portal/PORTAL_SERVICIO.md): alertas, peticiones, cursos y certificados.
    "portal_alerta": ("app.models.portal_alertas", "AlertaDelPortal", "codigo"),
    "portal_peticion": ("app.models.portal_autoservicio", "PeticionDelPortal", "codigo"),
    "portal_curso": ("app.models.training", "Course", "codigo"),
    "portal_certificado": ("app.models.training", "Certification", "cert_id"),
    # PENDIENTE 95a (migración 379): reglas de segregación de funciones «SOD-001».
    "sod_rule": ("app.models.billing_reports", "SodRule", "code"),
}

#: Serie de las reglas SoD (solo al crear la secuencia de la empresa; la configurada manda).
PREFIJO_REGLA_SOD = "SOD-"


def _columna_de_codigo(entity: str):
    """(modelo, columna) del código de `entity`, o None si no está registrada.

    Sin `organization_id` en el modelo (p. ej. peticiones del portal, que cuelgan
    del proyecto) la comprobación de «ocupado» mira toda la tabla: como mucho deja
    un hueco, nunca repite."""
    destino = CODIGO_DE_ENTIDAD.get(entity.split(":", 1)[0])
    if not destino:
        return None
    try:
        import importlib
        modelo = getattr(importlib.import_module(destino[0]), destino[1])
        return modelo, getattr(modelo, destino[2])
    except (ImportError, AttributeError):
        logger.warning("numbering: no se encuentra el código de %s (%s)", entity, destino)
        return None


def _consulta_de_la_empresa(db: Session, modelo, org_id: Optional[str], *entidades):
    q = db.query(*entidades)
    if hasattr(modelo, "organization_id"):
        q = q.filter(modelo.organization_id.is_(None) if org_id is None else modelo.organization_id == org_id)
    return q


def _maximo_usado(db: Session, entity: str, org_id: Optional[str], prefijo_completo: str) -> int:
    """El mayor número final de los códigos de la empresa que empiezan por el prefijo."""
    destino = _columna_de_codigo(entity)
    if destino is None:
        return 0
    modelo, col = destino
    with sin_filtro_de_tenant(db):
        codigos = _consulta_de_la_empresa(db, modelo, org_id, col).filter(empieza_por(col, prefijo_completo))
        return maximo_numerico(c for (c,) in codigos)


def _codigo_usado(db: Session, entity: str, org_id: Optional[str], codigo: str) -> bool:
    destino = _columna_de_codigo(entity)
    if destino is None:
        return False
    modelo, col = destino
    with sin_filtro_de_tenant(db):
        return _consulta_de_la_empresa(db, modelo, org_id, col).filter(col == codigo).first() is not None


_CAMPOS_DE_SERIE = ("prefix", "suffix", "separator", "include_year", "padding", "reset_yearly")


def _numerar(db: Session, entidad: str, org_id: Optional[str], *, defectos: dict, maximo, existe,
             year_separator: str = "") -> str:
    """LA numeración común (D-05, 30-11-2026). Todas las demás son envoltorios.

    - Secuencia por (empresa, entidad) en `numbering_sequences`, bloqueada hasta el
      commit (`FOR UPDATE` en PostgreSQL): dos altas a la vez no sacan el mismo número.
    - Se crea con la configuración heredada (secuencia antigua sin empresa) o los
      `defectos`; si ya existe, manda la configurada por la empresa (prefijo,
      separador, relleno, sufijo, año y reinicio anual).
    - Al crearse arranca en el MAYOR número ya usado de esa entidad en la empresa
      (`maximo(prefijo_completo)`; con año en el código no, lo resuelve el salto).
    - Salta cualquier código ya ocupado (`existe(codigo)`): filas a mano, semillas,
      importaciones o códigos de antes de existir la secuencia.
    """
    current_year = _current_year(db, org_id)
    sequence = _lock_sequence(db, entidad, org_id)
    if not sequence:
        base = _heredada(db, entidad, org_id)
        campos = {k: getattr(base, k) for k in _CAMPOS_DE_SERIE} if base else dict(defectos)
        inicial = int(base.current_value or 0) if base else 0
        if not campos.get("include_year"):
            prefijo_completo = f"{campos.get('prefix') or ''}{campos.get('separator') or ''}" if campos.get("prefix") else ""
            inicial = max(inicial, int(maximo(prefijo_completo) or 0))
        try:
            with db.begin_nested():
                db.add(NumberingSequence(
                    organization_id=org_id, entity=entidad, current_value=inicial,
                    last_reset_year=(base.last_reset_year if base else
                                     (current_year if campos.get("reset_yearly") else None)),
                    **campos,
                ))
                db.flush()
        # Otra transaccion la ha creado a la vez: se usa la suya.
        except IntegrityError:  # motivo: zona o carrera de creacion: se usa UTC / la secuencia de la otra transaccion
            pass
        sequence = _lock_sequence(db, entidad, org_id)

    if not sequence:
        raise RuntimeError(f"No se pudo inicializar la secuencia '{entidad}'")

    if sequence.reset_yearly and sequence.last_reset_year != current_year:
        sequence.current_value = 0
        sequence.last_reset_year = current_year

    sequence.current_value = int(sequence.current_value or 0) + 1
    code = _render_sequence(sequence, sequence.current_value, current_year, year_separator=year_separator)
    while existe(code):
        sequence.current_value += 1
        code = _render_sequence(sequence, sequence.current_value, current_year, year_separator=year_separator)
    sequence.example = code
    db.flush()
    return code


def next_numbered_code(
    db: Session,
    entity: str,
    *,
    prefix: str,
    padding: int,
    suffix: str = "",
    separator: str = "-",
    include_year: bool = False,
    reset_yearly: bool = False,
    year_separator: str = "",
    org_id: Optional[str] = None,
) -> str:
    """El siguiente código de `entity` en la empresa de la sesión (envoltorio de `_numerar`).

    El máximo y los códigos ocupados se buscan en la tabla de `CODIGO_DE_ENTIDAD`. `org_id`: la
    empresa de la secuencia cuando no es la de la sesión (30-11-2026: el portal numera los cambios
    `CR-` en la empresa del proyecto, con la misma secuencia que el resto)."""
    org_id = org_id if org_id is not None else _org(db)
    return _numerar(
        db, entity, org_id,
        defectos={"prefix": prefix, "suffix": suffix, "separator": separator, "include_year": include_year,
                  "padding": padding, "reset_yearly": reset_yearly},
        maximo=lambda prefijo_completo: _maximo_usado(db, entity, org_id, prefijo_completo),
        existe=lambda codigo: _codigo_usado(db, entity, org_id, codigo),
        year_separator=year_separator,
    )


# ── Numeración segura con semilla (auditoría 22-11-2026, «numeraciones con carrera») ──
#
# ≥7 sitios numeraban con `max(code)+1` (texto: FR-999 > FR-1000) o `count()+1`:
# dos altas a la vez sacaban el mismo número. `siguiente_codigo` usa la misma
# fila bloqueada de `numbering_sequences` que `next_numbered_code`, y al crear
# la secuencia arranca en el MAYOR número ya usado (`maximo_existente`), para no
# repetir códigos de antes de existir la secuencia.

def maximo_numerico(codigos) -> int:
    """El mayor número final de una lista de códigos («FR-0999», «FR-1000» → 1000)."""
    mayor = 0
    for c in codigos:
        m = re.search(r"(\d+)$", str(c or ""))
        if m:
            mayor = max(mayor, int(m.group(1)))
    return mayor


def siguiente_codigo(db: Session, entidad: str, *, prefijo: str, relleno: int,
                     maximo_existente=None, org_id: Optional[str] = None, existe=None) -> str:
    """`{prefijo}{n:0relleno}` por la numeración común (`_numerar`).

    `maximo_existente()` (opcional) solo se llama al crear la secuencia; si no se
    da, el de la tabla de `CODIGO_DE_ENTIDAD`. `org_id`: la empresa de la
    secuencia (por defecto, la de la sesión). `existe(codigo)` (opcional): si no
    se da, se mira en la tabla de `CODIGO_DE_ENTIDAD` (la entidad hasta el primer
    «:»). Un código ocupado se salta en vez de chocar con el único.
    """
    org = org_id if org_id is not None else _org(db)
    clave = entidad.split(":", 1)[0]

    def _maximo(_prefijo_completo: str) -> int:
        if maximo_existente is not None:
            return int(maximo_existente() or 0)
        return _maximo_usado(db, clave, org, prefijo)

    return _numerar(
        db, entidad, org,
        defectos={"prefix": prefijo, "suffix": "", "separator": "", "include_year": False,
                  "padding": relleno, "reset_yearly": False},
        maximo=_maximo,
        existe=existe or (lambda codigo: _codigo_usado(db, clave, org, codigo)),
    )
