"""Salud de la cuenta FDE: servicio de cálculo, sin tabla (PENDIENTE 75, docs/FDE.md §3).

**Medido antes de crear nada** (13-12-2026): la salud del cliente (`customer_health_service.compute_composite_health`,
la de `/clients/{id}/health-composite` y de las fotos de `client_health_snapshots`) ya mide NPS, cumplimiento de SLA
de los tickets y actividad del portal, con reparto del peso de lo que no tiene datos. Sirve para tres de los ocho
componentes y se reutiliza tal cual (su `componer`, su NPS, su SLA y su actividad). Lo que no mide se añade aquí:
incidencias abiertas ponderadas por prioridad, avance de UAT, valor entregado, hitos vencidos (hoy, no «a tiempo en
la ventana») y riesgos abiertos. Su presupuesto no entra (no está en el diseño de la cuenta).

Componentes (0-100; sin datos = no puntúa y su peso se reparte):

==============  =====================================================================================================
``uso``         actividad del portal de la salud del cliente (sesiones de sus usuarios).
``incidencias`` 100 − Σ penalización por ticket abierto según prioridad (`FDE_SALUD_PENALIZACION_INCIDENCIA`, P1…P4);
                sin tickets nunca: sin datos.
``sla``         tickets resueltos en plazo de la salud del cliente.
``nps``         NPS de la salud del cliente.
``uat``         sesiones de UAT aceptadas (passed o conditional) / sesiones cerradas o en curso de sus proyectos.
``valor``       progreso medio de los resultados de valor vivos (`valor.progreso`, 0-100).
``hitos``       100 × (1 − hitos vencidos sin completar / hitos activos con fecha).
``riesgos``     100 − riesgos abiertos × `FDE_SALUD_PENALIZACION_RIESGO`; sin proyectos: sin datos.
==============  =====================================================================================================

Semáforo con `app/core/umbrales.py` (métrica `salud_cuenta`: `FDE_SALUD_VERDE_DESDE` y `FDE_SALUD_ROJO_POR_DEBAJO`).

**Tendencia**: foto mensual en la cadena de auditoría (acción `FDE_SALUD`, recurso `fde_salud`, una por cliente y
mes), no en una tabla. **Alerta**: el motor de alertas (`AlertEngine.run_all`) llama a `revisar_alertas`; cuando una
cuenta pasa a rojo, una alerta `fde_account_red` a cada FDE líder vigente y a su responsable (`users.manager_id`);
cuando sale de rojo, se resuelven solas.
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy import func

from app.db.buscar_texto import empieza_por
from app.services.fde import comun
from app.services.settings_service import get_runtime_namespace
from app.core.umbrales import cortes, tono_con
from app.models.alert import Alert, AlertSeverity, AlertType
from app.models.client_portal import UATSession, UATStatus
from app.models.clients import Client
from app.models.enterprise import AuditLog
from app.models.fde import AsignacionFde as A
from app.models.financial import ProjectMilestone as H
from app.models.pipeline import Risk, RiskStatus
from app.models.service_desk import Ticket
from app.models.service_desk._enums import ESTADOS_DE_TICKET_ABIERTOS, PRIORIDADES_DE_TICKET
from app.models.user import User
from app.services.customer_health_service import (
    componer,
    medir_nps_en_lote,
    medir_portal_en_lote,
    medir_tickets_en_lote,
    ventanas_de_salud,
)
from app.services.fde.valor import progreso_en_lote
from datetime import date, datetime, timedelta, timezone

from app.core import timeutil
from app.models.mfa import Organization
from sqlalchemy import or_

_CLAVES = {
    "FDE_SALUD_PESO_USO": "float", "FDE_SALUD_PESO_INCIDENCIAS": "float", "FDE_SALUD_PESO_SLA": "float",
    "FDE_SALUD_PESO_NPS": "float", "FDE_SALUD_PESO_UAT": "float", "FDE_SALUD_PESO_VALOR": "float",
    "FDE_SALUD_PESO_HITOS": "float", "FDE_SALUD_PESO_RIESGOS": "float",
    "FDE_SALUD_PENALIZACION_INCIDENCIA": "str", "FDE_SALUD_PENALIZACION_RIESGO": "float",
}

COMPONENTES = (
    ("uso", "FDE_SALUD_PESO_USO"), ("incidencias", "FDE_SALUD_PESO_INCIDENCIAS"), ("sla", "FDE_SALUD_PESO_SLA"),
    ("nps", "FDE_SALUD_PESO_NPS"), ("uat", "FDE_SALUD_PESO_UAT"), ("valor", "FDE_SALUD_PESO_VALOR"),
    ("hitos", "FDE_SALUD_PESO_HITOS"), ("riesgos", "FDE_SALUD_PESO_RIESGOS"),
)
#: Tono del umbral → color del semáforo de la cuenta.
COLOR = {"success": "verde", "warning": "ambar", "danger": "rojo"}
ACCION_FOTO = "FDE_SALUD"
RECURSO_FOTO = "fde_salud"


def _penalizaciones(texto: str) -> list[float]:
    try:
        return [max(0.0, float(x)) for x in str(texto or "").split(",") if x.strip()]
    except ValueError:
        return []


def _por_proyecto(proyectos_por_cliente: dict) -> dict:
    """{project_id: client_id} de todos los proyectos de las cuentas."""
    return {p.id: cid for cid, ps in proyectos_por_cliente.items() for p in ps}


def _incidencias(db, org: str, ids: list, penalizaciones: list[float]) -> dict:
    totales = dict(db.query(Ticket.client_id, func.count(Ticket.id)).filter(
        Ticket.organization_id == org, Ticket.client_id.in_(ids)).group_by(Ticket.client_id).all())
    abiertas: dict[str, dict] = {}
    for cid, prioridad, n in db.query(Ticket.client_id, Ticket.priority, func.count(Ticket.id)).filter(
            Ticket.organization_id == org, Ticket.client_id.in_(ids),
            Ticket.status.in_(ESTADOS_DE_TICKET_ABIERTOS)).group_by(Ticket.client_id, Ticket.priority).all():
        abiertas.setdefault(cid, {})[prioridad] = n
    salida = {}
    for cid in ids:
        if not totales.get(cid):
            salida[cid] = {"value": None, "abiertas": 0}
            continue
        por_prioridad = abiertas.get(cid, {})
        puntos, n_abiertas = 0.0, 0
        for prioridad, n in por_prioridad.items():
            clave = getattr(prioridad, "value", prioridad)
            i = PRIORIDADES_DE_TICKET.index(clave) if clave in PRIORIDADES_DE_TICKET else len(PRIORIDADES_DE_TICKET) - 1
            puntos += n * (penalizaciones[i] if i < len(penalizaciones) else (penalizaciones[-1] if penalizaciones else 0))
            n_abiertas += n
        salida[cid] = {"value": round(max(0.0, 100.0 - puntos), 1), "abiertas": n_abiertas,
                       "por_prioridad": {getattr(k, "value", k): v for k, v in por_prioridad.items()}}
    return salida


def _uat(db, org: str, proyectos_por_cliente: dict) -> dict:
    cliente_de = _por_proyecto(proyectos_por_cliente)
    estados: dict[str, list] = {cid: [] for cid in proyectos_por_cliente}
    if cliente_de:
        for pid, s in db.query(UATSession.project_id, UATSession.status).filter(
                UATSession.organization_id == org, UATSession.project_id.in_(list(cliente_de))).all():
            estados[cliente_de[pid]].append(s)
    salida = {}
    for cid, proyectos in proyectos_por_cliente.items():
        filas = estados[cid]
        evaluables = [s for s in filas if s != UATStatus.pending]
        if not proyectos:
            salida[cid] = {"value": None, "sesiones": 0, "aceptadas": 0}
        elif not evaluables:
            salida[cid] = {"value": None, "sesiones": len(filas), "aceptadas": 0}
        else:
            aceptadas = sum(1 for s in evaluables if s in (UATStatus.passed, UATStatus.conditional))
            salida[cid] = {"value": round(aceptadas / len(evaluables) * 100, 1), "sesiones": len(filas),
                           "aceptadas": aceptadas}
    return salida


def _hitos(db, org: str, proyectos_por_cliente: dict) -> dict:
    cliente_de = _por_proyecto(proyectos_por_cliente)
    filas: dict[str, list] = {cid: [] for cid in proyectos_por_cliente}
    if cliente_de:
        for pid, hecho, fecha in db.query(H.project_id, H.is_completed, H.due_date).filter(
                H.organization_id == org, H.project_id.in_(list(cliente_de)), H.is_active.is_(True),
                H.due_date.isnot(None)).all():
            filas[cliente_de[pid]].append((hecho, fecha))
    hoy = comun.hoy()
    salida = {}
    for cid, lista in filas.items():
        if not lista:
            salida[cid] = {"value": None, "activos": 0, "vencidos": 0}
            continue
        vencidos = sum(1 for hecho, fecha in lista if not hecho and fecha < hoy)
        salida[cid] = {"value": round((1 - vencidos / len(lista)) * 100, 1), "activos": len(lista), "vencidos": vencidos}
    return salida


def _riesgos(db, org: str, proyectos_por_cliente: dict, penalizacion: float) -> dict:
    cliente_de = _por_proyecto(proyectos_por_cliente)
    abiertos: dict[str, int] = {}
    if cliente_de:
        for pid, n in db.query(Risk.project_id, func.count(Risk.id)).filter(
                Risk.organization_id == org, Risk.project_id.in_(list(cliente_de)), Risk.is_active.is_(True),
                Risk.status.notin_((RiskStatus.closed,))).group_by(Risk.project_id).all():
            abiertos[cliente_de[pid]] = abiertos.get(cliente_de[pid], 0) + int(n)
    return {cid: ({"value": None, "abiertos": 0} if not proyectos else
                  {"value": round(max(0.0, 100.0 - abiertos.get(cid, 0) * penalizacion), 1),
                   "abiertos": abiertos.get(cid, 0)})
            for cid, proyectos in proyectos_por_cliente.items()}


def color(db, org: str, puntuacion: Optional[float], con_datos: bool, cortes_rojo: Optional[tuple] = None) -> str:
    if not con_datos or puntuacion is None:
        return "sin_datos"
    aviso, critico = cortes_rojo or cortes("salud_cuenta", db, org)
    return COLOR.get(tono_con("salud_cuenta", puntuacion, aviso, critico) or "", "sin_datos")


def calcular(db, org: str, client_id: str) -> dict:
    """Salud de la cuenta: `{puntuacion, color, con_datos, cobertura, componentes}`."""
    return calcular_en_lote(db, org, [client_id])[client_id]


def calcular_en_lote(db, org: str, client_ids: list, proyectos_por_cliente: Optional[dict] = None) -> dict:
    """Salud de varias cuentas con un número FIJO de consultas (13-12-2026: `/fde/cuentas` hacía 884 consultas con
    15 cuentas, una tanda por cuenta y componente). `proyectos_por_cliente`: los activos de cada una, si ya están."""
    ids = list(dict.fromkeys(client_ids))
    if not ids:
        return {}
    s = get_runtime_namespace(db, _CLAVES, org_id=org)
    sc, desde_nps, desde_tickets = ventanas_de_salud(db, org)
    if proyectos_por_cliente is None:
        proyectos_por_cliente = comun.proyectos_de_clientes(db, org, ids)
    proyectos_por_cliente = {cid: proyectos_por_cliente.get(cid, []) for cid in ids}
    nps = medir_nps_en_lote(db, ids, desde_nps)
    tickets = medir_tickets_en_lote(db, ids, desde_tickets)
    portal = medir_portal_en_lote(db, ids, desde_tickets, sc)
    incidencias = _incidencias(db, org, ids, _penalizaciones(s.FDE_SALUD_PENALIZACION_INCIDENCIA))
    uat = _uat(db, org, proyectos_por_cliente)
    valor = progreso_en_lote(db, org, ids)
    hitos = _hitos(db, org, proyectos_por_cliente)
    riesgos = _riesgos(db, org, proyectos_por_cliente, float(s.FDE_SALUD_PENALIZACION_RIESGO or 0))
    pesos = {k: getattr(s, clave) for k, clave in COMPONENTES}
    umbral = cortes("salud_cuenta", db, org)
    salida = {}
    for cid in ids:
        medidas = {
            "uso": {k: v for k, v in portal[cid].items() if k in ("value", "portal_users", "sessions")},
            "incidencias": incidencias[cid],
            "sla": {k: v for k, v in tickets[cid].items() if k in ("value", "resolved", "within_sla")},
            "nps": {k: v for k, v in nps[cid].items() if k in ("value", "responses", "raw_nps")},
            "uat": uat[cid], "valor": valor[cid], "hitos": hitos[cid], "riesgos": riesgos[cid],
        }
        valores = {k: medidas[k]["value"] for k, _ in COMPONENTES}
        puntuacion, efectivos, cobertura = componer(valores, pesos, 0.0)
        con_datos = cobertura > 0
        salida[cid] = {
            "puntuacion": puntuacion if con_datos else None,
            "color": color(db, org, puntuacion, con_datos, umbral),
            "con_datos": con_datos,
            "cobertura": cobertura,
            "componentes": {k: {**medidas[k], "peso": pesos[k], "peso_efectivo": round(efectivos[k], 4),
                                "con_datos": valores[k] is not None} for k, _ in COMPONENTES},
        }
    return salida


def peor_componente(resultado: dict) -> Optional[str]:
    con = [(v["value"], k) for k, v in resultado["componentes"].items() if v["con_datos"]]
    return min(con)[1] if con else None


# ── Tendencia: foto mensual en la cadena ─────────────────────────────────────

def tendencia(db, org: str, client_id: str, meses: int = 12) -> list[dict]:
    filas = (db.query(AuditLog.new_values, AuditLog.created_at)
             .filter(AuditLog.organization_id == org, AuditLog.action == ACCION_FOTO,
                     AuditLog.resource == RECURSO_FOTO, AuditLog.resource_id == client_id)
             .order_by(AuditLog.created_at.desc()).limit(meses).all())
    salida = []
    for valores, _creada in reversed(filas):
        try:
            v = json.loads(valores or "{}")
        except ValueError:
            continue
        salida.append({"mes": v.get("mes"), "puntuacion": v.get("puntuacion"), "color": v.get("color")})
    return salida


def foto_del_mes(db, org: str, client_id: str, nombre: str, resultado: dict) -> bool:
    """Deja la foto del mes en la cadena si aún no está (una por cliente y mes). True si la ha escrito."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    mes = comun.hoy().strftime("%Y-%m")
    ya = db.query(AuditLog.id).filter(AuditLog.organization_id == org, AuditLog.action == ACCION_FOTO,
                                      AuditLog.resource == RECURSO_FOTO, AuditLog.resource_id == client_id,
                                      AuditLog.new_values.like(f'%"mes": "{mes}"%')).first()
    if ya:
        return False
    audit_log(db, None, ACCION_FOTO, RECURSO_FOTO, client_id, nombre,
              new_values={"mes": mes, "puntuacion": resultado["puntuacion"], "color": resultado["color"],
                          "cobertura": resultado["cobertura"],
                          "componentes": {k: v["value"] for k, v in resultado["componentes"].items()}},
              organization_id=org, user_name="System")
    return True


# ── Alerta al pasar a rojo (motor de alertas común) ──────────────────────────

def _destinatarios(db, org: str, client_id: str) -> list[str]:
    lideres = [a.user_id for a in comun.asignaciones_vigentes(db, org, client_id=client_id) if a.papel == "lider"]
    jefes = [m for (m,) in db.query(User.manager_id).filter(User.organization_id == org, User.id.in_(lideres),
                                                             User.manager_id.isnot(None)).all()] if lideres else []
    return list(dict.fromkeys(lideres + jefes))


def _cuentas_vigentes(db) -> list[tuple[str, str]]:
    """(empresa, cliente) con asignación vigente HOY en la zona de cada empresa.

    Fuera de una petición `comun.hoy()` es el día UTC, y el alta (dentro de una petición) usa el día de la persona: de
    madrugada en Europa una asignación de «hoy» no contaba hasta pasada la medianoche UTC (23-12-2026)."""
    utc, margen = comun.hoy(), timedelta(days=1)   # calendario: ningún huso está a más de un día del UTC
    filas = db.query(A.organization_id, A.client_id, A.desde, A.hasta).filter(
        A.desde <= utc + margen, or_(A.hasta.is_(None), A.hasta >= utc - margen)).all()
    hoy_de: dict[str, date] = {}
    vistas: list[tuple[str, str]] = []
    for org, client_id, desde, hasta in filas:
        if org not in hoy_de:
            hoy_de[org] = timeutil.today_for_organization(db.get(Organization, org))
        hoy = hoy_de[org]
        if desde <= hoy and (hasta is None or hasta >= hoy) and (org, client_id) not in vistas:
            vistas.append((org, client_id))
    return vistas


def revisar_alertas(engine) -> int:
    """Para cada cuenta con asignación vigente: foto del mes y alerta si está en rojo (o resolución si ya no).
    Devuelve las alertas nuevas. Lo llama `AlertEngine.run_all` (sesión con la empresa en curso)."""
    # import tardío: ciclo con app.services.alert_service
    from app.services.alert_service import texto
    db = engine.db
    nuevas = 0
    for org, client_id in _cuentas_vigentes(db):
        activa, _umbral, _sev = engine._config(AlertType.fde_account_red, org)
        c = db.query(Client).filter(Client.organization_id == org, Client.id == client_id).first()
        if c is None:
            continue
        try:
            r = calcular(db, org, client_id)
        except Exception:  # una cuenta sin datos no para el resto de alertas
            import logging
            logging.getLogger(__name__).warning("salud FDE: no se pudo calcular %s", client_id, exc_info=True)
            continue
        foto_del_mes(db, org, client_id, c.name, r)
        prefijo = f"fde_account_red:{client_id}:"
        abiertas = db.query(Alert).filter(Alert.alert_type == AlertType.fde_account_red, Alert.is_resolved.is_(False),
                                          empieza_por(Alert.dedup_key, prefijo)).all()
        if not activa or r["color"] != "rojo":
            for a in abiertas:
                a.is_resolved = True
                a.resolved_at = datetime.now(timezone.utc)
            continue
        rojo = cortes("salud_cuenta", db, org)[1]
        idioma = engine._idioma(org)
        peor = peor_componente(r)
        ya = {a.user_id for a in abiertas}
        for user_id in _destinatarios(db, org, client_id):
            if user_id in ya:
                continue
            titulo = texto("alerta.cuenta_fde_roja.titulo", idioma, cliente=c.name)
            cuerpo = texto("alerta.cuenta_fde_roja.mensaje", idioma, cliente=c.name, puntuacion=r["puntuacion"],
                           umbral=rojo, peor=texto(f"fde.salud.{peor}", idioma) if peor else "-")
            engine._create_alert(AlertType.fde_account_red, AlertSeverity.critical, titulo, cuerpo, user_id=user_id,
                                 value=r["puntuacion"], threshold=rojo, dedup_key=f"{prefijo}{user_id}")
            nuevas += 1
    db.commit()
    return nuevas
