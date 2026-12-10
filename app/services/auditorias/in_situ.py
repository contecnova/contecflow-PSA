"""Auditorías en campo: auditoría in situ desde la autoevaluación (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md
§17.4; BPM `supplier_audit`, paso «Auditoría in situ si hace falta»).

Medido antes: la propuesta (§4.10) y el BPM pedían «autoevaluación → revisión → auditoría in situ si hace falta»,
pero la in situ se creaba a mano desde cero o por un plan, sin enlace con la autoevaluación (F5 §14.9). Ahora:

- **A mano** (`crear`, `auditorias.gestionar`): desde una autoevaluación de proveedor o de cliente ya enviada, en
  revisión o cerrada. Nace con el MISMO formulario (se comprueba en el sitio lo que se declaró: versión congelada de
  la autoevaluación, salvo que se elija otra plantilla), el mismo ámbito (el que apunta a ese proveedor o cliente) y
  el mismo responsable; tipo de la familia del destino (`proveedor` o `cliente`; por defecto el de esa clave o el
  primero activo de la familia), fecha prevista la pedida o hoy + `in_situ_dias` de la empresa, auditor opcional
  (con la independencia y la SoD de siempre). Se hace por DENTRO (no es de un externo). Una sola viva por
  autoevaluación (409 `aud_in_situ_ya_existe`; anulada, se puede volver a crear).
- **Sola** (`si_hace_falta`): si la empresa lo pide (`in_situ_si_rojo`, migración 274), al ENVIAR una autoevaluación
  con semáforo rojo (o una pregunta crítica fallada) se crea igual, sin auditor, con el actor «sistema» en la
  auditoría encadenada, y se avisa al responsable (`aud.aviso.in_situ`).

El enlace queda en `origen_auditoria_id`; las dos fichas se enlazan entre sí (código y título, nunca ids).
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import ORIGEN_MODULO, AudAuditoria, AudTipo
from app.services.auditorias import catalogo
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.auditorias.comun import auditar, auditar_sistema, avisar, org_de, propio
from app.services.auditorias.datos import config, siguiente_codigo
from app.services.auditorias.nucleo import fecha, hoy, iso

#: Ejecutores de fuera cuya autoevaluación puede pedir una auditoría in situ, y la familia de tipo que le toca.
FAMILIA_DEL_DESTINO = {"proveedor": "proveedor", "cliente": "cliente"}
#: Estados de la autoevaluación desde los que se puede pedir (ya respondida).
ESTADOS_DE_ORIGEN = ("enviada", "en_revision", "cerrada")


def _tipo(db: Session, org: str, familia: str, clave: Optional[str]) -> AudTipo:
    catalogo.asegurar_tipos(db, org)
    if clave:
        t = catalogo.tipo(db, org, clave)
        if t is None or not t.activo or t.familia != familia:
            raise error(422, "aud_tipo_desconocido", tipo=clave)
        return t
    t = catalogo.tipo(db, org, familia)
    if t is not None and t.activo and t.familia == familia:
        return t
    t = db.query(AudTipo).filter(AudTipo.organization_id == org, AudTipo.familia == familia,
                                 AudTipo.activo.is_(True)).order_by(AudTipo.orden, AudTipo.clave).first()
    if t is None:
        raise error(422, "aud_tipo_desconocido", tipo=familia)
    return t


def _viva(db: Session, origen: AudAuditoria) -> Optional[AudAuditoria]:
    return db.query(AudAuditoria).filter(AudAuditoria.organization_id == origen.organization_id,
                                         AudAuditoria.origen_auditoria_id == origen.id,
                                         AudAuditoria.estado != "anulada").first()


def _comprobar_origen(db: Session, origen: AudAuditoria) -> str:
    if origen.origen != ORIGEN_MODULO or origen.ejecutor_externo not in FAMILIA_DEL_DESTINO:
        raise error(409, "aud_in_situ_no_aplica")
    if origen.estado not in ESTADOS_DE_ORIGEN:
        raise error(409, "aud_estado_no_permite", estado=origen.estado)
    if _viva(db, origen) is not None:
        raise error(409, "aud_in_situ_ya_existe")
    return FAMILIA_DEL_DESTINO[origen.ejecutor_externo]


def _nueva(db: Session, origen: AudAuditoria, t: AudTipo, datos: dict, creado_por: Optional[str]) -> AudAuditoria:
    """La auditoría in situ (sin confirmar). Version: la pedida, la de la plantilla pedida o la de la autoevaluación."""
    from app.services.auditorias.ejecucion import _version_para
    from app.services.textos_de_salida import texto_para
    org = origen.organization_id
    if datos.get("version_id") or datos.get("plantilla_id"):
        version_id = _version_para(db, org, datos, t).id
    else:
        version_id = origen.version_id or _version_para(db, org, {}, t).id
    prevista = fecha(datos.get("fecha_prevista"), "fecha_prevista") if datos.get("fecha_prevista") else \
        hoy() + timedelta(days=int(config(db, org).in_situ_dias or 0))
    titulo = (datos.get("titulo") or "").strip()[:300] or texto_para(
        db, "auditoria.in_situ_titulo", user_id=origen.responsable_id, org_id=org,
        titulo=origen.titulo or origen.codigo)[:300]
    return AudAuditoria(organization_id=org, origen=ORIGEN_MODULO, codigo=siguiente_codigo(db, AudAuditoria, org, "AUD"),
                        tipo=t.clave, version_id=version_id, estado="planificada", titulo=titulo,
                        ambito_id=origen.ambito_id, responsable_id=origen.responsable_id or creado_por,
                        creado_por=creado_por, idioma=origen.idioma or IDIOMA_DE_RESPALDO, fecha_prevista=prevista,
                        origen_auditoria_id=origen.id)


def crear(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    """A mano, desde la ficha de la autoevaluación (auditorias.gestionar)."""
    from app.services.auditorias import ejecucion
    origen = propio(db, AudAuditoria, auditoria_id, usuario, "auditoria")
    familia = _comprobar_origen(db, origen)
    t = _tipo(db, org_de(usuario), familia, datos.get("tipo"))
    a = _nueva(db, origen, t, datos, usuario.id)
    db.add(a)
    db.flush()
    cambios = {k: datos[k] for k in ("auditor_usuario_id", "equipo", "ventana_hasta") if datos.get(k)}
    if cambios:
        ejecucion._aplicar(db, usuario, a, cambios)
        ejecucion._comprobar_independencia(db, usuario, a)
    auditar(db, usuario, "CREATE", "auditoria", a.id, a.codigo,
            despues={"tipo": a.tipo, "estado": a.estado, "auditor": a.auditor_usuario_id,
                     "fecha_prevista": iso(a.fecha_prevista), "in_situ_de": origen.codigo})
    if a.auditor_usuario_id:
        avisar(db, a.auditor_usuario_id, "asignada", a.codigo, a.id, ejecucion.URL.format(id=a.id),
               fecha=iso(a.fecha_prevista) or "—")
    db.commit()
    return ejecucion.ficha(db, usuario, a.id)


def si_hace_falta(db: Session, origen: AudAuditoria) -> Optional[AudAuditoria]:
    """Sola, al enviar una autoevaluación en rojo, si la empresa lo pide. Sin commit (va con el envío). Nunca rompe el
    envío: si no hay tipo de la familia, no se crea y queda en el registro."""
    if origen.ejecutor_externo not in FAMILIA_DEL_DESTINO or not config(db, origen.organization_id).in_situ_si_rojo:
        return None
    if origen.semaforo != "rojo" or _viva(db, origen) is not None:
        return None
    from app.services.auditorias.ejecucion import URL
    try:
        t = _tipo(db, origen.organization_id, FAMILIA_DEL_DESTINO[origen.ejecutor_externo], None)
    except Exception:  # noqa: BLE001 - sin tipo de la familia: el envío sigue; queda constancia
        logging.getLogger(__name__).info("auditoria in situ: sin tipo de la familia; no se crea", exc_info=True)
        auditar_sistema(db, origen.organization_id, "SKIP", "auditoria_in_situ", origen.id, origen.codigo,
                        despues={"motivo": "aud_tipo_desconocido"})
        return None
    a = _nueva(db, origen, t, {}, None)
    db.add(a)
    db.flush()
    auditar_sistema(db, origen.organization_id, "CREATE", "auditoria", a.id, a.codigo,
                    despues={"tipo": a.tipo, "estado": a.estado, "fecha_prevista": iso(a.fecha_prevista),
                             "in_situ_de": origen.codigo, "motivo": "semaforo_rojo"})
    for uid in {a.responsable_id, origen.creado_por} - {None}:
        avisar(db, uid, "in_situ", a.codigo, a.id, URL.format(id=a.id), origen=origen.codigo,
               fecha=iso(a.fecha_prevista) or "—")
    return a
