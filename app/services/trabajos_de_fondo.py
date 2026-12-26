"""Lo que hacen las tareas programadas del worker, organizacion a organizacion.

Segunda auditoria 2026-11.

(#33) 36 de las 45 tareas de Celery abrian `worker_db_session()` sin contexto
de tenant: una sesion «no inicializada» lee TODAS las organizaciones y lo que
crea queda con `organization_id` NULL (que ninguna organizacion ve). Medido en
`compliance_check`: un unico informe con las metricas de todas las empresas,
guardado sin empresa. Y la IA llamada desde ahi (`auto_rca` de
`problem_auto_detect`) no aplicaba el tope de gasto ni el proveedor de nadie.

`en_cada_organizacion` corre un trabajo una vez por organizacion activa, cada
una con su sesion y su contexto publicado (`como_organizacion`): el filtro de
tenant acota las lecturas y el sellado pone la organizacion a lo que se crea.

(#37) Una tarea que fallaba devolvia `{"error": ...}`: Celery la marcaba
SUCCESS, sin reintento ni traza. Aqui un fallo se registra con su traza
(`exc_info`), no impide al resto de organizaciones y al final se relanza
(`FalloEnOrganizaciones`) para que la tarea quede en FAILURE.

Las sesiones se piden a `app.db.session.worker_db_session` en el momento de
usarlas (no se importa el nombre): las pruebas lo sustituyen ahi.
"""
from __future__ import annotations
from app.services import numbering as _numeracion  # prefijos por defecto (§6)

import logging
from typing import Any, Callable, Iterable, Optional

from sqlalchemy.orm import Session
import calendar
import uuid
from app.core import dinero
from app.core.timeutil import resolve_zone, today_in, using_zone, zone_for_client, zone_for_user
from app.db import session as _sesion
from app.db.session import sin_filtro_de_tenant
from app.models.billing_reports import Invoice, InvoiceLine, InvoiceStatus
from app.models.clients import Client
from app.models.imputation import Imputation
from app.models.mfa import Organization
from app.models.project import FACTURACION_RETAINER, Project, TERMINADOS
from app.models.service_desk import ITSMChangeRequest, Ticket
from app.models.user import User, UserRole, UserStatus
from app.services.bi_intelligence_service import ml_detect_anomalies_multivariate
from app.services.externos.ciclo import acceso_vigente, caducar_accesos
from app.services.horario import efectivo as hor, tramos as tr
from app.services.numbering import next_numbered_code
from app.services.proveedores.grc import avisos_diarios
from app.services.proveedores.medicion import medir_todo
from app.services.revenue_service import run_monthly_recognition
from app.services.service_desk.analytics_service import _snapshot_de_empresa
from app.services.service_desk.change_impact_service import ESTADOS_PENDIENTES_DE_CAB, score_and_persist
from app.services.service_desk.change_service import _maybe_auto_approve
from app.services.service_desk.incident_intelligence_service import detect_recurring_incidents
from app.services.service_desk.problem_service import create_problem_from_correlation
from app.services.settings_service.por_empresa import ajuste_de_empresa, iva_de_empresa, moneda_de_empresa
from app.services.textos_de_salida import texto_para
from datetime import date, timedelta
from sqlalchemy import func
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

Trabajo = Callable[[Session, str], Any]


class FalloEnOrganizaciones(RuntimeError):
    """Una o mas organizaciones fallaron; las demas si se procesaron."""

    def __init__(self, tarea: str, fallos: dict, resultados: dict):
        self.tarea, self.fallos, self.resultados = tarea, fallos, resultados
        super().__init__(f"{tarea}: fallo en {len(fallos)} organizacion(es): {fallos}")


class FalloParcial(RuntimeError):
    """Dentro de una organizacion fallaron elementos sueltos (lo demas quedo guardado)."""

    def __init__(self, que: str, errores: list, hecho: Any = None):
        self.errores, self.hecho = errores, hecho
        super().__init__(f"{que}: {len(errores)} error(es): {errores[:5]}")


def organizaciones_activas(db: Session) -> list[str]:

    with sin_filtro_de_tenant(db):
        return [o for (o,) in db.query(Organization.id)
                .filter(Organization.is_active.is_(True)).order_by(Organization.id)]


def en_cada_organizacion(tarea: str, trabajo: Trabajo, *,
                         organizaciones: Optional[Iterable[str]] = None) -> dict:
    """Corre `trabajo(db, org_id)` en cada organizacion, con su contexto publicado.

    Confirma tras cada organizacion. Si alguna falla se deshace solo lo suyo, se
    sigue con las demas y al final se lanza `FalloEnOrganizaciones`.

    16-12-2026: «hoy» (`timeutil.today()`) es el dia de CADA empresa. Sin zona
    publicada era el dia UTC: entre las 00:00 y la 01:00 en Madrid, o toda la
    tarde en Mexico, la tarea trabajaba con un dia distinto del que ve la empresa.
    """
    # import tardío: los tests sustituyen `zona_de_empresa`
    from app.services.settings_service.por_empresa import zona_de_empresa

    with _sesion.worker_db_session() as db:
        activas = organizaciones_activas(db)
    if organizaciones is None:
        organizaciones = activas
    else:
        # Revision multitenant 2026-11b: una lista explicita (las que tienen
        # Jira, p. ej.) no se saltaba el filtro de activas: una empresa
        # desactivada seguia sincronizando.
        organizaciones = [o for o in organizaciones if o in set(activas)]
    organizaciones = list(organizaciones)

    resultados: dict = {}
    fallos: dict = {}
    primera: Optional[BaseException] = None
    for org_id in organizaciones:
        # Auditoría 22-11-2026: `con_empresa` (el mecanismo explícito por
        # iteración; sin empresa no abre) en vez de `como_organizacion`.
        with _sesion.worker_db_session() as db, _sesion.con_empresa(db, org_id):
            try:
                with using_zone(resolve_zone(zona_de_empresa(db, org_id))):
                    resultados[org_id] = trabajo(db, org_id)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.error("%s: fallo en la organizacion %s", tarea, org_id, exc_info=True)
                fallos[org_id] = f"{type(exc).__name__}: {exc}"[:300]
                primera = primera or exc
    if fallos:
        # `__cause__` lleva la primera excepcion: su tipo y su traza.
        raise FalloEnOrganizaciones(tarea, fallos, resultados) from primera
    logger.info("%s: %d organizacion(es) procesadas", tarea, len(organizaciones))
    return {"organizaciones": len(organizaciones), "por_organizacion": resultados}


# ── Avisos a la hora de cada empresa (19-11-2026) ────────────────────────────
#
# Alertas (08:00), campaña de presupuestos (08:30) e imputaciones (18:00 L-V)
# corrían a una hora fija en la zona global del worker (`DEFAULT_TIMEZONE` del
# entorno) y de lunes a viernes: una empresa en Tokio recibía el aviso de las
# 18:00 a las 02:00, y una que trabaja de martes a sábado no lo recibía el
# sábado. Ahora la entrada de beat corre cada `TRAMO_DE_AVISOS_MINUTOS` y cada
# pasada procesa solo las empresas cuya hora local (su `DEFAULT_TIMEZONE`) cae
# en el tramo de su ajuste (`NOTIFICATIONS_*_TIME`, HH:MM). El de imputaciones
# corre todos los días a su hora y avisa solo a quien hoy trabaja según SU
# horario efectivo (jornada o turno, `PLANNING_WORKDAYS`, festivos de empresa y
# sede, ausencias): ver `imputaciones_pendientes_de_hoy`.

#: Cada cuánto corre la entrada de beat de estos avisos; la hora configurada se
#: redondea hacia abajo a este tramo (08:20 → la pasada de las 08:15).
TRAMO_DE_AVISOS_MINUTOS = 15


def tramo_de_hora(hhmm: str) -> int:
    """'08:30' → número de tramo del día (0..95). Error si no es HH:MM."""
    return tr.minutos(hhmm) // TRAMO_DE_AVISOS_MINUTOS


def organizaciones_a_su_hora(clave_hora: str, *, ahora=None) -> list[str]:
    """Empresas activas a las que ahora les toca el aviso de `clave_hora`.

    `ahora` (UTC, por defecto el instante actual) se pasa a la zona de cada
    empresa (`zona_de_empresa`); le toca si su tramo coincide con el de su
    ajuste `clave_hora`. Una empresa con zona u hora ilegibles se
    registra y se salta (no tumba el aviso de las demás).
    """

    # import tardío: los tests sustituyen `utcnow`
    from app.core.timeutil import utcnow
    # import tardío: los tests sustituyen `zona_de_empresa`
    from app.services.settings_service.por_empresa import ajuste_de_empresa, zona_de_empresa

    ahora = ahora or utcnow()
    salida = []
    with _sesion.worker_db_session() as db:
        for org_id in organizaciones_activas(db):
            with _sesion.con_empresa(db, org_id):
                try:
                    local = ahora.astimezone(ZoneInfo(zona_de_empresa(db, org_id)))
                    tramo = (local.hour * 60 + local.minute) // TRAMO_DE_AVISOS_MINUTOS
                    if tramo != tramo_de_hora(str(ajuste_de_empresa(db, clave_hora, org_id))):
                        continue
                except Exception:
                    logger.warning("%s: la empresa %s tiene zona u hora ilegibles; se salta",
                                   clave_hora, org_id, exc_info=True)
                    continue
            salida.append(org_id)
    return salida


# ── Cuerpos que vivian dentro de `app/worker.py` (#37) ───────────────────────


def imputaciones_pendientes_de_hoy(db: Session, org_id: str) -> dict:
    """Cuantos empleados no han imputado hoy (resultado de la tarea de Celery).

    Ronda 2 auditoria 2026-11-22: devolvia tambien sus correos, y el resultado
    de Celery se guarda en el backend de resultados (Redis) fuera de retencion
    y supresion. Ahora solo el numero; la lista: `personas_sin_imputar_hoy`.
    """
    return {"missing_today": len(personas_sin_imputar_hoy(db, org_id))}


def personas_sin_imputar_hoy(db: Session, org_id: str) -> list[str]:
    """Correos de los empleados de la organizacion que no han imputado su capacidad de hoy.

    «Hoy» es el dia de CADA empleado, no el del servidor (auditoria 2026-08,
    P2-14), y el fin de semana tambien: en el sabado del servidor puede ser
    viernes por la tarde para alguien.

    19-11-2026 (semana laboral): si hoy le toca trabajar y cuantas horas salen
    de SU horario efectivo (`horario.efectivo`: turno, jornada —p. ej. martes a
    sabado—, festivos de empresa y sede, ausencias aprobadas); antes, L-V fijo y
    capacidad/5. Quien hoy no trabaja (o esta de vacaciones) no sale.
    """

    from app.core import timeutil

    org = db.get(Organization, org_id)
    # Externos como internos (migracion 178): el externo con acceso vigente
    # imputa como todos y recibe el mismo recordatorio; el que no tiene acceso
    # no (sus horas las registra el PM).
    empleados = [u for u in db.query(User).filter(
        User.is_active.is_(True), User.status == UserStatus.active,
        User.role.in_((UserRole.employee, UserRole.subcontractor)),
    ).all() if u.role != UserRole.subcontractor or acceso_vigente(db, u)]
    hoy_de = {}
    for emp in empleados:
        with using_zone(zone_for_user(emp, org)):
            hoy_de[emp.id] = timeutil.today()
    planes = hor.horarios(db, list(hoy_de), min(hoy_de.values()), max(hoy_de.values()),
                          org=org_id) if hoy_de else {}
    faltan = []
    for emp in empleados:
        hoy = hoy_de[emp.id]
        dia = (planes.get(emp.id) or {}).get(hoy)
        capacidad = dia.horas if dia is not None else 0.0
        if capacidad <= 0:
            continue
        horas = db.query(func.sum(Imputation.hours)).filter(
            Imputation.user_id == emp.id, Imputation.date == hoy,
        ).scalar() or 0.0
        if horas < capacidad:
            faltan.append(emp.email)
    return faltan


def externos_caducidad_y_asignaciones(db: Session, org_id: str) -> dict:
    """Externos: aviso previo de fin de acceso, accesos caducados (sin acceso y
    sesiones revocadas) y asignaciones vencidas (dejan de ser miembros)."""
    resultado = caducar_accesos(db, org_id)
    # Migracion 189: documentos de proveedor por caducar, accesos caducados y revisiones de riesgo.
    resultado.update(avisos_diarios(db, org_id))
    # Migracion 191: recuento diario de dispositivos/usuarios de los servicios medidos en la CMDB.
    resultado.update(medir_todo(db, org_id))
    return resultado


#: Marca de la factura de retainer de un mes (`internal_notes`), para no
#: emitirla dos veces ni confundirla con otras facturas del proyecto.
MARCA_DE_RETAINER = "retainer:{periodo}"


def generar_facturas_de_retainer(db: Session, org_id: str) -> dict:
    """Factura mensual en borrador de los proyectos `recurring_retainer` cuyo dia es hoy.

    El dia se resuelve en la zona del CLIENTE (auditoria 2026-08, P2-14). Una
    factura por proyecto y mes. Cada factura se confirma sola: un proyecto que
    falla no deshace las de los demas, y el fallo sale al final (`FalloParcial`).
    """

    from app.core import timeutil

    org = db.get(Organization, org_id)
    proyectos = db.query(Project).filter(
        Project.billing_type == FACTURACION_RETAINER,
        Project.retainer_amount.isnot(None),
        Project.retainer_day.isnot(None),
        Project.is_billable.is_(True),
        Project.status.notin_(TERMINADOS),   # PENDIENTE 171: se seguía facturando a proyectos terminados o cancelados
    ).all()
    clientes: dict = {}

    def _cliente(cid):
        if cid and cid not in clientes:
            clientes[cid] = db.query(Client).filter(Client.id == cid).first()
        return clientes.get(cid)


    generadas, errores = [], []
    for proj in proyectos:
        # Solo el dia depende de la zona; el año de la numeracion sigue en UTC
        # a proposito (cambiarlo desplazaria secuencias ya emitidas).
        with using_zone(zone_for_client(_cliente(proj.client_id), org)):
            hoy = timeutil.today()
        # Auditoria 2026-11-22 (A-RZ7): `retainer_day != hoy.day` no facturaba
        # nunca los dias 29-31 en los meses que no los tienen, y un dia sin
        # ejecutar (caida del worker) se perdia hasta el mes siguiente. Ahora el
        # dia efectivo es min(dia, ultimo del mes) y se factura en cuanto se
        # alcanza, si el retainer de ESE mes aun no existe.
        dia_efectivo = min(int(proj.retainer_day), calendar.monthrange(hoy.year, hoy.month)[1])
        if hoy.day < dia_efectivo:
            continue
        try:
            inicio_de_mes = date(hoy.year, hoy.month, 1)
            marca = MARCA_DE_RETAINER.format(periodo=inicio_de_mes.strftime("%Y-%m"))
            # Solo bloquea el retainer de este mes (marcado), no cualquier
            # factura del mes del proyecto (antes una factura de horas o de
            # hito impedia la del retainer). Las anteriores al cambio, sin
            # marca, se reconocen por su nota.
            if db.query(Invoice.id).filter(
                    Invoice.project_id == proj.id,
                    Invoice.period_from >= inicio_de_mes,
                    (Invoice.internal_notes == marca) | Invoice.notes.like("Retainer mensual automático%"),
            ).first():
                continue
            numero = next_numbered_code(db, "invoice", prefix=_numeracion.PREFIJO_FACTURA, padding=4, include_year=True,
                                        reset_yearly=True, year_separator="-")
            nombre = getattr(proj, "client_name", None)
            correo = getattr(proj, "client_email", None)
            direccion = getattr(proj, "client_address", None)
            cliente = _cliente(proj.client_id)
            if cliente is not None:
                nombre = nombre or getattr(cliente, "name", None)
                correo = correo or getattr(cliente, "email", None)
                direccion = direccion or getattr(cliente, "address", None)
            # PENDIENTE 171 (25-12-2026): con su línea y su impuesto; antes solo llevaba el total, y al editarla quedaba a 0.
            iva = iva_de_empresa(db, org_id)  # 18-11-2026: el de la empresa, no el del entorno
            base, cuota, total = dinero.totales([proj.retainer_amount], iva or 0)
            plazo = int(ajuste_de_empresa(db, "INVOICE_PAYMENT_TERMS_DAYS", org_id))
            concepto = texto_para(db, "retainer.concepto", org_id=org_id, periodo=hoy.strftime("%m/%Y"))
            factura = Invoice(
                id=str(uuid.uuid4()), number=numero, project_id=proj.id, client_id=proj.client_id,
                organization_id=org_id, internal_notes=marca,
                client_name=nombre, client_email=correo, client_address=direccion,
                subtotal=base, tax_rate=iva, tax_amount=cuota, total=total,
                currency=proj.currency or moneda_de_empresa(db, org_id),
                issue_date=hoy, due_date=hoy + timedelta(days=plazo), period_from=inicio_de_mes,
                period_to=hoy, status=InvoiceStatus.draft,
                notes=f"Retainer mensual automático — {hoy.strftime('%m/%Y')}",
            )
            db.add(factura)
            db.flush()
            db.add(InvoiceLine(invoice_id=factura.id, organization_id=org_id, order=0, description=concepto, quantity=1,
                               unit="ud", unit_price=base, discount_pct=0, amount=base, source_type="recurring"))
            db.commit()
            generadas.append(proj.code)
        except Exception as exc:
            db.rollback()
            logger.error("Retainer: no se pudo facturar el proyecto %s", proj.code, exc_info=True)
            errores.append(f"{proj.code}: {exc}"[:200])
    hecho = {"generated": generadas, "count": len(generadas)}
    if errores:
        raise FalloParcial("facturas de retainer", errores, hecho)
    return hecho


def crear_problemas_recurrentes(db: Session, org_id: str) -> dict:
    """Un Problem (con RCA de IA) por cada grupo de incidentes repetidos."""

    grupos = detect_recurring_incidents(db)
    creados, errores = 0, []
    for grupo in grupos:
        try:
            problema = create_problem_from_correlation(
                db=db, ticket_ids=grupo["ticket_ids"], category=grupo["category"],
                priority=grupo["priority"], auto_rca=True,
            )
            db.commit()
            creados += 1
            logger.info("Auto-created problem %s for category=%s priority=%s (%d tickets)",
                        problema.number, grupo["category"], grupo["priority"], len(grupo["ticket_ids"]))
        except Exception as exc:
            db.rollback()
            logger.error("No se pudo crear el problema del grupo %s", grupo, exc_info=True)
            errores.append(f"{grupo.get('category')}/{grupo.get('priority')}: {exc}"[:200])
    hecho = {"clusters_found": len(grupos), "problems_created": creados}
    if errores:
        raise FalloParcial("problemas recurrentes", errores, hecho)
    return hecho


def puntuar_cambios_pendientes(db: Session, org_id: str, limite: int = 50) -> dict:
    """Riesgo de los cambios pendientes de CAB sin puntuar; aprueba los estandar de bajo riesgo."""

    pendientes = (
        db.query(ITSMChangeRequest)
        .filter(ITSMChangeRequest.status.in_(ESTADOS_PENDIENTES_DE_CAB),
                ITSMChangeRequest.auto_risk_score.is_(None))
        .limit(limite)
        .all()
    )
    puntuados = aprobados = 0
    errores = []
    for cambio in pendientes:
        try:
            score_and_persist(db, cambio.id)
            # M-MOD5 (2026-11-22): `approved_by` es FK a `users`; un texto
            # ("system-batch-score") rompia el commit en Postgres. Lo aprueba
            # la regla, no una persona: NULL (como en el alta).
            if _maybe_auto_approve(db, cambio):
                aprobados += 1
            db.commit()
            puntuados += 1
        except Exception as exc:
            db.rollback()
            logger.error("change_impact_batch_score: fallo en %s", cambio.id, exc_info=True)
            errores.append(f"{cambio.id}: {exc}"[:200])
    hecho = {"scored": puntuados, "auto_approved": aprobados, "errors": len(errores)}
    if errores:
        raise FalloParcial("puntuacion de cambios", errores, hecho)
    return hecho


def reconocer_ingresos_si_es_dia_1(db: Session, org_id: str) -> dict:
    """ASC 606: reconoce el mes anterior cuando es dia 1 EN LA ZONA de la organizacion.

    La tarea corre a diario a proposito (auditoria 2026-08): con un unico
    disparo a las 02:00 del dia 1, una organizacion en UTC-6 estaba aun en el
    dia 31 y su periodo salia desplazado. El lote es idempotente.
    """

    org = db.get(Organization, org_id)
    hoy = today_in(resolve_zone(getattr(org, "timezone", None)))
    if hoy.day != 1:
        return {"omitido": "no es dia 1 en su zona"}
    year, month = (hoy.year - 1, 12) if hoy.month == 1 else (hoy.year, hoy.month - 1)
    return run_monthly_recognition(db, year, month, organization_id=org_id)


def instantanea_itsm(db: Session, org_id: str) -> dict:
    """Instantanea horaria de KPIs ITSM de la organizacion (solo si tiene tickets)."""

    if db.query(Ticket.id).filter(Ticket.organization_id == org_id).first() is None:
        return {"omitido": "sin tickets"}
    return _snapshot_de_empresa(db, org_id)


def publicar_kpis_de_bi(db: Session, org_id: str) -> dict:
    """KPIs de BI al canal de Redis de la organizacion (WebSocket sin sondeo)."""
    # import tardío: los tests sustituyen `publish_kpi_snapshot`
    from app.services.bi_intelligence_service import instantanea_kpi, publish_kpi_snapshot

    publish_kpi_snapshot(org_id, instantanea_kpi(db, org_id))
    return {"publicado": True}


def calentar_modelos_de_bi(db: Session, org_id: str) -> dict:
    """Ejercita el entrenamiento de IsolationForest con la serie de la organizacion."""

    ml_detect_anomalies_multivariate(db, organization_id=org_id, contamination=0.1)
    return {"calentado": True}
