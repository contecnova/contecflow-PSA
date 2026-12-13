"""Apariencia y adopción del portal (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.7-§1.9).

- **Primer acceso guiado** (`portal_primer_acceso`): pasos (idioma, avisos, formación, alertas, documentación) con lo
  que el usuario tiene ya esperando, para que ninguna pantalla aparezca vacía sin decir qué hacer.
- **Resumen de inicio**: alertas sin leer, formación pendiente, peticiones abiertas y próxima reunión.
- **PWA con notificaciones**: suscripción web push del navegador (`portal_push`) con las claves VAPID de siempre
  (`collaboration._push`); cada aviso de la campana del portal manda también el push.
- **Comparativa anónima** con clientes del mismo sector: SLA, adopción, formación y lectura de alertas, con
  mediana y cuartiles; solo si hay al menos `PORTAL_COMPARATIVA_MINIMO` clientes comparables (si no, no sería
  anónima y no se enseña). Nunca nombres ni cifras de otro cliente.
- **Marca blanca**: la de la empresa (`org_brandings`, `branding_service`) completa en el portal (colores,
  bienvenida, favicon, pie, correo de soporte, ocultar «powered by»).
- **Modo demostración** (`PORTAL_MODO_DEMO`, nunca en producción): el equipo abre el portal como un cliente de la
  demo de 10 años, con su sesión de portal de siempre y rastro en la cadena de auditoría.
"""
from __future__ import annotations

import logging
import statistics
from datetime import timedelta
from typing import Optional

from app.core.codigos_de_error import error
from app.models.portal_autoservicio import PrimerAcceso, SuscripcionPushDelPortal
from app.services.portal_servicio import comun

logger = logging.getLogger(__name__)

PASOS = ("idioma", "avisos", "formacion", "alertas", "documentacion")


def resumen_de_inicio(db, cliente) -> dict:
    from app.models.portal_autoservicio import PeticionDelPortal
    from app.services.portal_servicio import agenda, alertas, formacion_avance
    al = alertas.del_cliente(db, cliente)
    mia = formacion_avance.mi_formacion(db, cliente)
    pendientes = [f for f in mia["obligatorias"] + mia["recomendadas"] if not f["completado"]]
    try:
        client_id = comun.cliente_de(db, cliente)
        abiertas = db.query(PeticionDelPortal.id).filter(
            PeticionDelPortal.organization_id == cliente.organization_id, PeticionDelPortal.client_id == client_id,
            PeticionDelPortal.estado.in_(("pendiente_cliente", "pendiente", "en_curso"))).count()
        proxima = (agenda.agenda(db, cliente)["proximas"] or [None])[0]
    except Exception:  # noqa: BLE001 - sin empresa cliente no hay peticiones ni agenda
        abiertas, proxima = 0, None
    return {"alertas_sin_leer": al["sin_leer"], "alertas_criticas": len(alertas.banner(db, cliente)),
            "formacion_pendiente": len(pendientes),
            "formacion_obligatoria": sum(1 for f in pendientes if f["obligatoria"]),
            "formacion_vencida": sum(1 for f in pendientes if f["vencida"]), "peticiones_abiertas": abiertas,
            "proxima_reunion": {"titulo": proxima["titulo"], "fecha": proxima["fecha"]} if proxima else None}


def _fila(db, cliente) -> Optional[PrimerAcceso]:
    return db.query(PrimerAcceso).filter(PrimerAcceso.organization_id == cliente.organization_id,
                                         PrimerAcceso.client_user_id == cliente.id).first()


def primer_acceso(db, cliente) -> dict:
    f = _fila(db, cliente)
    hechos = set((f.pasos or []) if f else [])
    return {"mostrar": not (f and f.terminado_at), "pasos": [{"clave": p, "hecho": p in hechos} for p in PASOS],
            "resumen": resumen_de_inicio(db, cliente)}


def marcar_paso(db, cliente, paso: Optional[str], terminar: bool = False) -> dict:
    if paso and paso not in PASOS:
        raise error(422, "valor_no_valido", valor=paso)
    f = _fila(db, cliente)
    if f is None:
        f = PrimerAcceso(organization_id=cliente.organization_id, client_user_id=cliente.id, pasos=[])
        db.add(f)
    if paso:
        f.pasos = sorted(set(f.pasos or []) | {paso})
    if terminar or set(f.pasos or []) >= set(PASOS):
        f.terminado_at = f.terminado_at or comun.ahora()
    db.commit()
    return primer_acceso(db, cliente)


# ── Push de la PWA ─────────────────────────────────────────────────────────────────────────────────────────────────

def clave_publica() -> dict:
    from app.services.collaboration import _push
    return {"configurado": _push.is_configured(), "clave": _push.public_key()}


def suscribir(db, cliente, endpoint: str, p256dh: str, auth: str) -> dict:
    s = db.query(SuscripcionPushDelPortal).filter(SuscripcionPushDelPortal.organization_id == cliente.organization_id,
                                                  SuscripcionPushDelPortal.client_user_id == cliente.id,
                                                  SuscripcionPushDelPortal.endpoint == endpoint).first()
    if s is None:
        db.add(SuscripcionPushDelPortal(organization_id=cliente.organization_id, client_user_id=cliente.id,
                                        endpoint=endpoint, p256dh=p256dh, auth=auth, activa=True))
    else:
        s.p256dh, s.auth, s.activa = p256dh, auth, True
    comun.auditar_cliente(db, cliente, "subscribe", "portal_push", None, None)
    db.commit()
    return {"suscrito": True}


def desuscribir(db, cliente, endpoint: str) -> dict:
    n = db.query(SuscripcionPushDelPortal).filter(SuscripcionPushDelPortal.organization_id == cliente.organization_id,
                                                  SuscripcionPushDelPortal.client_user_id == cliente.id,
                                                  SuscripcionPushDelPortal.endpoint == endpoint).delete()
    db.commit()
    return {"suscrito": False, "borradas": n}


def push_al_usuario(db, client_user_id: str, titulo: str, seccion: str) -> int:
    from app.services.collaboration import _push
    if not _push.is_configured():
        return 0
    n = 0
    for s in db.query(SuscripcionPushDelPortal).filter(SuscripcionPushDelPortal.client_user_id == client_user_id,
                                                       SuscripcionPushDelPortal.activa.is_(True)).limit(10):
        ok = _push.send({"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}},
                        {"title": titulo, "url": f"/portal?seccion={seccion}"})
        if not ok:
            s.activa = False
        n += 1 if ok else 0
    return n


# ── Comparativa anónima ────────────────────────────────────────────────────────────────────────────────────────────

def _metricas(db, org: str, client_id: str) -> dict:
    from sqlalchemy import func
    from app.models.portal_alertas import AcuseDeAlerta
    from app.models.training import CourseEnrollment
    from app.services.portal_servicio.formacion_informe import adopcion
    from app.services.portal_valor.informes import _servicio
    hoy = comun.hoy()
    sla = _servicio(db, org, client_id, hoy - timedelta(days=90), hoy + timedelta(days=1))
    total, hechas = db.query(func.count(CourseEnrollment.id), func.count(CourseEnrollment.completado_at)).filter(
        CourseEnrollment.organization_id == org, CourseEnrollment.client_id == client_id).one()
    acuses, leidas = db.query(func.count(AcuseDeAlerta.id), func.count(AcuseDeAlerta.leida_at)).filter(
        AcuseDeAlerta.organization_id == org, AcuseDeAlerta.client_id == client_id).one()
    return {"sla_pct": sla["sla_pct"] if sla["resueltas"] else None, "adopcion_pct": adopcion(db, org, client_id)["pct"],
            "formacion_pct": round(100 * hechas / total) if total else None,
            "alertas_leidas_pct": round(100 * leidas / acuses) if acuses else None}


def comparativa(db, cliente) -> dict:
    from app.models.clients import Client
    from app.services.portal_servicio.alertas_destinos import _clientes_con_portal
    org = cliente.organization_id
    client_id = comun.cliente_de(db, cliente)
    minimo = max(2, int(comun.ajustes(db, org).PORTAL_COMPARATIVA_MINIMO or 5))
    propio = db.query(Client).filter(Client.organization_id == org, Client.id == client_id).first()
    sector = getattr(propio, "industry", None)
    con_portal = _clientes_con_portal(db, org)
    q = db.query(Client.id).filter(Client.organization_id == org, Client.id.in_(con_portal or [""]),
                                   Client.id != client_id)
    if sector:
        q = q.filter(Client.industry == sector)
    otros = [c for (c,) in q.limit(200)]
    if len(otros) < minimo:
        return {"disponible": False, "minimo": minimo, "sector": sector}
    mios = _metricas(db, org, client_id)
    todos = [_metricas(db, org, c) for c in otros]
    salida = []
    for clave, valor in mios.items():
        valores = sorted(m[clave] for m in todos if m[clave] is not None)
        if len(valores) < minimo:
            continue
        cuartiles = statistics.quantiles(valores, n=4) if len(valores) >= 2 else [valores[0]] * 3
        salida.append({"metrica": clave, "mio": valor, "mediana": round(statistics.median(valores), 1),
                       "p25": round(cuartiles[0], 1), "p75": round(cuartiles[2], 1)})
    comun.auditar_cliente(db, cliente, "benchmark", "portal_comparativa", client_id, sector,
                          {"comparables": len(otros)})
    db.commit()
    return {"disponible": bool(salida), "minimo": minimo, "sector": sector, "comparables": len(otros),
            "metricas": salida}


def adopcion_de_mi_empresa(db, cliente) -> dict:
    from app.services.portal_servicio.formacion_informe import adopcion
    client_id = comun.cliente_de(db, cliente)
    datos = adopcion(db, cliente.organization_id, client_id)
    datos["formacion"] = _metricas(db, cliente.organization_id, client_id)["formacion_pct"]
    return datos


# ── Marca blanca completa ──────────────────────────────────────────────────────────────────────────────────────────

def marca(db, cliente) -> dict:
    """La marca de la empresa para el portal (lo que `GET /portal/branding` no trae)."""
    from app.models.white_label import OrgBranding
    b = db.query(OrgBranding).filter(OrgBranding.organization_id == cliente.organization_id).first()
    if b is None:
        return {}
    campos = ("app_name", "logo_url", "favicon_url", "primary_color", "secondary_color", "accent_color",
              "welcome_message", "footer_text", "support_email", "hide_powered_by", "custom_domain")
    return {c: getattr(b, c, None) for c in campos}


# ── Modo demostración ──────────────────────────────────────────────────────────────────────────────────────────────

def modo_demo_activo(db, org: str) -> bool:
    from app.core.config import settings
    from app.core.entornos_admitidos import ENTORNOS_SEGUROS
    entorno = (settings.ENVIRONMENT or "").strip().lower()
    return entorno in ENTORNOS_SEGUROS and bool(comun.ajustes(db, org).PORTAL_MODO_DEMO)


def clientes_de_demo(db, org: str) -> list[dict]:
    if not modo_demo_activo(db, org):
        return []
    from app.services.portal_servicio.alertas_destinos import opciones
    return opciones(db, org)["clientes"]


def sesion_demo(db, user, client_id: str) -> dict:
    """Usuario del portal de ese cliente para enseñar el portal en una venta (solo con el modo demo)."""
    from app.services.client_portal_service.clientes import respuesta_de_entrada
    org = user.organization_id
    if not modo_demo_activo(db, org):
        raise error(403, "portal_modo_demo_apagado")
    usuarios = comun.usuarios_del_cliente(db, org, client_id)
    if not usuarios:
        raise error(404, "no_encontrado", que="usuario")
    admins = {u.id for u in comun.usuarios_con_papel(db, org, client_id, comun.PAPEL_ADMIN)}
    elegido = sorted(usuarios, key=lambda u: (u.id not in admins, u.full_name or ""))[0]
    comun.auditar(db, user, "demo_session", "client_user", elegido.id, elegido.full_name,
                  {"cliente": client_id, "modo_demo": True})
    db.commit()
    return respuesta_de_entrada(db, elegido)
