"""Configuración, prueba y sincronización de los conectores del marketplace (09-12-2026, PENDIENTE 42).

Lo comparten los 7 conectores de `proveedores/` (y Salesforce para configurar y probar):

- **Credenciales por empresa**: la configuración entera de cada instalación (con sus secretos y los
  tokens renovados) vive cifrada en el almacén común (`conexion.marketplace`, `config`), nunca en el
  código ni en el `.env`. La pantalla solo ve los campos no secretos y si cada secreto está puesto.
- **Sincronización**: lo leído se guarda en `registros_de_conector` (una fila por objeto, con huella:
  sin cambios no se escribe), se borra lo que la fuente ya no tiene (lectura completa y sin bloqueo
  legal), las personas se casan con su usuario de contecflow por el correo y los clientes de los ERP
  con `clients` por NIF o nombre (se crean si faltan y la instalación lo permite, `crear_clientes`).
- **Auditoría**: cada cambio de configuración, cada cliente creado y cada sincronización (con sus
  recuentos por entidad) va a la cadena HMAC (`audit_log`). Los secretos nunca: solo qué claves cambiaron.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.core.timeutil import utcnow, utcnow_aware
from app.models.conectores_marketplace import RegistroDeConector
from app.models.marketplace import IntegrationConnector, IntegrationInstance
from app.services.conectores_marketplace.base import Contexto, ErrorDeConector, Registro
from app.services.conectores_marketplace.proveedores import SLUGS, modulo
from app.core.outbound_url import validar_url_o_valueerror
from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
from app.models.clients import Client
from app.models.user import User
from app.services.alm_uso._comun import aware
from app.services.integration_credentials_service import (
    CONEXION_MARKETPLACE,
    borrar_secretos_de_conexion,
    guardar_secreto_de_conexion,
)
from sqlalchemy import func, not_

logger = logging.getLogger(__name__)

#: Campos de Salesforce (su sincronización vive en `salesforce_service`).
CAMPOS_SALESFORCE = (
    ("instance_url", True, False, "url", (), None), ("access_token", False, True, "texto", (), None),
    ("refresh_token", False, True, "texto", (), None), ("client_id", False, False, "texto", (), None),
    ("client_secret", False, True, "texto", (), None),
    ("conflictos", False, False, "opcion", ("salesforce", "contecflow", "mas_reciente"), "salesforce"),
    ("crear_en_salesforce", False, False, "opcion", ("si", "no"), "si"),
)
#: Opciones comunes a los conectores de ERP: crear en `clients` lo que no case.
CAMPO_CREAR_CLIENTES = ("crear_clientes", False, False, "opcion", ("si", "no"), "si")
TIPO_DE_RETENCION = "registros_de_conector"
#: Campos que, si cambian, invalidan el token guardado (además de los secretos).
_CLAVES_DE_ACCESO = frozenset({"host", "base_url", "token_url", "cuenta", "tenant", "instance_url", "client_id",
                               "autenticacion", "admin_email", "subdominio", "organizacion"})


# ── Instalación y campos ─────────────────────────────────────────────────────

def instancia(db: Session, instance_id: str, org_id: Optional[str]) -> tuple:
    """(instalación, conector) activa de la empresa, o 404."""
    fila = (db.query(IntegrationInstance, IntegrationConnector)
            .join(IntegrationConnector, IntegrationConnector.id == IntegrationInstance.connector_id)
            .filter(IntegrationInstance.id == instance_id, IntegrationInstance.organization_id == org_id,
                    IntegrationInstance.is_enabled.is_(True)).first())
    if fila is None or not org_id:
        raise error(404, "no_encontrado", detail="Integration instance not found", que="integracion")
    return fila


def tiene_codigo(slug: Optional[str]) -> bool:
    return slug in SLUGS or slug == "salesforce"


def campos(slug: str) -> list[dict]:
    """La definición de la pantalla de configuración del conector (sin valores)."""
    if slug == "salesforce":
        crudos = CAMPOS_SALESFORCE
    elif slug in SLUGS:
        prov = modulo(slug)
        crudos = tuple((c.clave, c.obligatorio, c.secreto, c.tipo, c.opciones, c.defecto) for c in prov.CAMPOS)
        if "cliente" in prov.ENTIDADES:
            crudos += (CAMPO_CREAR_CLIENTES,)
    else:
        return []
    return [{"clave": c, "obligatorio": o, "secreto": s, "tipo": t, "opciones": list(op), "defecto": d}
            for c, o, s, t, op, d in crudos]


def entidades(slug: str) -> list[str]:
    if slug == "salesforce":
        return ["oportunidad"]
    return list(modulo(slug).ENTIDADES) if slug in SLUGS else []


def sentidos(slug: str) -> list[str]:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.marketplace_service import sentidos_del_conector
    return list(sentidos_del_conector(slug))


def _config(db: Session, inst) -> dict:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.marketplace_service import config_de_instancia
    return config_de_instancia(db, inst)


def _guardar_config(db: Session, inst, config: dict, actor_id: Optional[str]) -> None:
    guardar_secreto_de_conexion(db, proveedor=CONEXION_MARKETPLACE, conexion_id=inst.id, clave="config",
                                valor=json.dumps(config), organization_id=inst.organization_id, actor_id=actor_id)


def config_publica(db: Session, instance_id: str, org_id: Optional[str]) -> dict:
    """Lo que ve la pantalla: valores no secretos y, de cada secreto, solo si está puesto."""
    inst, con = instancia(db, instance_id, org_id)
    cfg = _config(db, inst)
    salida = []
    for c in campos(con.slug):
        valor = cfg.get(c["clave"])
        salida.append({**c, "valor": None if c["secreto"] else (valor if valor not in (None, "") else c["defecto"]),
                       "puesto": valor not in (None, "")})
    return {"nombre": inst.name, "conector": con.slug, "conector_nombre": con.name, "campos": salida,
            "entidades": entidades(con.slug), "sentidos": sentidos(con.slug), "sync_direction": inst.sync_direction,
            "sync_frequency": inst.sync_frequency, "con_codigo": tiene_codigo(con.slug)}


def _validar(campo: dict, valor) -> str:
    texto = str(valor).strip()
    if campo["tipo"] == "url":
        try:
            validar_url_o_valueerror(texto, field=campo["clave"], require_https=True)
        except ValueError:
            raise error(422, "conector_campo_no_valido", detail=f"Invalid {campo['clave']}", campo=campo["clave"])
    elif campo["tipo"] == "opcion" and texto not in campo["opciones"]:
        raise error(422, "campo_no_valido_opciones", detail=f"Invalid {campo['clave']}", campo=campo["clave"],
                    opciones=campo["opciones"])
    elif campo["tipo"] == "json":
        try:
            json.loads(texto)
        except ValueError:
            raise error(422, "conector_campo_no_valido", detail=f"Invalid {campo['clave']}", campo=campo["clave"])
    return texto


def _aplicar(cfg: dict, definicion: dict, valores: dict) -> list:
    """Pone en `cfg` los valores validados; un secreto vacío conserva el guardado. Devuelve lo cambiado."""
    cambiados = []
    for clave, valor in valores.items():
        campo = definicion[clave]
        if valor in (None, ""):
            if not campo["secreto"] and cfg.pop(clave, None) is not None:
                cambiados.append(clave)
            continue
        nuevo = _validar(campo, valor)
        if cfg.get(clave) != nuevo:
            cfg[clave] = nuevo
            cambiados.append(clave)
    return cambiados


def _descartar_token(cfg: dict, slug: str, credenciales_cambiadas: list) -> None:
    """Credenciales nuevas: el token guardado ya no vale (en Salesforce el token lo escribe la empresa)."""
    if not credenciales_cambiadas:
        return
    cfg.pop("token_caduca_en", None)
    if slug != "salesforce":
        cfg.pop("access_token", None)


def guardar_config(db: Session, usuario, instance_id: str, valores: dict) -> dict:
    """Guarda la configuración: un secreto vacío conserva el guardado; un campo desconocido, 422.

    Al cambiar cualquier credencial se descarta el token guardado (se pedirá otro con las nuevas)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    org_id = getattr(usuario, "organization_id", None)
    inst, con = instancia(db, instance_id, org_id)
    definicion = {c["clave"]: c for c in campos(con.slug)}
    if not definicion:
        raise error(422, "integracion_sin_sincronizacion", nombre=con.name)
    desconocidos = sorted(set(valores) - set(definicion))
    if desconocidos:
        raise error(422, "integracion_campo_desconocido", proveedor=con.slug, campo=desconocidos[0])
    cfg = _config(db, inst)
    cambiados = _aplicar(cfg, definicion, valores)
    faltan = [c for c, d in definicion.items() if d["obligatorio"] and cfg.get(c) in (None, "")]
    if faltan:
        raise error(422, "campo_obligatorio", detail=f"{faltan[0]} is required", campo=faltan[0])
    if cambiados:
        _descartar_token(cfg, con.slug, [c for c in cambiados if definicion[c]["secreto"] or c in _CLAVES_DE_ACCESO])
        _guardar_config(db, inst, cfg, getattr(usuario, "id", None))
        audit_log(db, usuario, "UPDATE", "integration_instance", inst.id, inst.name,
                  new_values={"campos_cambiados": sorted(cambiados),
                              "secretos_cambiados": sorted(c for c in cambiados if definicion[c]["secreto"])})
    db.commit()
    return config_publica(db, instance_id, org_id)


# ── Prueba ───────────────────────────────────────────────────────────────────

def contexto(db: Session, inst, cfg: dict, actor_id: Optional[str] = None, http=None) -> Contexto:
    from app.core.config import settings
    # import tardío: los tests sustituyen `cliente_para`
    from app.services.conectores_marketplace.http import cliente_para

    slug = db.query(IntegrationConnector.slug).filter(
        IntegrationConnector.id == inst.connector_id,
        (IntegrationConnector.organization_id == inst.organization_id)
        | IntegrationConnector.organization_id.is_(None)).scalar()

    def guardar(cambios: dict) -> None:
        # Tokens renovados: a la configuración cifrada, con su rastro (record_change del almacén).
        cfg.update(cambios)
        _guardar_config(db, inst, cfg, actor_id)
        db.commit()

    return Contexto(config=cfg, http=http or cliente_para(db, f"conector_{slug}"), guardar=guardar,
                    max_paginas=settings.CONECTOR_MAX_PAGINAS, tam_pagina=settings.CONECTOR_TAM_PAGINA,
                    dias_atras=settings.CONECTOR_DIAS_ATRAS, dias_adelante=settings.CONECTOR_DIAS_ADELANTE,
                    max_personas_ausencias=settings.CONECTOR_WORKDAY_MAX_PERSONAS_AUSENCIAS,
                    hoy=utcnow().date())


def _fallo(exc: ErrorDeConector) -> dict:
    return {"ok": False, "verificado": "nada", "codigo": exc.codigo, "status": exc.estado_http,
            "error": exc.mensaje[:300]}


def probar(db: Session, instance_id: str, org_id: Optional[str], *, usuario=None, http=None) -> dict:
    """Prueba real de solo lectura. No guarda nada salvo, si hace falta, el token renovado."""
    inst, con = instancia(db, instance_id, org_id)
    if con.slug == "salesforce":
        from app.services import salesforce_service
        return salesforce_service.probar_conexion(db, instance_id, org_id, http=http)
    if con.slug not in SLUGS:
        raise error(422, "integracion_sin_prueba", proveedor=con.slug)
    ctx = contexto(db, inst, _config(db, inst), getattr(usuario, "id", None), http)
    try:
        resultado = modulo(con.slug).probar(ctx)
    except ErrorDeConector as exc:
        resultado = _fallo(exc)
    resultado["llamadas"] = getattr(ctx.http, "llamadas", None)
    return resultado


# ── Sincronización ──────────────────────────────────────────────────────────

def _huella(r: Registro) -> str:
    crudo = json.dumps([r.codigo, r.nombre, r.correo, str(r.inicio), str(r.fin), r.importe, r.moneda, r.estado,
                        r.nif, r.datos], sort_keys=True, default=str)
    return hashlib.sha256(crudo.encode()).hexdigest()


def _usuarios_por_correo(db: Session, org: str, correos: set) -> dict:
    if not correos:
        return {}
    filas = db.query(User.id, User.email).filter(User.organization_id == org,
                                                 User.email.in_(sorted(correos))).all()
    return {(e or "").lower(): i for i, e in filas}


def _cliente(db: Session, org: str, r: Registro, crear: bool, usuario, creados: list) -> Optional[str]:
    q = db.query(Client).filter(Client.organization_id == org)
    c = q.filter(Client.tax_id == r.nif).first() if r.nif else None
    if c is None and r.nombre:
        c = q.filter(func.lower(Client.name) == r.nombre.lower()).first()
    if c is None and crear and r.nombre and r.estado != "borrado":
        c = Client(organization_id=org, name=r.nombre[:255], tax_id=(r.nif or None), kind="externo",
                   notes=None, is_active=True)
        db.add(c)
        db.flush()
        creados.append(c)
    return c.id if c is not None else None


def _guardar_registros(db: Session, inst, slug: str, entidad: str, registros: list, usuario,
                       crear_clientes: bool, completa: bool) -> dict:
    """Upsert por (instalación, entidad, id externo), con huella. Devuelve recuentos."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    org = inst.organization_id
    ahora = utcnow()
    existentes = {r.id_externo: r for r in db.query(RegistroDeConector).filter(
        RegistroDeConector.organization_id == org, RegistroDeConector.instance_id == inst.id,
        RegistroDeConector.entidad == entidad)}
    usuarios = _usuarios_por_correo(db, org, {r.correo.lower() for r in registros if r.correo})
    cuenta = {"leidos": len(registros), "nuevos": 0, "cambiados": 0, "iguales": 0, "borrados": 0,
              "personas_casadas": 0, "clientes_creados": 0}
    creados: list = []
    vistos = set()
    for r in registros:
        if not r.id_externo or r.id_externo in vistos:
            continue
        vistos.add(r.id_externo)
        huella = _huella(r)
        fila = existentes.get(r.id_externo)
        if fila is not None and fila.huella == huella:
            fila.visto_en = ahora
            cuenta["iguales"] += 1
            continue
        if fila is None:
            fila = RegistroDeConector(organization_id=org, instance_id=inst.id, proveedor=slug, entidad=entidad,
                                      id_externo=r.id_externo[:255])
            db.add(fila)
            cuenta["nuevos"] += 1
        else:
            cuenta["cambiados"] += 1
        fila.codigo, fila.nombre, fila.correo = r.codigo, r.nombre, r.correo
        fila.inicio, fila.fin, fila.importe, fila.moneda, fila.estado = r.inicio, r.fin, r.importe, r.moneda, r.estado
        fila.datos = json.dumps(r.datos, default=str) if r.datos else None
        fila.huella, fila.visto_en = huella, ahora
        fila.user_id = usuarios.get((r.correo or "").lower())
        if fila.user_id:
            cuenta["personas_casadas"] += 1
        if entidad == "cliente":
            fila.client_id = _cliente(db, org, r, crear_clientes, usuario, creados)
    for c in creados:
        audit_log(db, usuario, "CREATE", "client", c.id, c.name, new_values={"origen": slug, "tax_id": c.tax_id},
                  organization_id=org)
    cuenta["clientes_creados"] = len(creados)
    if completa:
        cuenta["borrados"] = _borrar_no_vistos(db, inst, entidad, vistos)
    return cuenta


def _borrar_no_vistos(db: Session, inst, entidad: str, vistos: set) -> int:
    """Lo que la fuente ya no tiene se borra (minimización), salvo lo que está bajo bloqueo legal."""
    q = db.query(RegistroDeConector).filter(RegistroDeConector.organization_id == inst.organization_id,
                                            RegistroDeConector.instance_id == inst.id,
                                            RegistroDeConector.entidad == entidad)
    if vistos:
        q = q.filter(RegistroDeConector.id_externo.notin_(sorted(vistos)))
    bloqueos = bloqueos_activos(db, inst.organization_id)
    if bloqueos:
        q = q.filter(not_(_condicion_bloqueada(TIPO_DE_RETENCION, RegistroDeConector, bloqueos)))
    filas = q.all()
    for f in filas:
        db.delete(f)
    return len(filas)


def sincronizar(db: Session, *, instance_id: str, org_id: Optional[str], actor_id: Optional[str] = None,
                http=None) -> dict:
    """Lee cada entidad del conector y la guarda; un fallo en una entidad no para las demás."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    inst, con = instancia(db, instance_id, org_id)
    if con.slug == "salesforce":
        from app.services import salesforce_service
        return salesforce_service.sincronizar_oportunidades(db, instance_id=instance_id,
                                                            direction=inst.sync_direction or "inbound",
                                                            org_id=org_id, http=http)
    if con.slug not in SLUGS:
        raise error(422, "integracion_sin_sincronizacion", nombre=con.name)
    usuario = db.get(User, actor_id) if actor_id else None
    cfg = _config(db, inst)
    ctx = contexto(db, inst, cfg, actor_id, http)
    prov = modulo(con.slug)
    crear = (cfg.get("crear_clientes") or "si") == "si"
    por_entidad, errores = {}, []
    for entidad in prov.ENTIDADES:
        avisos_antes = len(ctx.avisos)
        try:
            leidos = list(prov.leer(ctx, entidad))
        except ErrorDeConector as exc:
            errores.append({"entidad": entidad, "codigo": exc.codigo, "status": exc.estado_http,
                            "error": exc.mensaje[:300]})
            continue
        completa = len(ctx.avisos) == avisos_antes
        por_entidad[entidad] = _guardar_registros(db, inst, con.slug, entidad, leidos, usuario, crear, completa)
        db.commit()
    total = sum(c["nuevos"] + c["cambiados"] for c in por_entidad.values())
    inst.last_sync_at = utcnow()
    inst.last_sync_status = "error" if errores and not por_entidad else ("partial" if errores or ctx.avisos else "ok")
    inst.last_sync_records = total
    inst.last_error = "; ".join(f"{e['entidad']}: {e['codigo']}" for e in errores) or None
    audit_log(db, usuario, "SYNC", "integration_instance", inst.id, inst.name,
              new_values={"conector": con.slug, "entidades": por_entidad, "errores": [
                  {k: e[k] for k in ("entidad", "codigo", "status")} for e in errores],
                  "avisos": [a["codigo"] for a in ctx.avisos]},
              organization_id=inst.organization_id)
    db.commit()
    return {"ok": not errores, "estado": inst.last_sync_status, "entidades": por_entidad, "errores": errores,
            "avisos": ctx.avisos, "llamadas": getattr(ctx.http, "llamadas", None), "synced_at": str(inst.last_sync_at)}


# ── Lo traído, para la pantalla ─────────────────────────────────────────────

def registros(db: Session, instance_id: str, org_id: Optional[str], *, entidad: Optional[str] = None,
              limite: int = 100, desplazamiento: int = 0) -> dict:
    """Lo traído (código y nombre, nunca ids), con la persona y el cliente casados por su nombre."""
    inst, con = instancia(db, instance_id, org_id)
    # Sin JOIN: el filtro de empresa de `TenantSession` sobre `users` convertiría el outer join en un filtro.
    q = db.query(RegistroDeConector).filter(RegistroDeConector.organization_id == inst.organization_id,
                                            RegistroDeConector.instance_id == inst.id)
    if entidad:
        q = q.filter(RegistroDeConector.entidad == entidad)
    total = q.count()
    filas = q.order_by(RegistroDeConector.entidad, RegistroDeConector.nombre).offset(max(0, desplazamiento)) \
        .limit(max(1, min(int(limite), 500))).all()
    uids = {f.user_id for f in filas if f.user_id}
    cids = {f.client_id for f in filas if f.client_id}
    personas = dict(db.query(User.id, User.full_name).filter(
        User.id.in_(uids), User.organization_id == inst.organization_id).all()) if uids else {}
    clientes = dict(db.query(Client.id, Client.name).filter(
        Client.id.in_(cids), Client.organization_id == inst.organization_id).all()) if cids else {}
    return {"total": total, "items": [{
        "id": f.id, "entidad": f.entidad, "codigo": f.codigo, "nombre": f.nombre, "correo": f.correo,
        "persona": personas.get(f.user_id), "cliente": clientes.get(f.client_id),
        "inicio": f.inicio.isoformat() if f.inicio else None,
        "fin": f.fin.isoformat() if f.fin else None, "importe": float(f.importe) if f.importe is not None else None,
        "moneda": f.moneda, "estado": f.estado, "visto_en": f.visto_en.isoformat() if f.visto_en else None,
    } for f in filas]}


def al_desinstalar(db: Session, inst, actor_id: Optional[str] = None) -> int:
    """Borra lo traído por esa instalación (salvo bloqueo legal) y sus credenciales. No confirma."""
    borrados = 0
    q = db.query(RegistroDeConector).filter(RegistroDeConector.organization_id == inst.organization_id,
                                            RegistroDeConector.instance_id == inst.id)
    bloqueos = bloqueos_activos(db, inst.organization_id)
    if bloqueos:
        q = q.filter(not_(_condicion_bloqueada(TIPO_DE_RETENCION, RegistroDeConector, bloqueos)))
    for f in q.all():
        db.delete(f)
        borrados += 1
    borrar_secretos_de_conexion(db, CONEXION_MARKETPLACE, inst.id, organization_id=inst.organization_id,
                                actor_id=actor_id)
    return borrados


# ── Pasada programada (worker) ──────────────────────────────────────────────

#: `sync_frequency` -> cada cuánto. `realtime` no tiene webhooks de entrada en estos conectores: cada hora.
_INTERVALO = {"realtime": timedelta(hours=1), "hourly": timedelta(hours=1), "daily": timedelta(days=1)}


def pasada_programada(db: Session, org: str) -> dict:
    """Sincroniza las instalaciones con código cuya frecuencia toca (`manual`: nunca)."""
    hechas, errores = 0, 0
    filas = (db.query(IntegrationInstance, IntegrationConnector.slug)
             .join(IntegrationConnector, IntegrationConnector.id == IntegrationInstance.connector_id)
             .filter(IntegrationInstance.organization_id == org, IntegrationInstance.is_enabled.is_(True)).all())
    for inst, slug in filas:
        intervalo = _INTERVALO.get(inst.sync_frequency or "")
        if not intervalo or not tiene_codigo(slug):
            continue
        if inst.last_sync_at and aware(inst.last_sync_at) > utcnow_aware() - intervalo:
            continue
        try:
            r = sincronizar(db, instance_id=inst.id, org_id=org)
            hechas += 1
            errores += 0 if r.get("ok") else 1
        except Exception:  # una instalación rota no para las demás
            logger.warning("conector %s: sincronización programada fallida", slug, exc_info=True)
            db.rollback()
            errores += 1
    return {"sincronizadas": hechas, "errores": errores}
