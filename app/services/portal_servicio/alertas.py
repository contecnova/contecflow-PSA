"""Centro de alertas del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md §2).

Circuito obligatorio: **borrador → revisión → aprobada → publicada → caducada o retirada**. Nada llega al portal sin
aprobar:

- `enviar` pasa el borrador a revisión y abre la solicitud del motor común (`approval_engine.fuentes.abrir`, tipo
  `portal_alerta`) si la empresa tiene un flujo para ese tipo; la decisión final vuelve aquí (`aplicar_decision`).
  Sin flujo, decide en esta pantalla quien tiene `portal.alertas.aprobar` (`decidir`).
- SoD en los dos caminos: quien redactó o envió la alerta no la aprueba (`sod_no_puedes_aprobar_lo_tuyo`).
- `publicar` exige `aprobada`, resuelve los destinatarios (`alertas_destinos.resolver`), crea un acuse por usuario
  del portal, le avisa (campana `notifications` y push de la PWA), avisa a las herramientas del cliente (Teams,
  Slack o webhook) y asigna la formación asociada (curso de la alerta o reglas `alerta`).
- En el portal: banner si es crítica y está sin leer, campana y sección «Alertas» con las vigentes y el historial;
  cada usuario marca «leída» y, si se pide, «medida aplicada».
- Seguimiento en el back por cliente y persona, con reenvío a quien no la ha leído.

Cada cambio de estado deja rastro en la cadena HMAC. Acuses: dato personal con retención
(`PORTAL_ALERTAS_ACUSES_RETENCION_DIAS`) y bloqueo legal (tipo `portal_alerta_acuses`).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, or_

from app.core.codigos_de_error import error
from app.models.portal_alertas import (ESTADOS_DE_ALERTA, FUENTES_DE_ALERTA, GRAVEDADES, MODOS_DE_DESTINO,
                                       TIPOS_DE_ALERTA, AcuseDeAlerta, AlertaDelPortal)
from app.services.portal_servicio import alertas_destinos as destinos
from app.services.portal_servicio import comun
from app.core.constantes import MAX_EXPORTACION_POR_PETICION
from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
from app.models.billing_reports import ApprovalRequest
from app.models.client_portal import ClientUser
from app.models.training import Course
from app.models.user import User
from app.services.approval_engine._base import exigir_que_no_sea_suyo
from app.services.portal_servicio import formacion_asignar, integraciones

TIPO_DE_APROBACION = "portal_alerta"
IDIOMAS_DEL_PORTAL = ("es", "en", "fr", "de", "pt", "it", "pl", "zh")
_EDITABLES = ("tipo", "gravedad", "idioma", "titulo", "cuerpo", "pasos", "enlaces", "fuente", "fuente_ref",
              "fuente_url", "vigente_desde", "vigente_hasta", "pide_medida", "destino", "curso_id")


# ── Lectura ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _alerta(db, org: str, codigo: str) -> AlertaDelPortal:
    a = db.query(AlertaDelPortal).filter(AlertaDelPortal.organization_id == org,
                                         # el enlace de la ficha (`__ficha__`) trae el id; la pantalla, el código
                                         or_(AlertaDelPortal.codigo == codigo, AlertaDelPortal.id == codigo)).first()
    if a is None:
        raise error(404, "no_encontrado", que="alerta")
    return a


def _cuentas(db, org: str, ids: list[str]) -> dict:
    if not ids:
        return {}
    filas = (db.query(AcuseDeAlerta.alerta_id, func.count(AcuseDeAlerta.id), func.count(AcuseDeAlerta.leida_at),
                      func.count(AcuseDeAlerta.aplicada_at))
             .filter(AcuseDeAlerta.organization_id == org, AcuseDeAlerta.alerta_id.in_(ids))
             .group_by(AcuseDeAlerta.alerta_id).all())
    return {i: {"destinatarios": t, "leidas": lei, "aplicadas": apl} for i, t, lei, apl in filas}


def _curso(db, org: str, curso_id: Optional[str]) -> Optional[dict]:
    if not curso_id:
        return None
    c = db.query(Course).filter(Course.organization_id == org, Course.id == curso_id).first()
    return {"codigo": c.codigo, "titulo": c.title} if c else None


def publica(a: AlertaDelPortal, cuentas: Optional[dict] = None) -> dict:
    c = cuentas or {"destinatarios": 0, "leidas": 0, "aplicadas": 0}
    total = c["destinatarios"]
    return {
        "codigo": a.codigo, "tipo": a.tipo, "gravedad": a.gravedad, "idioma": a.idioma, "titulo": a.titulo,
        "estado": a.estado, "fuente": a.fuente, "fuente_ref": a.fuente_ref, "automatica": bool(a.automatica),
        "pide_medida": bool(a.pide_medida), "vigente_desde": comun.iso(a.vigente_desde),
        "vigente_hasta": comun.iso(a.vigente_hasta), "creada": comun.iso(a.created_at),
        "publicada": comun.iso(a.publicado_at), "destinatarios": total, "leidas": c["leidas"],
        "aplicadas": c["aplicadas"], "pct_leidas": round(100 * c["leidas"] / total) if total else None,
        "pct_aplicadas": round(100 * c["aplicadas"] / total) if total and a.pide_medida else None,
        "en_bandeja": bool(a.approval_request_id) and a.estado == "revision",
    }


def listar(db, org: str, estado: Optional[str] = None, tipo: Optional[str] = None) -> list[dict]:
    q = db.query(AlertaDelPortal).filter(AlertaDelPortal.organization_id == org)
    if estado:
        q = q.filter(AlertaDelPortal.estado == estado)
    if tipo:
        q = q.filter(AlertaDelPortal.tipo == tipo)
    filas = q.order_by(AlertaDelPortal.created_at.desc()).limit(500).all()
    cuentas = _cuentas(db, org, [a.id for a in filas])
    return [publica(a, cuentas.get(a.id)) for a in filas]


def pendientes(db, org: str, user) -> list[dict]:
    """Bandeja del que aprueba: en revisión sin solicitud del motor y que no redactó ni envió él."""
    filas = (db.query(AlertaDelPortal).filter(AlertaDelPortal.organization_id == org,
                                              AlertaDelPortal.estado == "revision")
             .order_by(AlertaDelPortal.enviado_at).limit(200).all())
    return [{**publica(a), "puede_decidir": _puede_decidir(a, user)} for a in filas]


def _puede_decidir(a: AlertaDelPortal, user) -> bool:
    return a.estado == "revision" and not a.approval_request_id and user.id not in (a.creado_por, a.enviado_por)


def _nombres_de_usuarios(db, ids) -> dict:
    ids = [i for i in ids if i]
    if not ids:
        return {}
    return {u.id: u.full_name for u in db.query(User).filter(User.id.in_(ids))}


def ver(db, org: str, codigo: str, user=None) -> dict:
    a = _alerta(db, org, codigo)
    nombres = _nombres_de_usuarios(db, [a.creado_por, a.enviado_por, a.aprobado_por, a.publicado_por, a.retirado_por])
    d = publica(a, _cuentas(db, org, [a.id]).get(a.id))
    d.update({
        "cuerpo": a.cuerpo, "pasos": a.pasos, "enlaces": a.enlaces or [], "fuente_url": a.fuente_url,
        "traducciones": a.traducciones or {}, "idiomas_traducidos": sorted((a.traducciones or {}).keys()),
        "destino": dict(a.destino or {"modo": "todos"}), "destino_legible": destinos.describir(db, org, a.destino),
        "propuesta": a.propuesta, "curso": _curso(db, org, a.curso_id), "nota_aprobacion": a.nota_aprobacion,
        "motivo_retirada": a.motivo_retirada,
        "circuito": [
            {"paso": "borrador", "quien": nombres.get(a.creado_por), "cuando": comun.iso(a.created_at)},
            {"paso": "revision", "quien": nombres.get(a.enviado_por), "cuando": comun.iso(a.enviado_at)},
            {"paso": "aprobada", "quien": nombres.get(a.aprobado_por), "cuando": comun.iso(a.aprobado_at)},
            {"paso": "publicada", "quien": nombres.get(a.publicado_por), "cuando": comun.iso(a.publicado_at)},
            {"paso": "retirada", "quien": nombres.get(a.retirado_por), "cuando": comun.iso(a.retirado_at)},
        ],
        "puede_decidir": bool(user) and _puede_decidir(a, user),
    })
    return d


def seguimiento(db, org: str, codigo: str) -> dict:
    """Lectura y aplicación por cliente y por persona (back)."""
    a = _alerta(db, org, codigo)
    filas = (db.query(AcuseDeAlerta, ClientUser.full_name, ClientUser.email)
             .join(ClientUser, ClientUser.id == AcuseDeAlerta.client_user_id)
             .filter(AcuseDeAlerta.organization_id == org, AcuseDeAlerta.alerta_id == a.id)
             .order_by(ClientUser.full_name).all())
    refs = comun.refs_clientes(db, org, {ac.client_id for ac, _n, _e in filas})
    por_cliente: dict[str, dict] = {}
    personas = []
    for ac, nombre, correo in filas:
        c = por_cliente.setdefault(ac.client_id, {"cliente": refs.get(ac.client_id), "destinatarios": 0,
                                                  "leidas": 0, "aplicadas": 0, "clave": ac.client_id})
        c["destinatarios"] += 1
        c["leidas"] += 1 if ac.leida_at else 0
        c["aplicadas"] += 1 if ac.aplicada_at else 0
        personas.append({"nombre": nombre, "correo": correo, "cliente": refs.get(ac.client_id),
                         "avisada": comun.iso(ac.avisado_at), "leida": comun.iso(ac.leida_at),
                         "aplicada": comun.iso(ac.aplicada_at), "nota": ac.nota, "reenvios": ac.reenvios})
    clientes = sorted(por_cliente.values(), key=lambda c: (c["cliente"] or {}).get("nombre") or "")
    for c in clientes:
        c["pct_leidas"] = round(100 * c["leidas"] / c["destinatarios"]) if c["destinatarios"] else None
        c["pct_aplicadas"] = round(100 * c["aplicadas"] / c["destinatarios"]) if c["destinatarios"] else None
    return {"codigo": a.codigo, "pide_medida": bool(a.pide_medida), "clientes": clientes, "personas": personas}


# ── Redacción y circuito ───────────────────────────────────────────────────────────────────────────────────────────

def _validar(datos: dict) -> dict:
    if "tipo" in datos and datos["tipo"] not in TIPOS_DE_ALERTA:
        raise error(422, "valor_no_valido", valor=datos["tipo"])
    if "gravedad" in datos and datos["gravedad"] not in GRAVEDADES:
        raise error(422, "valor_no_valido", valor=datos["gravedad"])
    if "fuente" in datos and datos["fuente"] not in FUENTES_DE_ALERTA:
        raise error(422, "valor_no_valido", valor=datos["fuente"])
    if "idioma" in datos and datos["idioma"] not in IDIOMAS_DEL_PORTAL:
        raise error(422, "valor_no_valido", valor=datos["idioma"])
    destino = datos.get("destino")
    if destino is not None and (destino.get("modo") or "todos") not in MODOS_DE_DESTINO:
        raise error(422, "valor_no_valido", valor=destino.get("modo"))
    if datos.get("vigente_desde") and datos.get("vigente_hasta") and datos["vigente_hasta"] < datos["vigente_desde"]:
        raise error(422, "valor_no_valido", valor="vigente_hasta")
    return {k: v for k, v in datos.items() if k in _EDITABLES}


def _curso_id(db, org: str, curso_codigo: Optional[str]) -> Optional[str]:
    if not curso_codigo:
        return None
    c = db.query(Course.id).filter(Course.organization_id == org, Course.codigo == curso_codigo).first()
    if c is None:
        raise error(404, "no_encontrado", que="curso")
    return c[0]


def crear(db, user, datos: dict, *, automatica: bool = False, propuesta: Optional[dict] = None) -> dict:
    org = user.organization_id if user is not None else datos.pop("_org")
    datos = dict(datos)
    curso = datos.pop("curso", None)
    limpio = _validar(datos)
    if curso:
        limpio["curso_id"] = _curso_id(db, org, curso)
    a = AlertaDelPortal(organization_id=org, codigo=comun.codigo_nuevo(db, "portal_alerta", org),
                        creado_por=getattr(user, "id", None), automatica=automatica, propuesta=propuesta,
                        estado="borrador", **{"destino": {"modo": "todos"}, **limpio})
    db.add(a)
    db.flush()
    comun.auditar(db, user, "create", "portal_alerta", a.id, a.codigo,
                  {"tipo": a.tipo, "gravedad": a.gravedad, "automatica": automatica, "estado": "borrador"})
    if user is None:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, None, "create", "portal_alerta", a.id, a.codigo, new_values={"automatica": True},
                  organization_id=org, user_name="fuente automática")
    db.commit()
    return ver(db, org, a.codigo, user)


def editar(db, user, codigo: str, datos: dict) -> dict:
    a = _alerta(db, user.organization_id, codigo)
    if a.estado != "borrador":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    datos = dict(datos)
    if "curso" in datos:
        a.curso_id = _curso_id(db, user.organization_id, datos.pop("curso"))
    limpio = _validar(datos)
    antes = {k: getattr(a, k) for k in limpio}
    cambio_de_texto = any(k in limpio for k in ("titulo", "cuerpo", "pasos", "idioma"))
    for k, v in limpio.items():
        setattr(a, k, v)
    if cambio_de_texto and a.traducciones:
        a.traducciones = {}   # las traducciones eran del texto anterior
    comun.auditar(db, user, "update", "portal_alerta", a.id, a.codigo,
                  {k: str(v) for k, v in limpio.items()}, {k: str(v) for k, v in antes.items()})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def traducir(db, user, codigo: str) -> dict:
    """Traducción asistida a los 8 idiomas del portal (servicio de traducción común; editable después)."""
    # import tardío: los tests sustituyen `traducir`
    from app.services.traduccion.servicio import traducir as _traducir
    a = _alerta(db, user.organization_id, codigo)
    if a.estado != "borrador":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    textos = [a.titulo or "", a.cuerpo or "", a.pasos or ""]
    salida = dict(a.traducciones or {})
    hechas = 0
    for idioma in IDIOMAS_DEL_PORTAL:
        if idioma == a.idioma:
            continue
        res = _traducir(db, user.organization_id, textos, idioma, canal="portal", origen=a.idioma, user_id=user.id)
        if all(r.texto for r, t in zip(res, textos, strict=False) if t):
            salida[idioma] = {"titulo": res[0].texto or "", "cuerpo": res[1].texto or "", "pasos": res[2].texto or ""}
            hechas += 1
    a.traducciones = salida
    comun.auditar(db, user, "translate", "portal_alerta", a.id, a.codigo, {"idiomas": sorted(salida)})
    db.commit()
    d = ver(db, user.organization_id, codigo, user)
    d["traducidas_ahora"] = hechas
    return d


def guardar_traduccion(db, user, codigo: str, idioma: str, titulo: str, cuerpo: Optional[str],
                       pasos: Optional[str]) -> dict:
    a = _alerta(db, user.organization_id, codigo)
    if a.estado != "borrador":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    if idioma not in IDIOMAS_DEL_PORTAL:
        raise error(422, "valor_no_valido", valor=idioma)
    t = dict(a.traducciones or {})
    t[idioma] = {"titulo": titulo, "cuerpo": cuerpo or "", "pasos": pasos or ""}
    a.traducciones = t
    comun.auditar(db, user, "translate", "portal_alerta", a.id, a.codigo, {"idioma": idioma, "manual": True})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def enviar(db, user, codigo: str) -> dict:
    """Borrador → revisión; abre la solicitud del motor común si hay flujo y avisa a quien aprueba."""
    # import tardío: ciclo con app.services.approval_engine.fuentes
    from app.services.approval_engine.fuentes import abrir
    org = user.organization_id
    a = _alerta(db, org, codigo)
    if a.estado != "borrador":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    if not destinos.resolver(db, org, a.destino):
        raise error(409, "portal_alerta_sin_destinatarios")
    a.estado, a.enviado_por, a.enviado_at, a.nota_aprobacion = "revision", user.id, comun.ahora(), None
    db.flush()
    comun.auditar(db, user, "submit", "portal_alerta", a.id, a.codigo, {"estado": "revision"})
    db.commit()
    abrir(db, TIPO_DE_APROBACION, a.id, f"{a.codigo} · {a.titulo}", user.id,
          contexto={"tipo": a.tipo, "gravedad": a.gravedad})
    req = (db.query(ApprovalRequest.id).filter(ApprovalRequest.organization_id == org,
                                               ApprovalRequest.entity_type == TIPO_DE_APROBACION,
                                               ApprovalRequest.entity_id == a.id,
                                               ApprovalRequest.status == "pending").first())
    a = _alerta(db, org, codigo)
    if req:
        a.approval_request_id = req[0]
    else:
        comun.avisar_equipo(db, org, "portal.alertas.aprobar", "ps.aviso.alerta_por_aprobar",
                            f"/portal-alertas?alerta={a.codigo}", codigo=a.codigo, titulo=a.titulo)
    db.commit()
    return ver(db, org, codigo, user)


def _aprobar_o_rechazar(db, actor, a: AlertaDelPortal, aprobado: bool, nota: Optional[str]) -> None:
    if actor is not None:
        # SoD: quien redactó o envió la alerta no la aprueba (registra la infracción con la regla de la empresa).
        for autor in {a.creado_por, a.enviado_por} - {None}:
            exigir_que_no_sea_suyo(db, autor, actor, "portal_alerta", a.id)
    if aprobado:
        a.estado, a.aprobado_por, a.aprobado_at = "aprobada", getattr(actor, "id", None), comun.ahora()
    else:
        a.estado = "borrador"
    a.nota_aprobacion = (nota or None) and nota[:2000]
    comun.auditar(db, actor, "approve" if aprobado else "reject", "portal_alerta", a.id, a.codigo,
                  {"estado": a.estado, "nota": a.nota_aprobacion})


def decidir(db, user, codigo: str, aprobar: bool, nota: Optional[str]) -> dict:
    """Decisión sin flujo del motor (`portal.alertas.aprobar`), con SoD."""
    a = _alerta(db, user.organization_id, codigo)
    if a.estado != "revision":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    if a.approval_request_id:
        raise error(409, "portal_alerta_en_bandeja")
    _aprobar_o_rechazar(db, user, a, aprobar, nota)
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def aplicar_decision(db, req, aprobado: bool, nota: Optional[str], actor) -> None:
    """Decisión final de la bandeja de aprobaciones (`approval_engine.fuentes._APLICAR['portal_alerta']`)."""
    a = db.query(AlertaDelPortal).filter(AlertaDelPortal.id == req.entity_id).first()
    if a is None or a.estado != "revision":
        return
    _aprobar_o_rechazar(db, actor, a, aprobado, nota)
    a.approval_request_id = None
    db.commit()


def publicar(db, user, codigo: str) -> dict:
    """Aprobada → publicada: acuses, avisos, herramientas del cliente y formación asociada."""
    org = user.organization_id
    a = _alerta(db, org, codigo)
    if a.estado != "aprobada":
        raise error(409, "portal_alerta_sin_aprobar")
    quienes = destinos.resolver(db, org, a.destino)
    if not quienes:
        raise error(409, "portal_alerta_sin_destinatarios")
    ahora = comun.ahora()
    a.estado, a.publicado_por, a.publicado_at = "publicada", user.id, ahora
    a.vigente_desde = a.vigente_desde or ahora
    existentes = {u for (u,) in db.query(AcuseDeAlerta.client_user_id).filter(AcuseDeAlerta.alerta_id == a.id)}
    for cu_id, client_id in quienes.items():
        if cu_id not in existentes:
            db.add(AcuseDeAlerta(organization_id=org, alerta_id=a.id, client_id=client_id, client_user_id=cu_id,
                                 avisado_at=ahora))
    db.flush()
    _avisar(db, org, a, list(quienes))
    clientes = sorted(set(quienes.values()))
    for client_id in clientes:
        integraciones.notificar(db, org, client_id, "alerta", titulo=f"{a.codigo} · {a.titulo}",
                                resumen=(a.cuerpo or "")[:300], gravedad=a.gravedad)
    formacion_asignar.por_alerta(db, user, a, clientes)
    comun.auditar(db, user, "publish", "portal_alerta", a.id, a.codigo,
                  {"estado": "publicada", "destinatarios": len(quienes), "clientes": len(clientes)})
    db.commit()
    return ver(db, org, codigo, user)


def _avisar(db, org: str, a: AlertaDelPortal, usuarios: list[str]) -> int:
    n = 0
    for i in range(0, len(usuarios), 500):
        for cu in db.query(ClientUser).filter(ClientUser.id.in_(usuarios[i:i + 500])):
            comun.avisar_usuario(db, org, cu, f"ps.aviso.alerta_{a.gravedad}", "alertas",
                                 titulo=texto_en(a, cu.language)["titulo"])
            n += 1
    return n


def retirar(db, user, codigo: str, motivo: Optional[str]) -> dict:
    a = _alerta(db, user.organization_id, codigo)
    if a.estado in ("retirada", "caducada"):
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    antes = a.estado
    a.estado, a.retirado_por, a.retirado_at = "retirada", user.id, comun.ahora()
    a.motivo_retirada = (motivo or None) and motivo[:500]
    if a.approval_request_id:
        req = db.query(ApprovalRequest).filter(ApprovalRequest.id == a.approval_request_id).first()
        if req is not None and req.status == "pending":
            req.status, req.final_decision, req.completed_at = "cancelled", "cancelled", comun.ahora()
        a.approval_request_id = None
    comun.auditar(db, user, "withdraw", "portal_alerta", a.id, a.codigo,
                  {"estado": "retirada", "motivo": a.motivo_retirada}, {"estado": antes})
    db.commit()
    return ver(db, user.organization_id, codigo, user)


def reenviar(db, user, codigo: str, client_id: Optional[str] = None) -> dict:
    """Vuelve a avisar a quien aún no la ha leído (de un cliente o de todos)."""
    org = getattr(user, "organization_id", None)
    a = _alerta(db, org, codigo)
    if a.estado != "publicada":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    n = _reenviar(db, org, a, client_id)
    comun.auditar(db, user, "resend", "portal_alerta", a.id, a.codigo, {"reenviados": n, "cliente": client_id})
    db.commit()
    return {"codigo": a.codigo, "reenviados": n}


def _reenviar(db, org: str, a: AlertaDelPortal, client_id: Optional[str] = None) -> int:
    q = db.query(AcuseDeAlerta, ClientUser).join(ClientUser, ClientUser.id == AcuseDeAlerta.client_user_id).filter(
        AcuseDeAlerta.organization_id == org, AcuseDeAlerta.alerta_id == a.id, AcuseDeAlerta.leida_at.is_(None),
        ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None))
    if client_id:
        q = q.filter(AcuseDeAlerta.client_id == client_id)
    n = 0
    for ac, cu in q.limit(MAX_EXPORTACION_POR_PETICION).all():
        comun.avisar_usuario(db, org, cu, "ps.aviso.alerta_recordatorio", "alertas",
                             titulo=texto_en(a, cu.language)["titulo"])
        ac.reenvios = (ac.reenvios or 0) + 1
        ac.reenviada_at = comun.ahora()
        n += 1
    return n


# ── Portal ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def texto_en(a: AlertaDelPortal, idioma: Optional[str]) -> dict:
    """Título, cuerpo y pasos en el idioma del lector (su traducción o, si no la hay, el original)."""
    t = (a.traducciones or {}).get((idioma or "")[:2]) if idioma and idioma[:2] != a.idioma else None
    if t and t.get("titulo"):
        return {"titulo": t["titulo"], "cuerpo": t.get("cuerpo") or a.cuerpo, "pasos": t.get("pasos") or a.pasos,
                "traducida": True}
    return {"titulo": a.titulo, "cuerpo": a.cuerpo, "pasos": a.pasos, "traducida": False}


def _vigente(a: AlertaDelPortal, ahora: datetime) -> bool:
    hasta = a.vigente_hasta
    if hasta is not None and hasta.tzinfo is None:
        hasta = hasta.replace(tzinfo=timezone.utc)
    return a.estado == "publicada" and (hasta is None or hasta >= ahora)


def del_cliente(db, cliente) -> dict:
    """Las alertas del usuario del portal: vigentes primero (críticas sin leer arriba) y el historial."""
    idioma = getattr(cliente, "language", None)
    filas = (db.query(AlertaDelPortal, AcuseDeAlerta)
             .join(AcuseDeAlerta, AcuseDeAlerta.alerta_id == AlertaDelPortal.id)
             .filter(AcuseDeAlerta.organization_id == cliente.organization_id,
                     AcuseDeAlerta.client_user_id == cliente.id,
                     AlertaDelPortal.estado.in_(("publicada", "caducada", "retirada")))
             .order_by(AlertaDelPortal.publicado_at.desc()).limit(500).all())
    ahora = comun.ahora()
    vigentes, historial = [], []
    for a, ac in filas:
        d = {"codigo": a.codigo, "tipo": a.tipo, "gravedad": a.gravedad, **texto_en(a, idioma),
             "enlaces": a.enlaces or [], "fuente": a.fuente, "fuente_ref": a.fuente_ref, "fuente_url": a.fuente_url,
             "publicada": comun.iso(a.publicado_at), "vigente_hasta": comun.iso(a.vigente_hasta),
             "pide_medida": bool(a.pide_medida), "leida": comun.iso(ac.leida_at),
             "aplicada": comun.iso(ac.aplicada_at), "estado": a.estado, "curso": _curso(db, a.organization_id,
                                                                                        a.curso_id)}
        (vigentes if _vigente(a, ahora) else historial).append(d)
    orden = {"critica": 0, "aviso": 1, "info": 2}
    vigentes.sort(key=lambda d: (d["leida"] is not None, orden.get(d["gravedad"], 3)))
    return {"vigentes": vigentes, "historial": historial,
            "sin_leer": sum(1 for d in vigentes if not d["leida"])}


def banner(db, cliente) -> list[dict]:
    """Críticas vigentes sin leer (banner del portal)."""
    datos = del_cliente(db, cliente)
    return [{"codigo": d["codigo"], "titulo": d["titulo"]} for d in datos["vigentes"]
            if d["gravedad"] == "critica" and not d["leida"]]


def marcar(db, cliente, codigo: str, accion: str, nota: Optional[str] = None) -> dict:
    """Acuse del usuario del portal: `leida` o `aplicada` (la segunda implica la primera)."""
    a = _alerta(db, cliente.organization_id, codigo)
    ac = db.query(AcuseDeAlerta).filter(AcuseDeAlerta.alerta_id == a.id,
                                        AcuseDeAlerta.client_user_id == cliente.id).first()
    if ac is None:
        raise error(404, "no_encontrado", que="alerta")
    if accion not in ("leida", "aplicada"):
        raise error(422, "valor_no_valido", valor=accion)
    if accion == "aplicada" and not a.pide_medida:
        raise error(409, "estado_no_valido_valor", estado="sin_medida")
    ahora = comun.ahora()
    ac.leida_at = ac.leida_at or ahora
    if accion == "aplicada":
        ac.aplicada_at = ac.aplicada_at or ahora
        ac.nota = (nota or None) and nota[:500]
    comun.auditar_cliente(db, cliente, f"alert_{accion}", "portal_alerta", a.id, a.codigo)
    db.commit()
    return {"codigo": a.codigo, "leida": comun.iso(ac.leida_at), "aplicada": comun.iso(ac.aplicada_at)}


# ── Trabajo de fondo ───────────────────────────────────────────────────────────────────────────────────────────────

def caducar(db, org: str) -> int:
    ahora = comun.ahora()
    filas = db.query(AlertaDelPortal).filter(AlertaDelPortal.organization_id == org,
                                             AlertaDelPortal.estado == "publicada",
                                             AlertaDelPortal.vigente_hasta.isnot(None),
                                             AlertaDelPortal.vigente_hasta < ahora).all()
    for a in filas:
        a.estado = "caducada"
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, None, "expire", "portal_alerta", a.id, a.codigo, new_values={"estado": "caducada"},
                  organization_id=org, user_name="sistema")
    return len(filas)


def reenvio_automatico(db, org: str) -> int:
    """Críticas publicadas hace `PORTAL_ALERTAS_REENVIO_DIAS` días: un reenvío a quien no las ha leído."""
    dias = int(comun.ajustes(db, org).PORTAL_ALERTAS_REENVIO_DIAS or 0)
    if dias <= 0:
        return 0
    limite = comun.ahora() - timedelta(days=dias)
    ya = {i for (i,) in db.query(AcuseDeAlerta.alerta_id).filter(AcuseDeAlerta.organization_id == org,
                                                                 AcuseDeAlerta.reenvios > 0).distinct()}
    n = 0
    for a in db.query(AlertaDelPortal).filter(AlertaDelPortal.organization_id == org,
                                              AlertaDelPortal.estado == "publicada",
                                              AlertaDelPortal.gravedad == "critica",
                                              AlertaDelPortal.publicado_at < limite).limit(100):
        if a.id not in ya:
            n += _reenviar(db, org, a)
    return n


def purgar_acuses(db, org: str) -> int:
    """Retención: borra los acuses de alertas caducadas o retiradas hace más de `PORTAL_ALERTAS_ACUSES_RETENCION_DIAS`."""
    dias = int(comun.ajustes(db, org).PORTAL_ALERTAS_ACUSES_RETENCION_DIAS or 0)
    if dias <= 0:
        return 0
    limite = comun.ahora() - timedelta(days=dias)
    viejas = db.query(AlertaDelPortal.id).filter(
        AlertaDelPortal.organization_id == org, AlertaDelPortal.estado.in_(("caducada", "retirada")),
        func.coalesce(AlertaDelPortal.vigente_hasta, AlertaDelPortal.retirado_at, AlertaDelPortal.updated_at) < limite)
    return int(db.query(AcuseDeAlerta).filter(
        AcuseDeAlerta.organization_id == org, AcuseDeAlerta.alerta_id.in_(viejas),
        ~_condicion_bloqueada("portal_alerta_acuses", AcuseDeAlerta, bloqueos_activos(db, org)))
        .delete(synchronize_session=False) or 0)


ESTADOS = ESTADOS_DE_ALERTA
