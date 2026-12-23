"""Integración con las herramientas del cliente (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.5).

- **Avisos a Teams, Slack o su webhook** (`portal_integraciones`): el administrador del cliente da de alta la URL
  (guardada cifrada) y los eventos que quiere (`alerta`, `formacion`, `peticion`, `informe`). El envío va por la
  entrega saliente común (`app/services/entrega_saliente.py`: URL validada contra SSRF, sin lanzar); el webhook
  lleva firma HMAC-SHA256 (`X-Contecflow-Firma`) con su secreto.
- **API y exportación a su BI** (`portal_api_claves`): claves que solo se enseñan al crearlas (se guarda el hash) y
  abren `GET /portal/servicio/exportar` (JSON o CSV) sin sesión, con la cabecera `X-Api-Key`.
- La sincronización con su Jira o ServiceNow usa los conectores del marketplace del back (no se duplica aquí).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
from typing import Optional

from app.core.codigos_de_error import error
from app.services.analitica.salida.exportar import csv_texto
from app.models.portal_autoservicio import (EVENTOS_DE_INTEGRACION, TIPOS_DE_INTEGRACION, ClaveApiDelCliente,
                                            IntegracionDelCliente)
from app.services.portal_servicio import comun
from app.core.constantes import MAX_EXPORTACION_POR_PETICION
from app.db.contexto_de_tenant import contexto_de_sistema
from app.models.portal_alertas import AcuseDeAlerta, AlertaDelPortal
from app.models.portal_autoservicio import PeticionDelPortal
from app.services.portal_servicio import formacion_informe
from app.services.textos_de_salida import texto
from sqlalchemy import func

logger = logging.getLogger(__name__)


def _exigir_admin(db, cliente) -> str:
    comun.exigir_papel(db, cliente, comun.PAPEL_ADMIN)
    return comun.cliente_de(db, cliente)


def _publica(i: IntegracionDelCliente) -> dict:
    return {"clave": i.id, "tipo": i.tipo, "nombre": i.nombre, "eventos": list(i.eventos or []),
            "activa": bool(i.activa), "ultimo_envio": comun.iso(i.ultimo_envio_at), "ultimo_estado": i.ultimo_estado,
            "con_secreto": bool(i.secreto)}


def listar(db, cliente) -> dict:
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    integ = db.query(IntegracionDelCliente).filter(IntegracionDelCliente.organization_id == org,
                                                   IntegracionDelCliente.client_id == client_id).all()
    claves = db.query(ClaveApiDelCliente).filter(ClaveApiDelCliente.organization_id == org,
                                                 ClaveApiDelCliente.client_id == client_id,
                                                 ClaveApiDelCliente.revocada_at.is_(None)).all()
    return {"integraciones": [_publica(i) for i in integ],
            "claves": [{"clave": k.id, "nombre": k.nombre, "prefijo": k.prefijo, "creada": comun.iso(k.created_at),
                        "ultimo_uso": comun.iso(k.ultimo_uso_at)} for k in claves],
            "puede_gestionar": comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN),
            "tipos": list(TIPOS_DE_INTEGRACION), "eventos": list(EVENTOS_DE_INTEGRACION)}


def crear(db, cliente, tipo: str, nombre: str, url: str, eventos: list[str], secreto: Optional[str]) -> dict:
    # import tardío: los tests sustituyen `validate_outbound_url`
    from app.core.outbound_url import validate_outbound_url
    client_id = _exigir_admin(db, cliente)
    if tipo not in TIPOS_DE_INTEGRACION:
        raise error(422, "valor_no_valido", valor=tipo)
    eventos = [e for e in eventos if e in EVENTOS_DE_INTEGRACION] or list(EVENTOS_DE_INTEGRACION)
    validate_outbound_url(url, field="url")
    i = IntegracionDelCliente(organization_id=cliente.organization_id, client_id=client_id, tipo=tipo,
                              nombre=nombre[:120], url=url, eventos=eventos, secreto=secreto or None,
                              creado_por=cliente.id)
    db.add(i)
    db.flush()
    comun.auditar_cliente(db, cliente, "create", "portal_integracion", i.id, i.nombre, {"tipo": tipo,
                                                                                        "eventos": eventos})
    db.commit()
    return _publica(i)


def borrar(db, cliente, clave: str) -> dict:
    client_id = _exigir_admin(db, cliente)
    i = db.query(IntegracionDelCliente).filter(IntegracionDelCliente.organization_id == cliente.organization_id,
                                               IntegracionDelCliente.client_id == client_id,
                                               IntegracionDelCliente.id == clave).first()
    if i is None:
        raise error(404, "no_encontrado", que="integracion")
    comun.auditar_cliente(db, cliente, "delete", "portal_integracion", i.id, i.nombre)
    db.delete(i)
    db.commit()
    return {"borrada": True}


def probar(db, cliente, clave: str) -> dict:
    client_id = _exigir_admin(db, cliente)
    i = db.query(IntegracionDelCliente).filter(IntegracionDelCliente.organization_id == cliente.organization_id,
                                               IntegracionDelCliente.client_id == client_id,
                                               IntegracionDelCliente.id == clave).first()
    if i is None:
        raise error(404, "no_encontrado", que="integracion")
    ok = _enviar(i, "prueba", texto("ps.integracion.prueba", cliente.language), "", {})
    db.commit()
    return {"ok": ok, "estado": i.ultimo_estado}


def _enviar(i: IntegracionDelCliente, evento: str, titulo: str, resumen: str, datos: dict) -> bool:
    # import tardío: los tests sustituyen `enviar_a_webhook`
    from app.services.entrega_saliente import enviar_a_webhook, mensaje_de_slack, tarjeta_de_teams
    if i.tipo == "teams":
        r = enviar_a_webhook(i.url, tarjeta_de_teams(titulo, resumen), campo="url")
    elif i.tipo == "slack":
        r = enviar_a_webhook(i.url, mensaje_de_slack(f"*{titulo}*\n{resumen}".strip()), campo="url")
    else:
        cuerpo = {"evento": evento, "titulo": titulo, "resumen": resumen, "datos": datos, "fecha": comun.iso(comun.ahora())}
        cabeceras = {}
        if i.secreto:
            firma = hmac.new(i.secreto.encode(), json.dumps(cuerpo, sort_keys=True).encode(), hashlib.sha256)
            cabeceras["X-Contecflow-Firma"] = f"sha256={firma.hexdigest()}"
        r = enviar_a_webhook(i.url, cuerpo, headers=cabeceras, campo="url")
    i.ultimo_envio_at, i.ultimo_estado = comun.ahora(), "ok" if r.ok else (f"http_{r.status}" if r.status else "error")
    return bool(r.ok)


def notificar(db, org: str, client_id: str, evento: str, *, titulo: str, resumen: str = "", **datos) -> int:
    """Manda el evento a las integraciones activas del cliente que lo piden. No lanza (es un aviso extra)."""
    n = 0
    try:
        for i in db.query(IntegracionDelCliente).filter(IntegracionDelCliente.organization_id == org,
                                                        IntegracionDelCliente.client_id == client_id,
                                                        IntegracionDelCliente.activa.is_(True)).all():
            if evento in (i.eventos or EVENTOS_DE_INTEGRACION):
                n += 1 if _enviar(i, evento, titulo, resumen, datos) else 0
    except Exception:
        logger.warning("integraciones del cliente %s: no se pudo avisar de %s", client_id, evento, exc_info=True)
    return n


# ── Claves de API y exportación ────────────────────────────────────────────────────────────────────────────────────

def _huella(clave: str) -> str:
    return hashlib.sha256(clave.encode()).hexdigest()


def crear_clave(db, cliente, nombre: str) -> dict:
    client_id = _exigir_admin(db, cliente)
    secreta = "cfp_" + secrets.token_urlsafe(32)
    k = ClaveApiDelCliente(organization_id=cliente.organization_id, client_id=client_id, nombre=nombre[:120],
                           prefijo=secreta[:12], huella=_huella(secreta), creado_por=cliente.id)
    db.add(k)
    db.flush()
    comun.auditar_cliente(db, cliente, "create", "portal_api_clave", k.id, k.nombre, {"prefijo": k.prefijo})
    db.commit()
    return {"clave": k.id, "nombre": k.nombre, "prefijo": k.prefijo, "secreto": secreta}


def revocar_clave(db, cliente, clave: str) -> dict:
    client_id = _exigir_admin(db, cliente)
    k = db.query(ClaveApiDelCliente).filter(ClaveApiDelCliente.organization_id == cliente.organization_id,
                                            ClaveApiDelCliente.client_id == client_id,
                                            ClaveApiDelCliente.id == clave).first()
    if k is None:
        raise error(404, "no_encontrado", que="integracion")
    k.revocada_at = comun.ahora()
    comun.auditar_cliente(db, cliente, "revoke", "portal_api_clave", k.id, k.nombre)
    db.commit()
    return {"revocada": True}


def cliente_por_clave(db, secreta: str) -> ClaveApiDelCliente:
    """La clave de API activa (401 `portal_api_clave_no_valida` si no). Sin sesión: contexto de sistema."""
    with contexto_de_sistema(db, "portal: clave de API del cliente"):
        k = db.query(ClaveApiDelCliente).filter(ClaveApiDelCliente.huella == _huella(secreta or ""),
                                                ClaveApiDelCliente.revocada_at.is_(None)).first()
        if k is None:
            raise error(401, "portal_api_clave_no_valida")
        k.ultimo_uso_at = comun.ahora()
        db.commit()
        return k


def exportar(db, org: str, client_id: str, formato: str = "json"):
    """Datos de la cuenta para su BI: peticiones, alertas (acuses agregados) y formación (sin datos de terceros)."""
    peticiones = [{"codigo": p.codigo, "tipo": p.tipo, "titulo": p.titulo, "estado": p.estado,
                   "creada": comun.iso(p.created_at), "resuelta": comun.iso(p.resuelto_at)}
                  for p in db.query(PeticionDelPortal).filter(PeticionDelPortal.organization_id == org,
                                                              PeticionDelPortal.client_id == client_id)
                  .order_by(PeticionDelPortal.created_at.desc()).limit(MAX_EXPORTACION_POR_PETICION)]
    alertas = [{"codigo": c, "tipo": t, "gravedad": g, "publicada": comun.iso(p), "destinatarios": n, "leidas": lei,
                "aplicadas": apl}
               for c, t, g, p, n, lei, apl in db.query(
                   AlertaDelPortal.codigo, AlertaDelPortal.tipo, AlertaDelPortal.gravedad, AlertaDelPortal.publicado_at,
                   func.count(AcuseDeAlerta.id), func.count(AcuseDeAlerta.leida_at), func.count(AcuseDeAlerta.aplicada_at))
               .join(AcuseDeAlerta, AcuseDeAlerta.alerta_id == AlertaDelPortal.id)
               .filter(AcuseDeAlerta.organization_id == org, AcuseDeAlerta.client_id == client_id)
               .group_by(AlertaDelPortal.codigo, AlertaDelPortal.tipo, AlertaDelPortal.gravedad,
                         AlertaDelPortal.publicado_at).limit(MAX_EXPORTACION_POR_PETICION)]
    formacion = formacion_informe.por_curso(db, org, client_id)
    datos = {"peticiones": peticiones, "alertas": alertas, "formacion": formacion}
    if formato != "csv":
        return datos
    lineas: list[list] = []
    for seccion, filas in datos.items():
        if not filas:
            continue
        cols = list(filas[0].keys())
        lineas.append([seccion] + cols)
        lineas.extend([""] + [f.get(c) for c in cols] for f in filas)
    if not lineas:
        return ""
    # El exportador único: separador regional y fórmulas neutralizadas (`celdas_seguras`).
    return csv_texto(lineas[0], lineas[1:])
