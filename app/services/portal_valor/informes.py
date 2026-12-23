"""Informe ejecutivo mensual del cliente (PENDIENTE 76, bloque 1; docs/portal/PORTAL_DE_VALOR.md §3).

Ciclo: el día `PORTAL_INFORME_DIA_PREPARACION` de cada mes la tarea programada prepara el **borrador** del mes
anterior de cada cliente con proyectos (cifras del mes + redacción). El FDE lo revisa, lo corrige y lo **publica** con
un clic; publicado, aparece en el portal y, desde la hora `PORTAL_INFORME_HORA_ENVIO`, sale por correo a los
destinatarios que el cliente eligió, con un **enlace firmado** que caduca a los `PORTAL_INFORME_ENLACE_DIAS` días.

- Cifras: valor publicado por el FDE (`fde.valor.publicados`, tal cual), incidencias resueltas del mes y cuántas dentro
  del plazo del SLA, incidencias abiertas al cierre, avance de los proyectos (horas estimadas de tareas hechas),
  horas dedicadas en el mes y próximos hitos. Es una foto (`datos`): el informe no cambia si luego cambian los datos.
- Redacción: la IA del catálogo, la que la empresa tenga para la función `portal_valor` (`call_ai`; nunca un proveedor
  fijo) y, si no hay IA o el tratamiento con IA está limitado (RGPD), la plantilla en el idioma del cliente.
- PDF con la marca de la empresa, guardado SIEMPRE con `s3_service.file_storage` (aquí solo la clave y su SHA-256).
- Rastro: generar, editar, publicar, retirar y enviar van a la cadena HMAC.
"""
from __future__ import annotations

import hashlib
import io
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.services.portal_valor import comun
from app.services.traduccion.idiomas import IDIOMA_DE_RESPALDO
import json
import jwt
from app.core.security import ALGORITHM, get_jwt_signing_key
from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
from app.db.contexto_de_tenant import con_empresa
from app.models.clients import Client
from app.models.financial import ProjectMilestone as H
from app.models.imputation import Imputation
from app.models.portal_valor import DestinatarioDeInforme as D, InformeEjecutivo as I
from app.models.project import Project
from app.models.service_desk import ESTADOS_DE_TICKET_ABIERTOS, Ticket, TicketType
from app.models.task import Task, TaskStatus
from app.services.fde.comun import clientes_visibles
from app.services.fde.valor import publicados
from app.services.formato_regional import zona_horaria
from app.services.notification_service import NotificationService
from app.services.textos_de_salida import texto
from html import escape
from sqlalchemy import func

logger = logging.getLogger(__name__)

_TIPO_DE_ENLACE = "portal_informe"
_SISTEMA_IA = (
    "Eres el responsable de cuenta de una consultora. Redacta el resumen ejecutivo mensual para la dirección del "
    "cliente en {idioma}: 4-6 frases claras en lenguaje de negocio, sin jerga técnica, sin inventar cifras (usa solo "
    "las del JSON), con lo conseguido, el estado del servicio, el avance del proyecto y lo próximo. Sin títulos ni "
    "listas, sin saludo ni firma.")


# ── Periodos ────────────────────────────────────────────────────────────────────────────────────────────────────────
def periodo_de(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def mes_anterior(d: date) -> str:
    primero = d.replace(day=1)
    return periodo_de(primero - timedelta(days=1))


def _rango(periodo: str) -> tuple[date, date]:
    try:
        anio, mes = (int(x) for x in periodo.split("-"))
        inicio = date(anio, mes, 1)
    except (ValueError, TypeError):
        raise error(422, "portal_periodo_no_valido")
    fin = date(anio + (mes == 12), mes % 12 + 1, 1)
    return inicio, fin


def _dt(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


# ── Cifras del mes ──────────────────────────────────────────────────────────────────────────────────────────────────
def _servicio(db, org: str, client_id: str, inicio: date, fin: date) -> dict:
    base = db.query(Ticket).filter(Ticket.organization_id == org, Ticket.client_id == client_id,
                                   Ticket.ticket_type == TicketType.incident)
    resueltas = base.filter(Ticket.resolved_at >= _dt(inicio), Ticket.resolved_at < _dt(fin)) \
        .with_entities(Ticket.resolved_at, Ticket.sla_resolution_due).all()
    a_tiempo = sum(1 for r, limite in resueltas if limite is None or r <= limite)
    abiertas = base.filter(Ticket.created_at < _dt(fin), Ticket.status.in_(ESTADOS_DE_TICKET_ABIERTOS)).count()
    return {"resueltas": len(resueltas), "a_tiempo": a_tiempo, "abiertas": abiertas,
            "sla_pct": round(100 * a_tiempo / len(resueltas)) if resueltas else 100}


def _proyecto(db, org: str, client_id: str, inicio: date, fin: date) -> dict:
    pids = [p for (p,) in db.query(Project.id).filter(Project.organization_id == org, Project.client_id == client_id)]
    if not pids:
        return {"avance_pct": 0, "horas_mes": 0.0, "proximos_hitos": [], "hitos_cumplidos": 0}
    total, hecho = db.query(func.coalesce(func.sum(Task.estimated_hours), 0),
                            func.coalesce(func.sum(Task.estimated_hours).filter(Task.status == TaskStatus.done), 0)) \
        .filter(Task.organization_id == org, Task.project_id.in_(pids)).one()
    horas = db.query(func.coalesce(func.sum(Imputation.hours), 0)).filter(
        Imputation.organization_id == org, Imputation.project_id.in_(pids), Imputation.date >= inicio,
        Imputation.date < fin).scalar()
    hitos = db.query(H).filter(H.organization_id == org, H.project_id.in_(pids), H.is_active.isnot(False))
    cumplidos = hitos.filter(H.completed_date >= inicio, H.completed_date < fin).count()
    proximos = (hitos.filter(H.is_completed.isnot(True), H.due_date >= fin).order_by(H.due_date).limit(3).all())
    return {"avance_pct": round(100 * float(hecho) / float(total)) if total else 0, "horas_mes": round(float(horas), 1),
            "hitos_cumplidos": cumplidos,
            "proximos_hitos": [{"nombre": h.name, "fecha": comun.iso(h.due_date)} for h in proximos]}


def datos_del_mes(db, org: str, client_id: str, periodo: str) -> dict:
    """La foto de las cifras del mes `periodo` (AAAA-MM) del cliente."""
    inicio, fin = _rango(periodo)
    cliente = db.query(Client).filter(Client.organization_id == org, Client.id == client_id).first()
    valor = publicados(db, org, client_id)
    conseguidos = sum(1 for r in valor if r["estado"] == "conseguido" or (r["progreso"] or 0) >= 100)
    return {"periodo": periodo, "cliente": cliente.name if cliente else "",
            "valor": {"resultados": len(valor), "conseguidos": conseguidos,
                      "pct": round(100 * conseguidos / len(valor)) if valor else 0,
                      "destacados": [{"indicador": r["indicador"], "progreso": r["progreso"], "unidad": r["unidad"]}
                                     for r in valor[:5]]},
            "servicio": _servicio(db, org, client_id, inicio, fin),
            "proyecto": _proyecto(db, org, client_id, inicio, fin)}


# ── Redacción ───────────────────────────────────────────────────────────────────────────────────────────────────────
def plantilla(datos: dict, idioma: Optional[str]) -> str:
    """El resumen sin IA, con las cifras del mes en el idioma del cliente."""
    v, s, p = datos["valor"], datos["servicio"], datos["proyecto"]
    lineas = [texto("pv.informe.valor", idioma, **{k: v[k] for k in ("conseguidos", "resultados", "pct")}),
              texto("pv.informe.servicio", idioma, resueltas=s["resueltas"], sla=s["sla_pct"], abiertas=s["abiertas"]),
              texto("pv.informe.proyecto", idioma, avance=p["avance_pct"], horas=p["horas_mes"])]
    hitos = ", ".join(f"{h['nombre']} ({h['fecha']})" for h in p["proximos_hitos"])
    lineas.append(texto("pv.informe.hitos", idioma, hitos=hitos) if hitos else texto("pv.informe.sin_hitos", idioma))
    return "\n".join(lineas)


def redactar(db, org: str, datos: dict, idioma: Optional[str]) -> tuple[str, str]:
    """(texto, motor): la IA de la función `portal_valor` si la hay y se puede usar; si no, la plantilla."""
    from app.services import rgpd_tratamiento as rt
    from app.services.ai_provider_service import call_ai, es_aviso_de_ia
    tope = int(comun.ajustes(db, org).PORTAL_INFORME_MAX_TOKENS or 900)
    if not rt.bloqueado(db, org, rt.IA, "ia/portal-informe-ejecutivo"):
        try:
            salida = call_ai(db, [{"role": "user", "content": json.dumps(datos, ensure_ascii=False, default=str)}],
                             system=_SISTEMA_IA.format(idioma=idioma or IDIOMA_DE_RESPALDO), module=comun.MODULO_IA,
                             max_tokens=tope, organization_id=org)
            if salida and not es_aviso_de_ia(salida):
                return salida.strip(), "ia"
        except Exception:
            logger.info("informe ejecutivo: IA no disponible; plantilla", exc_info=True)
    return plantilla(datos, idioma), "plantilla"


# ── PDF ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def pdf(db, inf) -> bytes:
    """PDF del informe con la marca de la empresa y la fuente del idioma (CJK incluida)."""
    # import tardío: reportlab.lib.pagesizes no se carga al arrancar
    from reportlab.lib.pagesizes import A4
    # import tardío: reportlab.lib.styles no se carga al arrancar
    from reportlab.lib.styles import ParagraphStyle
    # import tardío: reportlab.lib.units no se carga al arrancar
    from reportlab.lib.units import cm
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import marca_de_organizacion, marco_de_marca
    # import tardío: app.services.invoice_pdf carga reportlab.lib, que no se carga al arrancar
    from app.services.invoice_pdf import _esc, _fuentes
    idioma, datos = inf.idioma, inf.datos or {}
    normal, negrita = _fuentes(idioma)
    marca = marca_de_organizacion(db, inf.organization_id)
    cabecera, pie = marco_de_marca(marca, idioma, normal, negrita)
    color = marca.paleta.color
    titulo = ParagraphStyle("t", fontName=negrita, fontSize=16, leading=20, textColor=color("texto_principal"))
    h2 = ParagraphStyle("h", fontName=negrita, fontSize=11, leading=14, spaceBefore=10, textColor=color("acento"))
    cuerpo = ParagraphStyle("c", fontName=normal, fontSize=10, leading=14, textColor=color("texto_principal"))
    partes = [*cabecera, Paragraph(_esc(texto("pv.informe.titulo", idioma, cliente=datos.get("cliente", ""),
                                                     periodo=inf.periodo)), titulo), Spacer(1, 6),
              Paragraph(_esc(texto("pv.informe.resumen", idioma)), h2)]
    partes += [Paragraph(_esc(linea), cuerpo) for linea in (inf.texto or "").splitlines() if linea.strip()]
    if datos:
        partes += [Paragraph(_esc(texto("pv.informe.cifras", idioma)), h2)]
        filas = [[Paragraph(_esc(linea), cuerpo)] for linea in plantilla(datos, idioma).splitlines()]
        tabla = Table(filas, colWidths=[17 * cm])
        tabla.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -2), 0.25, color("linea_separadora")),
                                   ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        partes.append(tabla)
    partes += pie
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                      bottomMargin=2 * cm, title=inf.codigo).build(partes)
    return buf.getvalue()


def _guardar_pdf(db, inf) -> None:
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    contenido = pdf(db, inf)
    clave = f"portal_valor/{inf.organization_id}/informes/{inf.id}.pdf"
    file_storage.put_bytes(clave, contenido, "application/pdf", organization_id=inf.organization_id)
    inf.pdf_clave, inf.pdf_sha256 = clave, hashlib.sha256(contenido).hexdigest()


def bytes_del_pdf(db, inf) -> bytes:
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    if not inf.pdf_clave:
        _guardar_pdf(db, inf)
        db.commit()
    return file_storage.get_file_bytes(inf.pdf_clave, organization_id=inf.organization_id)


# ── Ficha ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def ver(inf, con_texto: bool = True) -> dict:
    d = {"codigo": inf.codigo, "periodo": inf.periodo, "estado": inf.estado, "motor": inf.motor,
         "idioma": inf.idioma, "generado_at": comun.iso(inf.generado_at), "publicado_at": comun.iso(inf.publicado_at),
         "enviado_at": comun.iso(inf.enviado_at), "enviados": inf.enviados or 0, "datos": inf.datos or {}}
    if con_texto:
        d["texto"] = inf.texto or ""
    return d


def _informe(db, org: str, codigo: str):
    inf = db.query(I).filter(I.organization_id == org, I.codigo == codigo).first()
    if inf is None:
        raise error(404, "no_encontrado", que="informe")
    return inf


def generar(db, org: str, client_id: str, periodo: str, user_id: Optional[str] = None, *,
            confirmar: bool = True):
    """Crea (o rehace, si está en borrador o retirado: vuelve a borrador) el informe del mes del cliente."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    inf = db.query(I).filter(I.organization_id == org, I.client_id == client_id, I.periodo == periodo).first()
    if inf is not None and inf.estado == "publicado":
        raise error(409, "portal_informe_ya_publicado")
    if inf is not None:
        inf.estado = "borrador"
    else:
        inf = I(organization_id=org, client_id=client_id, periodo=periodo,
                codigo=comun.codigo_nuevo(db, "portal_informe", org))
        db.add(inf)
    usuarios = comun.usuarios_del_cliente(db, org, client_id)
    inf.idioma = idioma_de_salida(db, org_id=org, preferido=usuarios[0].language if usuarios else None)
    inf.datos = datos_del_mes(db, org, client_id, periodo)
    inf.texto, inf.motor = redactar(db, org, inf.datos, inf.idioma)
    inf.generado_at, inf.generado_por = comun.ahora(), user_id
    db.flush()
    _guardar_pdf(db, inf)
    audit_log(db, None, "generate", "portal_informe", inf.id, inf.codigo,
              new_values={"periodo": periodo, "motor": inf.motor}, organization_id=org,
              metadata={"generado_por": user_id or "tarea_programada"})
    if confirmar:
        db.commit()
    return inf


def editar(db, user, codigo: str, texto: str) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    inf = _informe(db, user.organization_id, codigo)
    if inf.estado != "borrador":
        raise error(409, "portal_informe_ya_publicado")
    inf.texto = texto
    _guardar_pdf(db, inf)
    audit_log(db, user, "update", "portal_informe", inf.id, inf.codigo, new_values={"texto": "editado"})
    db.commit()
    return ver(inf)


def _proxima_hora_de_envio(db, org: str) -> datetime:
    zona = zona_horaria(db, org)
    hora = int(comun.ajustes(db, org).PORTAL_INFORME_HORA_ENVIO or 8)
    local = comun.ahora().astimezone(zona)
    cita = local.replace(hour=min(max(hora, 0), 23), minute=0, second=0, microsecond=0)
    if cita <= local:
        cita += timedelta(days=1)
    return cita.astimezone(timezone.utc)


def publicar(db, user, codigo: str) -> dict:
    """Borrador → publicado: lo ve el portal ya y sale por correo a la próxima hora de envío."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    inf = _informe(db, user.organization_id, codigo)
    if inf.estado == "publicado":
        return ver(inf)
    inf.estado, inf.publicado_at, inf.publicado_por = "publicado", comun.ahora(), user.id
    inf.enviar_desde = _proxima_hora_de_envio(db, inf.organization_id)
    if not inf.pdf_clave:
        _guardar_pdf(db, inf)
    comun.avisar(db, inf.organization_id, inf.client_id, "pv.aviso.informe", "valor", periodo=inf.periodo)
    audit_log(db, user, "publish", "portal_informe", inf.id, inf.codigo, new_values={"estado": "publicado"})
    db.commit()
    return ver(inf)


def retirar(db, user, codigo: str) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    inf = _informe(db, user.organization_id, codigo)
    inf.estado = "retirado"
    audit_log(db, user, "retire", "portal_informe", inf.id, inf.codigo, new_values={"estado": "retirado"})
    db.commit()
    return ver(inf)


def listar_del_equipo(db, user, client_id: Optional[str] = None, estado: Optional[str] = None) -> list[dict]:
    """Los informes de las cuentas que la persona ve (las asignadas; con `fde.gestionar`, todas)."""
    org = user.organization_id
    q = db.query(I, Client.name).join(Client, Client.id == I.client_id).filter(I.organization_id == org)
    visibles = clientes_visibles(db, user)
    if visibles is not None:
        q = q.filter(I.client_id.in_(visibles or {""}))
    if client_id:
        q = q.filter(I.client_id == client_id)
    if estado:
        q = q.filter(I.estado == estado)
    return [{**ver(i, con_texto=False), "cliente": n}
            for i, n in q.order_by(I.periodo.desc(), Client.name).limit(500)]


# ── Lado del cliente ────────────────────────────────────────────────────────────────────────────────────────────────
def listar_del_cliente(db, cliente) -> list[dict]:
    client_id = comun.cliente_de(db, cliente)
    filas = db.query(I).filter(I.organization_id == cliente.organization_id, I.client_id == client_id,
                               I.estado == "publicado").order_by(I.periodo.desc()).limit(36).all()
    return [ver(i) for i in filas]


def del_cliente(db, cliente, codigo: str):
    inf = _informe(db, cliente.organization_id, codigo)
    if inf.client_id != comun.cliente_de(db, cliente) or inf.estado != "publicado":
        raise error(404, "no_encontrado", que="informe")
    return inf


# ── Enlace firmado ──────────────────────────────────────────────────────────────────────────────────────────────────
def enlace(db, inf) -> str:
    """URL pública del PDF con un token firmado que caduca a los `PORTAL_INFORME_ENLACE_DIAS` días."""
    from app.core.config import settings
    dias = max(1, int(comun.ajustes(db, inf.organization_id).PORTAL_INFORME_ENLACE_DIAS or 30))
    kid, clave = get_jwt_signing_key()
    token = jwt.encode({"type": _TIPO_DE_ENLACE, "sub": inf.id, "org": inf.organization_id,
                        "sha": inf.pdf_sha256, "exp": comun.ahora() + timedelta(days=dias)},
                       clave, algorithm=ALGORITHM, headers={"kid": kid})
    return f"{settings.BACKEND_URL.rstrip('/')}/api/v1/portal/valor/informe-firmado?token={token}"


def leer_enlace(db, token: str):
    """(informe, bytes) del enlace; 410 si caducó, se retiró o el PDF cambió desde que se firmó."""
    # import tardío: los tests sustituyen `decode_token`
    from app.core.security import decode_token
    # PENDIENTE 162: el `exp` se firmó con el reloj único (`comun.ahora()`) y se mira con él, no con el del sistema.
    datos = decode_token(token or "", verificar_caducidad=False)
    if not datos or datos.get("type") != _TIPO_DE_ENLACE or not datos.get("org"):
        raise error(410, "portal_enlace_caducado")
    if not isinstance(datos.get("exp"), (int, float)) or datos["exp"] <= comun.ahora().timestamp():
        raise error(410, "portal_enlace_caducado")
    # Sin sesión: la empresa es la del enlace firmado (nunca se lee entre empresas).
    with con_empresa(db, datos["org"]):
        inf = db.query(I).filter(I.id == datos.get("sub"), I.organization_id == datos["org"]).first()
    if inf is None or inf.estado != "publicado" or inf.pdf_sha256 != datos.get("sha"):
        raise error(410, "portal_enlace_caducado")
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import file_storage
    return inf, file_storage.get_file_bytes(inf.pdf_clave, organization_id=inf.organization_id)


# ── Destinatarios (los elige el cliente) ────────────────────────────────────────────────────────────────────────────
def destinatarios(db, cliente) -> list[dict]:
    client_id = comun.cliente_de(db, cliente)
    filas = db.query(D).filter(D.organization_id == cliente.organization_id, D.client_id == client_id,
                               D.activo.isnot(False)).order_by(D.email).all()
    return [{"email": d.email, "nombre": d.nombre} for d in filas]


def anadir_destinatario(db, cliente, email: str, nombre: Optional[str]) -> list[dict]:
    comun.exigir(cliente, "can_approve_deliverables")
    client_id = comun.cliente_de(db, cliente)
    email = email.strip().lower()
    fila = db.query(D).filter(D.organization_id == cliente.organization_id, D.client_id == client_id,
                              D.email == email).first()
    if fila is None:
        fila = D(organization_id=cliente.organization_id, client_id=client_id, email=email,
                 creado_por_client_user_id=cliente.id)
        db.add(fila)
    fila.nombre, fila.activo = (nombre or "").strip() or None, True
    db.flush()
    comun.auditar_cliente(db, cliente, "create", "portal_informe_destinatario", fila.id, email)
    db.commit()
    return destinatarios(db, cliente)


def quitar_destinatario(db, cliente, email: str) -> list[dict]:
    comun.exigir(cliente, "can_approve_deliverables")
    fila = db.query(D).filter(D.organization_id == cliente.organization_id, D.email == (email or "").strip().lower(),
                              D.client_id == comun.cliente_de(db, cliente)).first()
    if fila is None:
        raise error(404, "no_encontrado", que="contacto")
    # Baja, no borrado: queda constancia de a quién se enviaron los informes hasta que la retención
    # (`PORTAL_DESTINATARIOS_RETENCION_DIAS`, `purgar_destinatarios`) la borre.
    fila.activo = False
    comun.auditar_cliente(db, cliente, "delete", "portal_informe_destinatario", fila.id, fila.email)
    db.commit()
    return destinatarios(db, cliente)


def purgar_destinatarios(db, org: str) -> int:
    """Retención: borra los destinatarios dados de baja más antiguos que `PORTAL_DESTINATARIOS_RETENCION_DIAS`,
    salvo bloqueo legal (tipo `portal_informe_destinatarios`). No confirma."""
    dias = int(comun.ajustes(db, org).PORTAL_DESTINATARIOS_RETENCION_DIAS or 0)
    if dias <= 0:
        return 0
    return int(db.query(D).filter(D.organization_id == org, D.activo.is_(False),
                                  D.created_at < comun.ahora() - timedelta(days=dias),
                                  ~_condicion_bloqueada("portal_informe_destinatarios", D, bloqueos_activos(db, org)))
               .delete(synchronize_session=False) or 0)


# ── Tarea programada ────────────────────────────────────────────────────────────────────────────────────────────────
def _enviar(db, inf) -> int:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    dias = int(comun.ajustes(db, inf.organization_id).PORTAL_INFORME_ENLACE_DIAS or 30)
    url = enlace(db, inf)
    enviados = 0
    for d in db.query(D).filter(D.organization_id == inf.organization_id, D.client_id == inf.client_id,
                                D.activo.isnot(False)):
        cuerpo = texto("pv.correo.informe.cuerpo", inf.idioma, periodo=inf.periodo, dias=dias, enlace=url)
        if NotificationService.send_email(d.email, texto("pv.correo.informe.asunto", inf.idioma, periodo=inf.periodo),
                                          f"<p>{escape(cuerpo)}</p>"):
            enviados += 1
    inf.enviado_at, inf.enviados = comun.ahora(), enviados
    audit_log(db, None, "send", "portal_informe", inf.id, inf.codigo, new_values={"enviados": enviados},
              organization_id=inf.organization_id, metadata={"tarea": "informe_ejecutivo"})
    return enviados


def tarea_mensual(db, org) -> dict:
    """Una pasada por empresa: prepara los borradores del mes anterior y envía lo publicado pendiente."""
    org_id = getattr(org, "id", org)
    aj = comun.ajustes(db, org_id)
    hoy = comun.hoy()
    preparados = enviados = 0
    if hoy.day >= int(aj.PORTAL_INFORME_DIA_PREPARACION or 3):
        periodo = mes_anterior(hoy)
        hechos = {c for (c,) in db.query(I.client_id).filter(I.organization_id == org_id, I.periodo == periodo)}
        clientes = {c for (c,) in db.query(Project.client_id).filter(Project.organization_id == org_id,
                                                                    Project.client_id.isnot(None)).distinct()}
        activos = {c for (c,) in db.query(Client.id).filter(Client.organization_id == org_id,
                                                           Client.id.in_(clientes - hechos))} if clientes else set()
        for client_id in sorted(activos):
            try:
                generar(db, org_id, client_id, periodo)
                preparados += 1
            except Exception:
                db.rollback()
                logger.warning("informe ejecutivo: no se pudo preparar %s", client_id, exc_info=True)
    pendientes = db.query(I).filter(I.organization_id == org_id, I.estado == "publicado", I.enviado_at.is_(None),
                                    I.enviar_desde <= comun.ahora()).all()
    for inf in pendientes:
        enviados += _enviar(db, inf)
        db.commit()
    return {"preparados": preparados, "enviados": enviados}
