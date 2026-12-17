"""
revenue_service.py — ASC 606 / IFRS 15 Revenue Recognition service.

4 recognition methods:
  over_time     — T&M: recognized proportional to approved timesheet hours/cost
  milestone     — Fixed-price: recognized when milestone is marked completed
  consumption   — Hourly bag: same as over_time but capped at bag size
  straight_line — Retainer: 1/N allocation per calendar month

Design invariants:
  - RevenueEntry records are never deleted (immutable accounting log)
  - Corrections create a new entry of type 'reversal' + a corrected entry
  - RevenuePeriodClose locks entries for a month; new entries blocked for closed periods
  - TenantSession auto-filters by organization_id for API-path queries
  - Celery tasks use SessionLocal() directly — iterate all active contracts
"""
from __future__ import annotations

import logging
import uuid
from datetime import date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.revenue import (
    ASCMethod, EntryType, RevenueContract, RevenueEntry,
    RevenueObligation, RevenuePeriodClose,
)
from app.models.financial import ProjectMilestone
from app.models.project import Project
from app.core import timeutil
from app.services.textos_de_salida import texto_para as _texto_para_plano
from app.services.textos_guardados import por_clave_json, pintar_campo


class _TextoPorClave(str):
    """Texto del asiento que recuerda su clave y datos (migración 200: `description_key`/`_params`)."""
    clave: str
    params: dict


def texto_para(db, clave, **params):
    t = _TextoPorClave(_texto_para_plano(db, clave, **params))
    t.clave = clave
    t.params = {k: v for k, v in params.items() if k not in ("user_id", "org_id", "preferido")}
    return t
from app.core.paginacion import Pagina, Paginacion, paginar
from app.core.codigos_de_error import error

# Un dato que falta —un proyecto sin tarifa— no puede ser silencio: quien opera
# el cierre mensual tiene que poder ver qué contratos no se han podido reconocer.
_logger = logging.getLogger("contecflow.revenue")


# ── Contract CRUD ──────────────────────────────────────────────────────────────

def list_contracts(db: Session, project_id: Optional[str] = None):
    q = db.query(RevenueContract)
    if project_id:
        q = q.filter(RevenueContract.project_id == project_id)
    return q.order_by(RevenueContract.created_at.desc()).all()


def get_contract(db: Session, contract_id: str) -> RevenueContract:
    c = db.query(RevenueContract).filter(RevenueContract.id == contract_id).first()
    if not c:
        raise error(404, "no_encontrado", detail="Contrato de reconocimiento no encontrado", que="contrato_de_reconocimiento")
    return c


def create_contract(db: Session, organization_id: str, data: dict) -> RevenueContract:
    from app.core.asignacion import campos_asignables
    # Auditoria 2026-11: el cuerpo crudo iba con **data (id, organization_id...).
    c = RevenueContract(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        **campos_asignables(RevenueContract, data),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _aplicar_y_auditar(db: Session, usuario, tabla: str, fila, cambios: dict) -> None:
    """Asigna lo que cambia de verdad y deja el antes y el después en la auditoría."""
    from app.services.audit import audit_log
    antes = {k: getattr(fila, k) for k, v in cambios.items() if getattr(fila, k) != v}
    for k in antes:
        setattr(fila, k, cambios[k])
    if antes:
        audit_log(db, usuario, "UPDATE", tabla, fila.id, fila.name, old_values={k: str(v) for k, v in antes.items()},
                  new_values={k: str(cambios[k]) for k in antes})


def update_contract(db: Session, contract_id: str, data: dict, usuario=None) -> RevenueContract:
    c = get_contract(db, contract_id)
    allowed = {
        "name", "contract_value", "currency", "method",
        "start_date", "end_date", "duration_months", "is_active", "notes",
    }
    obligatorios = {"name", "contract_value", "currency", "method", "is_active"}
    _aplicar_y_auditar(db, usuario, "rev_contracts", c,
                       {k: v for k, v in data.items() if k in allowed and (v is not None or k not in obligatorios)})
    db.commit()
    return c


def delete_contract(db: Session, contract_id: str) -> None:
    c = get_contract(db, contract_id)
    has_entries = db.query(RevenueEntry).filter(RevenueEntry.rev_contract_id == contract_id).first()
    if has_entries:
        raise error(400, "contrato_con_asientos")
    db.delete(c)
    db.commit()


# ── Obligation CRUD ────────────────────────────────────────────────────────────

def list_obligations(db: Session, contract_id: str):
    return (
        db.query(RevenueObligation)
        .filter(RevenueObligation.contract_id == contract_id)
        .order_by(RevenueObligation.created_at)
        .all()
    )


#: Campos de una obligacion que vienen del cliente (alta y edicion).
_CAMPOS_DE_OBLIGACION = frozenset({
    "name", "allocated_pct", "allocated_amount", "is_satisfied", "satisfied_date",
    "milestone_id", "method", "standalone_price", "notes",
})


def _datos_de_obligacion(data: dict) -> dict:
    """Los campos editables de `data`, con el metodo validado.

    Auditoria 2026-11: el alta hacia `RevenueObligation(**data)` con el cuerpo
    crudo; cualquier clave que no fuera columna (`method`, `standalone_price` y
    `notes` los mandaba la pantalla) era un 500, y `organization_id` o `id`
    llegaban hasta el constructor.
    """
    from app.core.asignacion import campos_asignables

    datos = campos_asignables(RevenueObligation, data, protegidos={"contract_id"})
    datos = {k: v for k, v in datos.items() if k in _CAMPOS_DE_OBLIGACION}
    metodo = datos.get("method")
    if metodo == "":
        datos["method"] = None
    elif metodo is not None and metodo not in {m.value for m in ASCMethod}:
        raise error(422, "valor_no_valido", detail=f"Metodo de reconocimiento desconocido: {metodo}", valor=metodo)
    precio = datos.get("standalone_price")
    if precio is not None:
        try:
            precio = datos["standalone_price"] = float(precio)
        except (TypeError, ValueError):
            raise error(422, "precio_independiente_no_numerico")
    if precio is not None and precio < 0:
        raise error(422, "precio_independiente_negativo")
    return datos


def create_obligation(db: Session, contract_id: str, data: dict) -> RevenueObligation:
    c = get_contract(db, contract_id)
    datos = _datos_de_obligacion(data)
    if not datos.get("name"):
        raise error(422, "nombre_obligatorio", detail="La obligacion necesita un nombre")
    ob = RevenueObligation(
        id=str(uuid.uuid4()),
        organization_id=c.organization_id,
        contract_id=contract_id,
        **datos,
    )
    db.add(ob)
    db.commit()
    db.refresh(ob)
    return ob


def update_obligation(db: Session, obligation_id: str, data: dict, usuario=None) -> RevenueObligation:
    ob = db.query(RevenueObligation).filter(RevenueObligation.id == obligation_id).first()
    if not ob:
        raise error(404, "no_encontrado", detail="Obligación no encontrada", que="obligacion")
    cambios = _datos_de_obligacion(data)
    # Marcarla como cumplida sin decir cuándo es «hoy»; desmarcarla quita la fecha.
    if "is_satisfied" in cambios and "satisfied_date" not in cambios:
        cambios["satisfied_date"] = (ob.satisfied_date or timeutil.today()) if cambios["is_satisfied"] else None
    _aplicar_y_auditar(db, usuario, "rev_obligations", ob, cambios)
    db.commit()
    return ob


def delete_obligation(db: Session, obligation_id: str) -> None:
    ob = db.query(RevenueObligation).filter(RevenueObligation.id == obligation_id).first()
    if not ob:
        raise error(404, "no_encontrado", detail="Obligación no encontrada", que="obligacion")
    db.delete(ob)
    db.commit()


# ── Period Close ───────────────────────────────────────────────────────────────

def list_period_closes(db: Session):
    return (
        db.query(RevenuePeriodClose)
        .order_by(RevenuePeriodClose.period_year.desc(), RevenuePeriodClose.period_month.desc())
        .all()
    )


def is_period_closed(db: Session, year: int, month: int, organization_id: Optional[str] = None) -> bool:
    q = db.query(RevenuePeriodClose).filter(
        RevenuePeriodClose.period_year == year,
        RevenuePeriodClose.period_month == month,
    )
    if organization_id:
        q = q.filter(RevenuePeriodClose.organization_id == organization_id)
    return q.first() is not None


def close_period(db: Session, organization_id: str, year: int, month: int, user_id: str, notes: Optional[str] = None) -> RevenuePeriodClose:
    if is_period_closed(db, year, month, organization_id):
        raise error(400, "periodo_ya_cerrado", anio=year, mes=month)
    pc = RevenuePeriodClose(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        period_year=year,
        period_month=month,
        closed_by=user_id,
        notes=notes,
    )
    db.add(pc)
    _auditar_periodo(db, "CLOSE", organization_id, year, month, user_id, notes)
    db.commit()
    db.refresh(pc)
    return pc


def _auditar_periodo(db: Session, accion: str, organization_id, year: int, month: int,
                     user_id: Optional[str], notes: Optional[str] = None) -> None:
    """Auditoria 2026-11-22 (A-RZ8): cerrar y reabrir un periodo contable no
    dejaba rastro; reabrir permite reconocer o revertir ingresos ya cerrados."""
    from app.models.user import User
    from app.services.audit import audit_log
    usuario = db.get(User, user_id) if user_id else None
    audit_log(db, usuario, accion, "revenue_periods", f"{year}-{month:02d}", f"{year}-{month:02d}",
              new_values={"organization_id": organization_id, "year": year, "month": month, "notes": notes})


def reopen_period(db: Session, organization_id: str, year: int, month: int,
                  user_id: Optional[str] = None) -> None:
    pc = (
        db.query(RevenuePeriodClose)
        .filter(
            RevenuePeriodClose.organization_id == organization_id,
            RevenuePeriodClose.period_year == year,
            RevenuePeriodClose.period_month == month,
        )
        .first()
    )
    if not pc:
        raise error(404, "periodo_no_cerrado")
    db.delete(pc)
    _auditar_periodo(db, "REOPEN", organization_id, year, month, user_id)
    db.commit()


# ── Entry helpers ──────────────────────────────────────────────────────────────

def list_entries(
    db: Session,
    contract_id: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    pagina: Optional[Paginacion] = None,
) -> Pagina:
    q = db.query(RevenueEntry)
    if contract_id:
        q = q.filter(RevenueEntry.rev_contract_id == contract_id)
    if year:
        q = q.filter(RevenueEntry.period_year == year)
    if month:
        q = q.filter(RevenueEntry.period_month == month)
    return paginar(q.order_by(RevenueEntry.created_at.desc(), RevenueEntry.id), pagina, "revenue.entries")


def _create_entry(
    db: Session,
    contract: RevenueContract,
    entry_type: EntryType,
    amount: float,
    year: int,
    month: int,
    user_id: Optional[str] = None,
    milestone_id: Optional[str] = None,
    description: Optional[str] = None,
    reverses_entry_id: Optional[str] = None,
) -> RevenueEntry:
    d_clave, d_params = (por_clave_json(description.clave, **description.params)
                         if isinstance(description, _TextoPorClave) else (None, None))
    entry = RevenueEntry(
        description_key=d_clave, description_params=d_params,
        id=str(uuid.uuid4()),
        organization_id=contract.organization_id,
        rev_contract_id=contract.id,
        entry_type=entry_type,
        amount=amount,
        currency=contract.currency,
        period_year=year,
        period_month=month,
        milestone_id=milestone_id,
        description=description,
        reverses_entry_id=reverses_entry_id,
        created_by=user_id,
    )
    db.add(entry)
    return entry


def reverse_entry(db: Session, entry_id: str, user_id: str) -> RevenueEntry:
    orig = db.query(RevenueEntry).filter(RevenueEntry.id == entry_id).first()
    if not orig:
        raise error(404, "no_encontrado", detail="Entrada no encontrada", que="entrada")
    if orig.entry_type == EntryType.reversal:
        raise error(400, "asiento_reversion_no_revertible", detail="No se puede revertir una entrada de tipo 'reversal'")
    # Auditoria 2026-11: una entrada ya revertida se podia revertir otra vez, y cada
    # reversion restaba de nuevo el importe.
    if db.query(RevenueEntry.id).filter(RevenueEntry.reverses_entry_id == entry_id).first():
        raise error(400, "asiento_ya_revertido")
    contract = get_contract(db, orig.rev_contract_id)
    if is_period_closed(db, orig.period_year, orig.period_month, contract.organization_id):
        raise error(400, "asiento_periodo_cerrado")
    rev = _create_entry(
        db, contract,
        entry_type=EntryType.reversal,
        amount=-orig.amount,
        year=orig.period_year,
        month=orig.period_month,
        user_id=user_id,
        milestone_id=orig.milestone_id,
        description=texto_para(db, "ingresos.reversal", user_id=user_id, org_id=contract.organization_id,
                               entrada=f"{orig.period_month:02d}/{orig.period_year}"),
        reverses_entry_id=entry_id,
    )
    db.commit()
    return rev


# ── Recognition: milestone trigger ────────────────────────────────────────────

def _reconocer_hito_sin_obligaciones(db: Session, contract, milestone, milestone_id: str, queda: float,
                                     year: int, month: int, user_id: Optional[str]) -> None:
    """Sin obligación ligada al hito: el % de facturación del hito sobre el valor del contrato
    (con tope en lo que queda por reconocer)."""
    amount = (
        (milestone.billing_pct or 0) / 100 * contract.contract_value
        if milestone.billing_pct
        else 0.0
    )
    amount = round(min(amount, queda), 2)
    if amount > 0:
        _create_entry(
            db, contract, EntryType.recognized, amount,
            year, month, user_id, milestone_id,
            texto_para(db, "ingresos.hito", user_id=user_id, org_id=contract.organization_id,
                       nombre=milestone.name),
        )


def _reconocer_obligaciones(db: Session, contract, obligations: list, milestone_id: str, queda: float,
                            year: int, month: int, user_id: Optional[str], today) -> None:
    """Cada obligación del hito: su importe (o su % del contrato) con tope en lo que queda,
    y se marca satisfecha."""
    for ob in obligations:
        amount = ob.allocated_amount or (ob.allocated_pct / 100 * contract.contract_value)
        amount = round(min(amount, queda), 2)
        queda = round(queda - max(amount, 0.0), 2)
        if amount > 0:
            _create_entry(
                db, contract, EntryType.recognized, amount,
                year, month, user_id, milestone_id,
                texto_para(db, "ingresos.obligacion", user_id=user_id, org_id=contract.organization_id,
                           nombre=ob.name),
            )
        ob.is_satisfied = True
        ob.satisfied_date = today


def recognize_on_milestone(db: Session, milestone_id: str, user_id: Optional[str] = None) -> None:
    """
    Called from milestone_service.complete_milestone() after commit.
    Finds any active RevenueContract linked to the milestone's project that
    uses method=milestone, and creates a recognized entry for each matching
    RevenueObligation.
    """
    milestone = db.query(ProjectMilestone).filter(ProjectMilestone.id == milestone_id).first()
    if not milestone:
        return

    today = timeutil.today()
    year, month = today.year, today.month

    contracts = (
        db.query(RevenueContract)
        .filter(
            RevenueContract.project_id == milestone.project_id,
            RevenueContract.method == ASCMethod.milestone,
            RevenueContract.is_active == True,
        )
        .all()
    )

    for contract in contracts:
        if is_period_closed(db, year, month, contract.organization_id):
            continue
        # Auditoria 2026-11-22 (A-RZ8): completar el mismo hito dos veces (o
        # reabrirlo y completarlo) reconocia otra vez su importe, sin tope.
        # Ahora una sola vez por hito y contrato (salvo que se revirtiera) y
        # nunca por encima de lo que queda del contrato.
        if _hito_ya_reconocido(db, contract, milestone_id):
            continue
        queda = _pendiente_de_reconocer(db, contract)

        obligations = (
            db.query(RevenueObligation)
            .filter(
                RevenueObligation.contract_id == contract.id,
                RevenueObligation.milestone_id == milestone_id,
                RevenueObligation.is_satisfied == False,
            )
            .all()
        )

        if not obligations:
            # No obligation mapped — recognize the full contract value / milestone pct
            _reconocer_hito_sin_obligaciones(db, contract, milestone, milestone_id, queda, year, month, user_id)
        else:
            _reconocer_obligaciones(db, contract, obligations, milestone_id, queda, year, month, user_id, today)

    if contracts:
        try:
            db.commit()
        except Exception:
            _logger.warning("recognize_on_milestone: excepcion ignorada", exc_info=True)
            db.rollback()


def _reconocido_neto(db: Session, contract: RevenueContract) -> float:
    """Lo reconocido del contrato, neto de reversiones."""
    return float(
        db.query(func.sum(RevenueEntry.amount)).filter(
            RevenueEntry.rev_contract_id == contract.id,
            RevenueEntry.entry_type.in_([EntryType.recognized, EntryType.reversal]),
        ).scalar() or 0.0)


def _pendiente_de_reconocer(db: Session, contract: RevenueContract) -> float:
    return max(float(contract.contract_value or 0.0) - _reconocido_neto(db, contract), 0.0)


def _hito_ya_reconocido(db: Session, contract: RevenueContract, milestone_id: str) -> bool:
    """¿Hay un asiento de ese hito en ese contrato que no se haya revertido?"""
    revertidos = db.query(RevenueEntry.reverses_entry_id).filter(
        RevenueEntry.reverses_entry_id.isnot(None)).scalar_subquery()
    return db.query(RevenueEntry.id).filter(
        RevenueEntry.rev_contract_id == contract.id,
        RevenueEntry.milestone_id == milestone_id,
        RevenueEntry.entry_type == EntryType.recognized,
        ~RevenueEntry.id.in_(revertidos),
    ).first() is not None


# ── Recognition: over_time / consumption ──────────────────────────────────────

def _ya_reconocido(db: Session, contract: RevenueContract, year: int, month: int) -> bool:
    """¿Existe ya asiento de reconocimiento para este contrato y este periodo?

    Auditoría 2026-08. Extraído de `_recognize_straight_line`, que era la única
    de las dos vías de reconocimiento que lo comprobaba. Compartirlo evita que la
    próxima vía que se añada vuelva a olvidarlo, que es lo que pasó con
    `_recognize_over_time`.

    Esta guarda NO basta por sí sola contra concurrencia —dos transacciones
    pueden leer «no hay» y ambas insertar—, por eso la tabla lleva además una
    restricción única sobre (contrato, año, mes, tipo). Ver la revisión 091.
    """
    return (
        db.query(RevenueEntry.id)
        .filter(
            RevenueEntry.rev_contract_id == contract.id,
            RevenueEntry.period_year == year,
            RevenueEntry.period_month == month,
            RevenueEntry.entry_type == EntryType.recognized,
        )
        .first()
        is not None
    )


def _recognize_over_time(db: Session, contract: RevenueContract, year: int, month: int, user_id: Optional[str]) -> float:
    """T&M / consumo: horas imputadas APROBADAS del periodo × tarifa del proyecto.

    Auditoría 2026-08. Esta función tenía tres defectos, y el primero la dejaba
    inservible por completo:

    1. Leía la tarifa con
       `getattr(proj, "hourly_rate", None) or getattr(proj, "daily_rate", None) or 0.0`
       y **ninguno de esos dos campos existe** en `Project` — el real es
       `billing_rate`. Como los dos `getattr` llevaban valor por defecto, no
       lanzaba: `avg_rate` valía siempre 0.0, `recognized` siempre 0.0 y el
       `if recognized > 0` nunca entraba. El reconocimiento ASC 606 de T&M y
       consumo llevaba reconociendo **cero euros, siempre**, sin un solo error en
       los registros. Comprobado ejecutándolo: el lote creaba 0 asientos.
       Ahora se accede al atributo directamente, sin `getattr` con defecto, para
       que un renombrado futuro lance en vez de devolver silencio.

    2. No comprobaba si ya existía asiento para (contrato, periodo), así que una
       segunda pasada del lote reconocía otra vez los mismos ingresos hasta
       agotar el valor del contrato. Su hermana `_recognize_straight_line`, 40
       líneas más abajo, sí lo hacía: era un olvido, no una decisión.

    3. Su propia documentación decía «approved imputation hours» y la consulta no
       filtraba `is_approved`. Reconocer ingresos sobre horas todavía sin aprobar
       es precisamente lo que un auditor de ASC 606 / IFRS 15 marca.

    Sobre la tarifa: se usa `billing_rate` del proyecto, que es la pactada con el
    cliente y la fuente que ya usan el resto de módulos (`dashboard_service`,
    `bi_intelligence_service`, `cab_service`). Con tablas de tarifas en la
    empresa, la de cada hora sale de `rate_card_service.tarifa_de_facturacion`
    (revisión 2026-11). Si no hay tarifa no se reconoce nada y se AVISA:
    antes ese caso era indistinguible del «no hay horas».
    """
    from calendar import monthrange

    from app.models.imputation import Imputation

    # Auditoria 2026-11-22 (A-RZ8): reconocimiento ACUMULADO. Antes se miraban
    # solo las horas del mes y, como cada mes se reconoce una vez, las horas
    # aprobadas despues del lote de su mes (o las de un periodo revertido) no
    # se reconocian nunca. Ahora: lo devengado hasta el fin del periodo (todas
    # las horas aprobadas con fecha <= fin de mes) menos lo ya reconocido neto;
    # la diferencia va al periodo que se cierra (ajuste de recuperacion).
    fin_del_periodo = date(year, month, monthrange(year, month)[1])

    # Sólo horas aprobadas: es lo que dice el contrato de esta función y lo que
    # exige la norma. `is_approved` puede ser NULL en filas antiguas, así que se
    # compara explícitamente con True.
    total_hours = (
        db.query(func.sum(Imputation.hours))
        .filter(
            Imputation.project_id == contract.project_id,
            Imputation.is_approved.is_(True),
            Imputation.date <= fin_del_periodo,
        )
        .scalar()
        or 0.0
    )

    if total_hours <= 0:
        return 0.0

    # Idempotencia: mismo criterio que `_recognize_straight_line`. Sin esto, un
    # reintento de Celery o un disparo manual duplicaban los ingresos del mes.
    if _ya_reconocido(db, contract, year, month):
        return 0.0

    proj = db.query(Project).filter(Project.id == contract.project_id).first()
    if proj is None:
        _logger.warning(
            "Contrato %s apunta a un proyecto inexistente (%s): no se reconoce nada",
            contract.id, contract.project_id,
        )
        return 0.0

    # Acceso directo, sin `getattr(..., None)`: si el campo se renombra, que
    # falle en voz alta. Ése fue exactamente el defecto que ocultó este fallo.
    # Revisión 2026-11: con tablas de tarifas, cada hora a la tarifa con la que se factura
    # (perfil, excepción de proyecto o cliente, vigencia y escalado); si no, la del proyecto.
    from app.services.profitability_service import _hay_tarifas
    if _hay_tarifas(db, proj):
        from app.services.rate_card_service import tarifa_de_facturacion
        cache: dict = {}
        imps = db.query(Imputation).filter(
            Imputation.project_id == contract.project_id, Imputation.is_approved.is_(True),
            Imputation.date <= fin_del_periodo).all()
        por_tarifa = sum(i.hours * tarifa_de_facturacion(db, i.user, proj, i.date, cache) for i in imps if i.user)
        avg_rate = round(por_tarifa / total_hours, 2) if por_tarifa else float(proj.billing_rate or 0.0)
    else:
        avg_rate = float(proj.billing_rate or 0.0)
    if avg_rate <= 0:
        # Antes esto era silencio absoluto. Es un dato que falta, no un cero
        # legítimo, y quien opera el cierre necesita saberlo.
        _logger.warning(
            "Proyecto %s sin billing_rate: %.1f h del contrato %s no se pueden "
            "reconocer en %d-%02d",
            proj.id, total_hours, contract.id, year, month,
        )
        return 0.0

    devengado = round(total_hours * avg_rate, 2)

    # Lo pendiente: devengado hasta el periodo menos lo ya reconocido neto (de
    # los asientos del lote; los de hitos son de otra via), con tope en el
    # valor del contrato que queda.
    already_recognized = float(
        db.query(func.sum(RevenueEntry.amount))
        .filter(
            RevenueEntry.rev_contract_id == contract.id,
            RevenueEntry.entry_type.in_([EntryType.recognized, EntryType.reversal]),
            RevenueEntry.milestone_id.is_(None),
        )
        .scalar()
        or 0.0
    )
    recognized = round(min(devengado - already_recognized, _pendiente_de_reconocer(db, contract)), 2)

    if recognized > 0:
        _create_entry(
            db, contract, EntryType.recognized, recognized, year, month, user_id,
            description=texto_para(db, "ingresos.tm", user_id=user_id, org_id=contract.organization_id,
                                    periodo=f"{year}-{month:02d}", horas=f"{total_hours:.1f}", tarifa=avg_rate),
        )
        return recognized
    return 0.0


def _recognize_straight_line(db: Session, contract: RevenueContract, year: int, month: int, user_id: Optional[str]) -> float:
    """
    Retainer: 1/N per month. N = duration_months or derived from start/end.
    """
    n = contract.duration_months
    if not n and contract.start_date and contract.end_date:
        delta = (contract.end_date.year - contract.start_date.year) * 12 + (contract.end_date.month - contract.start_date.month) + 1
        n = max(delta, 1)
    if not n or n <= 0:
        return 0.0

    # Check if this period is within the contract dates
    period_date = date(year, month, 1)
    if contract.start_date and period_date < date(contract.start_date.year, contract.start_date.month, 1):
        return 0.0
    if contract.end_date and period_date > date(contract.end_date.year, contract.end_date.month, 1):
        return 0.0

    # Evitar doble reconocimiento del mismo periodo. Extraído a `_ya_reconocido`
    # para que las dos vías de reconocimiento compartan el criterio: estaba sólo
    # aquí y `_recognize_over_time` se lo había dejado.
    if _ya_reconocido(db, contract, year, month):
        return 0.0

    # Auditoria 2026-11-22 (A-RZ8): acumulado. Lo que corresponde hasta este
    # periodo (meses transcurridos / N del contrato) menos lo ya reconocido
    # neto: un mes que no se reconocio (o que se revirtio) se recupera aqui, y
    # el ultimo mes absorbe los centimos del redondeo.
    transcurridos = n
    if contract.start_date:
        transcurridos = (year - contract.start_date.year) * 12 + (month - contract.start_date.month) + 1
    transcurridos = max(1, min(transcurridos, n))
    objetivo = round(float(contract.contract_value or 0.0) * transcurridos / n, 2)
    amount = round(min(objetivo - _reconocido_neto(db, contract), _pendiente_de_reconocer(db, contract)), 2)
    if amount <= 0:
        return 0.0
    _create_entry(
        db, contract, EntryType.recognized, amount, year, month, user_id,
        description=texto_para(db, "ingresos.retainer", user_id=user_id, org_id=contract.organization_id,
                               periodo=f"{year}-{month:02d}", transcurridos=transcurridos, n=n),
    )
    return amount


# ── Monthly batch recognition (Celery) ────────────────────────────────────────

def run_monthly_recognition(
    db: Session,
    year: int,
    month: int,
    user_id: Optional[str] = None,
    organization_id: Optional[str] = None,
) -> dict:
    """Reconoce el periodo indicado para los contratos activos.

    Los contratos por HITOS se excluyen: se reconocen al completarse el hito.

    `organization_id` acota el lote a una organización (auditoría 2026-08). Hace
    falta porque el cierre ya no se dispara una vez para todo el mundo: el mes de
    cada organización empieza en SU zona horaria, así que la tarea recorre las
    organizaciones y llama aquí una vez por cada una. Sin este filtro, cada
    llamada recorrería los contratos de todas las demás — N veces el trabajo, y
    reconociendo el periodo de una organización con el calendario de otra.

    Sin `organization_id` mantiene el comportamiento anterior (todas), que es lo
    que usan el endpoint de recálculo manual y los tests.
    """
    q = db.query(RevenueContract).filter(
        RevenueContract.is_active == True,
        RevenueContract.method != ASCMethod.milestone,
    )
    if organization_id is not None:
        q = q.filter(RevenueContract.organization_id == organization_id)
    contracts = q.all()

    totals = {"over_time": 0.0, "consumption": 0.0, "straight_line": 0.0, "skipped": 0}

    for contract in contracts:
        if is_period_closed(db, year, month, contract.organization_id):
            totals["skipped"] += 1
            continue
        if contract.method in (ASCMethod.over_time, ASCMethod.consumption):
            amt = _recognize_over_time(db, contract, year, month, user_id)
            key = "over_time" if contract.method == ASCMethod.over_time else "consumption"
            totals[key] = round(totals[key] + amt, 2)
        elif contract.method == ASCMethod.straight_line:
            amt = _recognize_straight_line(db, contract, year, month, user_id)
            totals["straight_line"] = round(totals["straight_line"] + amt, 2)
        elif contract.method in (ASCMethod.percentage_complete, ASCMethod.completed_contract):
            amt = _recognize_por_avance(db, contract, year, month, user_id)
            clave = contract.method.value
            totals[clave] = round(totals.get(clave, 0.0) + amt, 2)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"period": f"{year}-{month:02d}", "recognized": totals}


def _recognize_por_avance(db: Session, contract: RevenueContract, year: int, month: int,
                          user_id: Optional[str]) -> float:
    """`percentage_complete` y `completed_contract` (revisión 2026-11, del motor antiguo).

    - Por avance: lo reconocido hasta el mes es contrato × tareas hechas / tareas
      (sin contar las canceladas); se apunta la diferencia con lo ya reconocido.
    - Contrato completado: todo lo que falta, el mes en que el proyecto se cierra
      (`end_date_real`, estado completed o closed); antes, nada.
    Idempotente por mes, como las demás vías.
    """
    from calendar import monthrange

    from app.models.task import Task
    if _ya_reconocido(db, contract, year, month):
        return 0.0
    proj = db.query(Project).filter(Project.id == contract.project_id).first()
    if proj is None:
        return 0.0
    ya = (db.query(func.sum(RevenueEntry.amount)).filter(
        RevenueEntry.rev_contract_id == contract.id,
        RevenueEntry.entry_type.in_([EntryType.recognized, EntryType.reversal])).scalar() or 0.0)
    if contract.method == ASCMethod.completed_contract:
        fin = getattr(proj, "end_date_real", None)
        estado = str(getattr(proj.status, "value", proj.status))
        ultimo = date(year, month, monthrange(year, month)[1])
        if not fin or estado not in ("completed", "closed") or not (date(year, month, 1) <= fin <= ultimo):
            return 0.0
        importe, texto = (contract.contract_value - ya,
                          texto_para(db, "ingresos.contrato_completado", user_id=user_id, org_id=contract.organization_id))
    else:
        tareas = db.query(Task.status).filter(Task.project_id == proj.id).all()
        validas = [t for (t,) in tareas if str(getattr(t, "value", t)) != "cancelled"]
        if not validas:
            return 0.0
        hechas = sum(1 for t in validas if str(getattr(t, "value", t)) == "done")
        pct = hechas / len(validas)
        importe = contract.contract_value * pct - ya
        texto = texto_para(db, "ingresos.por_avance", user_id=user_id, org_id=contract.organization_id,
                           hechas=hechas, total=len(validas), pct=f"{pct * 100:.0f}")
    importe = round(max(importe, 0.0), 2)
    if importe > 0:
        _create_entry(db, contract, EntryType.recognized, importe, year, month, user_id, description=texto)
        db.flush()   # la sesión no hace autoflush: que la guarda de idempotencia lo vea ya
    return importe


# ── Dashboard ──────────────────────────────────────────────────────────────────

def get_asc606_dashboard(db: Session, year: int, months: int = 12) -> dict:
    """
    Returns by-month recognized/deferred totals and contract summary.
    """
    from sqlalchemy import case

    # Punto 41 (09-12-2026, caso 7 de RENDIMIENTO): un `GROUP BY` por mes en vez de una consulta por mes (12).
    filas = {
        r.mes: r for r in db.query(
            RevenueEntry.period_month.label("mes"),
            func.sum(case((RevenueEntry.entry_type == EntryType.recognized, RevenueEntry.amount), else_=0)).label("recognized"),
            func.sum(case((RevenueEntry.entry_type == EntryType.deferred, RevenueEntry.amount), else_=0)).label("deferred"),
            func.sum(case((RevenueEntry.entry_type == EntryType.unbilled, RevenueEntry.amount), else_=0)).label("unbilled"),
        )
        .filter(RevenueEntry.period_year == year, RevenueEntry.period_month.between(1, months))
        .group_by(RevenueEntry.period_month)
        .all()
    }
    monthly = []
    for m in range(1, months + 1):
        row = filas.get(m)
        monthly.append({
            "month": m,
            "year": year,
            "recognized": round((row.recognized if row else 0) or 0, 2),
            "deferred":   round((row.deferred if row else 0) or 0, 2),
            "unbilled":   round((row.unbilled if row else 0) or 0, 2),
        })

    totals = (
        db.query(
            func.sum(RevenueEntry.amount).label("total"),
            func.count(RevenueEntry.id).label("count"),
        )
        .filter(RevenueEntry.period_year == year)
        .first()
    )

    contracts = db.query(RevenueContract).filter(RevenueContract.is_active == True).all()

    return {
        "year": year,
        "total_recognized": round(totals.total or 0, 2),
        "entry_count": totals.count or 0,
        "by_month": monthly,
        "contracts": [_serialize_contract(c) for c in contracts],
    }


# ── Serializers ────────────────────────────────────────────────────────────────

def _serialize_contract(c: RevenueContract) -> dict:
    return {
        "id": c.id,
        "project_id": c.project_id,
        "client_id": c.client_id,
        "name": c.name,
        "contract_value": c.contract_value,
        "currency": c.currency,
        "method": c.method.value if c.method else None,
        "start_date": str(c.start_date) if c.start_date else None,
        "end_date": str(c.end_date) if c.end_date else None,
        "duration_months": c.duration_months,
        "is_active": c.is_active,
        "notes": c.notes,
        "created_at": str(c.created_at)[:19] if c.created_at else None,
    }


def _serialize_obligation(ob: RevenueObligation) -> dict:
    return {
        "id": ob.id,
        "contract_id": ob.contract_id,
        "milestone_id": ob.milestone_id,
        "name": ob.name,
        "allocated_pct": ob.allocated_pct,
        "allocated_amount": ob.allocated_amount,
        "is_satisfied": ob.is_satisfied,
        "satisfied_date": str(ob.satisfied_date) if ob.satisfied_date else None,
        "method": ob.method,
        "standalone_price": ob.standalone_price,
        "notes": ob.notes,
    }


def _serialize_entry(e: RevenueEntry) -> dict:
    return {
        "id": e.id,
        "rev_contract_id": e.rev_contract_id,
        "entry_type": e.entry_type.value if e.entry_type else None,
        "amount": e.amount,
        "currency": e.currency,
        "period_year": e.period_year,
        "period_month": e.period_month,
        "milestone_id": e.milestone_id,
        "description": pintar_campo(e, "description"),
        "reverses_entry_id": e.reverses_entry_id,
        "created_by": e.created_by,
        "created_at": str(e.created_at)[:19] if e.created_at else None,
    }


def serialize_entries(db: Session, entries: list) -> list[dict]:
    """Entradas del diario con lo que la tabla necesita ademas de la fila.

    Auditoria 2026-11: la tabla leia el nombre y el metodo del contrato y si la
    entrada estaba revertida, y nada de eso venia; una entrada revertida seguia
    ofreciendo «Revertir».
    """
    # Las reversiones son pocas: se leen todas en vez de un IN con cada id del listado.
    revertidas: set[str] = {
        fila[0] for fila in db.query(RevenueEntry.reverses_entry_id)
        .filter(RevenueEntry.reverses_entry_id.isnot(None)).all()
    } if entries else set()
    contratos = {
        c.id: c for c in db.query(RevenueContract)
        .filter(RevenueContract.id.in_({e.rev_contract_id for e in entries})).all()
    } if entries else {}
    salida = []
    for e in entries:
        fila = _serialize_entry(e)
        contrato = contratos.get(e.rev_contract_id)
        fila["contract_name"] = contrato.name if contrato else None
        fila["method"] = contrato.method.value if contrato and contrato.method else None
        fila["is_reversed"] = e.id in revertidas
        salida.append(fila)
    return salida


def serialize_period_closes(db: Session, cierres: list) -> list[dict]:
    """Los cierres con el nombre de quien los hizo."""
    from app.models.user import User
    ids = {pc.closed_by for pc in cierres if pc.closed_by}
    nombres = dict(db.query(User.id, User.full_name).filter(User.id.in_(ids)).all()) if ids else {}
    return [{**_serialize_period_close(pc), "closed_by_name": nombres.get(pc.closed_by)} for pc in cierres]


def _serialize_period_close(pc: RevenuePeriodClose) -> dict:
    return {
        "id": pc.id,
        "period_year": pc.period_year,
        "period_month": pc.period_month,
        "closed_by": pc.closed_by,
        "closed_at": str(pc.closed_at)[:19] if pc.closed_at else None,
        "notes": pc.notes,
    }
