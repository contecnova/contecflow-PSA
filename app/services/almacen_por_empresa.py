"""Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026; docs/ALMACENAMIENTO.md).

Cada empresa escribe sus ficheros (gestor documental, adjuntos de los módulos, evidencias, justificantes, actas...)
en el destino de la plataforma (`plataforma`, el `S3_*`/disco del entorno) o en su propio S3 compatible (`propio`).

- Modo y cifrado: `almacenes_de_empresa` (migración 284). Destino y credenciales: el registro cifrado por empresa
  (`integration_credentials`, proveedor `almacen_empresa`): nunca en el código ni en el `.env` global.
- `destinos(org, plataforma)`: el orden en que `s3_service.file_storage` (el enrutador) usa los destinos: primero el
  activo (donde se escribe) y después el otro, para leer lo aún no migrado y para que el borrado alcance a los dos.
- `probar`: escribe, lee el cifrado aplicado y borra un objeto de prueba en el destino propio.
- La migración de los ficheros entre destinos está en `app/services/almacen_migracion.py`.

La configuración leída se recuerda `ALMACEN_CACHE_SEGUNDOS` por proceso y se olvida al guardar (los demás procesos la
releen al caducar). Todo cambio queda en la cadena de auditoría (`audit_log`).
"""
from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.codigos_de_error import error
from app.models.almacen import MODO_PLATAFORMA, MODO_PROPIO, MODOS, AlmacenDeEmpresa
from app.db.contexto_de_tenant import fijar_contexto
from app.models.settings import IntegrationCredential
from app.services.almacen_local import estado as estado_local
from app.services.integration_credentials_service import describe_provider
from sqlalchemy import func

logger = logging.getLogger(__name__)

PROVEEDOR = "almacen_empresa"
CIFRADOS = ("", "AES256", "aws:kms")
_CLAVE_DE_PRUEBA = "contecflow-prueba/{}.txt"

_cache: dict[str, tuple[float, Optional[dict]]] = {}
_clientes: dict[tuple, Any] = {}
_cerrojo = threading.Lock()


# ── Configuración ────────────────────────────────────────────────────────────

def fila(db: Session, org: str, *, crear: bool = False) -> Optional[AlmacenDeEmpresa]:
    f = db.query(AlmacenDeEmpresa).filter(AlmacenDeEmpresa.organization_id == org).first()
    if f is None and crear:
        f = AlmacenDeEmpresa(organization_id=org, modo=MODO_PLATAFORMA, cifrado=settings.ALMACEN_CIFRADO_POR_DEFECTO)
        db.add(f)
        db.flush()
    return f


def leer(db: Session, org: str) -> dict:
    """Modo, cifrado y destino propio de la empresa (con las claves en claro: solo para construir el cliente)."""
    # import tardío: los tests sustituyen `get_provider_config`
    from app.services.integration_credentials_service import get_provider_config
    f = fila(db, org)
    cfg = dict(get_provider_config(db, PROVEEDOR, org))
    cfg["modo"] = f.modo if f is not None else MODO_PLATAFORMA
    cfg["cifrado"] = (f.cifrado if f is not None else settings.ALMACEN_CIFRADO_POR_DEFECTO) or ""
    return cfg


def completo(cfg: Optional[dict]) -> bool:
    """¿Tiene el destino propio lo mínimo para usarse (bucket y las dos claves)?"""
    return bool(cfg and cfg.get("bucket") and cfg.get("access_key") and cfg.get("secret_key"))


def _abrir_sesion(org: str) -> Session:
    """Sesión propia en el contexto de esa empresa (filtro, sellado y RLS): el enrutador no tiene sesión."""
    # import tardío: los tests sustituyen `SessionLocal`
    from app.db.session import SessionLocal
    db = SessionLocal()
    fijar_contexto(db, org, "almacén por empresa")
    return db


def _cargar(org: str) -> Optional[dict]:
    """La configuración de la empresa, leída con su sesión propia."""
    db = _abrir_sesion(org)
    try:
        return leer(db, org)
    except Exception:  # sin configuración legible, la plataforma (nunca se pierde un fichero
        logger.warning("almacén por empresa: no se pudo leer la configuración de %s; se usa la plataforma", org,
                       exc_info=True)
        return None
    finally:
        db.close()


def configuracion(org: str) -> Optional[dict]:
    ahora = time.monotonic()
    with _cerrojo:
        entrada = _cache.get(org)
        if entrada is not None and entrada[0] > ahora:
            return entrada[1]
    cfg = _cargar(org)
    with _cerrojo:
        _cache[org] = (ahora + max(0, int(settings.ALMACEN_CACHE_SEGUNDOS)), cfg)
    return cfg


def olvidar(org: Optional[str] = None) -> None:
    """Olvida la configuración recordada (de una empresa o de todas)."""
    with _cerrojo:
        if org is None:
            _cache.clear()
        else:
            _cache.pop(org, None)


# ── Destinos ─────────────────────────────────────────────────────────────────

def destino_propio(cfg: dict):
    """El `S3Service` del destino propio (uno por configuración distinta; nunca se muta otro)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.s3_service import S3Service
    firma = tuple(str(cfg.get(k) or "") for k in ("bucket", "region", "endpoint_url", "force_path_style",
                                                  "access_key", "secret_key", "kms_key_id", "cifrado"))
    with _cerrojo:
        cliente = _clientes.get(firma)
    if cliente is None:
        cliente = S3Service(bucket=cfg.get("bucket"), region=cfg.get("region"), access_key=cfg.get("access_key"),
                            secret_key=cfg.get("secret_key"), endpoint_url=cfg.get("endpoint_url"),
                            force_path_style=cfg.get("force_path_style"), cifrado=cfg.get("cifrado"),
                            kms_key_id=cfg.get("kms_key_id"), propio=True)
        with _cerrojo:
            _clientes[firma] = cliente
    return cliente


def destinos(org: str, plataforma) -> list:
    """`[activo, otro]` de la empresa: con destino propio completo, los dos; si no, solo la plataforma."""
    return _ordenar(configuracion(org), plataforma)


def _ordenar(cfg: Optional[dict], plataforma) -> list:
    if not completo(cfg):
        return [plataforma]
    propio = destino_propio(cfg)
    return [propio, plataforma] if cfg.get("modo") == MODO_PROPIO else [plataforma, propio]


def destinos_con_sesion(db: Session, org: str, plataforma) -> list:
    """Como `destinos`, pero leyendo la configuración con `db` y sin la caché (PENDIENTE 99: la baja de la empresa
    fija sus destinos antes de borrar sus filas, también la de su almacén propio)."""
    try:
        cfg = leer(db, org)
    except Exception:  # sin configuración legible, al menos la plataforma (queda en el registro
        logger.error("almacén por empresa: no se pudo leer la configuración de %s para borrar sus ficheros; "
                     "solo se borra en la plataforma", org, exc_info=True)
        return [plataforma]
    return _ordenar(cfg, plataforma)


def destino(nombre: str, cfg: dict):
    """El almacén de un destino por su nombre (`plataforma` o `propio`)."""
    # import tardío: los tests sustituyen `almacen_de_plataforma`
    from app.services.s3_service import almacen_de_plataforma
    return destino_propio(cfg) if nombre == MODO_PROPIO else almacen_de_plataforma


def mismo_destino(cfg: dict) -> bool:
    """¿Apunta el destino propio al mismo bucket que la plataforma? Migrar borraría lo copiado: se impide."""
    # import tardío: los tests sustituyen `almacen_de_plataforma`
    from app.services.s3_service import S3Service, almacen_de_plataforma
    if not isinstance(almacen_de_plataforma, S3Service):
        return False
    return (str(cfg.get("bucket") or "") == str(almacen_de_plataforma.bucket or "")
            and (cfg.get("endpoint_url") or "") == (almacen_de_plataforma._endpoint_url or ""))


# ── Prueba de conexión ───────────────────────────────────────────────────────

def _paso(pasos: list, nombre: str, funcion) -> Any:
    try:
        resultado = funcion()
    except Exception as exc:  # el motivo va al resultado de la prueba
        pasos.append({"paso": nombre, "ok": False, "detalle": str(exc)[:300]})
        raise
    pasos.append({"paso": nombre, "ok": True})
    return resultado


def _sondear(s3, pasos: list) -> Optional[str]:
    clave = _CLAVE_DE_PRUEBA.format(uuid.uuid4().hex)
    _paso(pasos, "bucket", lambda: s3.client.head_bucket(Bucket=s3.bucket))
    _paso(pasos, "escribir", lambda: s3.put_bytes(clave, b"contecflow", "text/plain"))
    cabecera = _paso(pasos, "leer", lambda: s3.client.head_object(Bucket=s3.bucket, Key=clave))
    _paso(pasos, "borrar", lambda: s3.client.delete_object(Bucket=s3.bucket, Key=clave))
    return (cabecera or {}).get("ServerSideEncryption")


def probar(db: Session, usuario, org: str) -> dict:
    """Prueba el destino propio de verdad: bucket, escribir (con su cifrado), leer el cifrado aplicado y borrar."""
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    cfg = leer(db, org)
    pasos: list[dict] = []
    if not completo(cfg):
        resultado = {"ok": False, "codigo": "almacen_sin_configurar", "pasos": pasos}
    elif mismo_destino(cfg):
        resultado = {"ok": False, "codigo": "almacen_mismo_destino", "pasos": pasos}
    else:
        try:
            aplicado = _sondear(destino_propio(cfg), pasos)
            resultado = {"ok": True, "cifrado_aplicado": aplicado or "", "pasos": pasos}
        except Exception:  # el paso que falló ya está en `pasos`
            logger.info("almacén por empresa: prueba de conexión fallida en %s", org, exc_info=True)
            resultado = {"ok": False, "codigo": "almacen_prueba_fallida", "pasos": pasos}
    f = fila(db, org, crear=True)
    f.verificado_en, f.verificacion_ok = utcnow_aware(), bool(resultado["ok"])
    f.verificacion_detalle = None if resultado["ok"] else (next((p["detalle"] for p in pasos if not p["ok"]), None)
                                                           or resultado.get("codigo"))
    audit_log(db, usuario, "TEST", "almacen_de_empresa", f.id, PROVEEDOR, organization_id=org,
              new_values={"ok": resultado["ok"], "pasos": [p["paso"] for p in pasos if p["ok"]]})
    db.commit()
    return resultado


# ── Estado y cambios (API) ───────────────────────────────────────────────────

def estado(db: Session, org: str) -> dict:
    """Lo que ve la pantalla: modo, cifrado, destino (sin secretos), última prueba y migraciones."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.almacen_migracion import publicas
    f = fila(db, org)
    return {
        "modo": f.modo if f is not None else MODO_PLATAFORMA,
        "cifrado": (f.cifrado if f is not None else settings.ALMACEN_CIFRADO_POR_DEFECTO) or "",
        "modos": list(MODOS),
        "cifrados": list(CIFRADOS),
        "destino": describe_provider(db, PROVEEDOR, org)["items"],
        "completo": completo(leer(db, org)),
        "verificado_en": f.verificado_en.isoformat() if f is not None and f.verificado_en else None,
        "verificacion_ok": f.verificacion_ok if f is not None else None,
        "verificacion_detalle": f.verificacion_detalle if f is not None else None,
        "migraciones": publicas(db, org),
        # PENDIENTE 76: aviso de almacenamiento local (sin S3) con su cuota (`app/services/almacen_local.py`).
        "local": _estado_local(),
    }


def _estado_local() -> dict:
    return estado_local()


def guardar(db: Session, usuario, org: str, *, modo: Optional[str] = None, cifrado: Optional[str] = None) -> dict:
    """Cambia el modo (dónde se escribe a partir de ahora) y el cifrado en reposo; queda auditado.

    Pasar a `propio` exige el destino completo, distinto del de la plataforma y con la última prueba buena. Lo ya
    escrito no se mueve solo: se lee de donde esté y se traslada con una migración (`almacen_migracion`).
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if modo is not None and modo not in MODOS:
        raise error(422, "valor_no_valido", valor=modo)
    if cifrado is not None and cifrado not in CIFRADOS:
        raise error(422, "valor_no_valido", valor=cifrado)
    f = fila(db, org, crear=True)
    if modo == MODO_PROPIO and f.modo != MODO_PROPIO:
        _exigir_destino_listo(db, org, f)
    antes = {"modo": f.modo, "cifrado": f.cifrado}
    if modo is not None:
        f.modo = modo
    if cifrado is not None:
        f.cifrado = cifrado
    f.updated_by = getattr(usuario, "id", None)
    audit_log(db, usuario, "UPDATE", "almacen_de_empresa", f.id, PROVEEDOR, organization_id=org,
              old_values=antes, new_values={"modo": f.modo, "cifrado": f.cifrado})
    db.commit()
    olvidar(org)
    return estado(db, org)


def _exigir_destino_listo(db: Session, org: str, f: AlmacenDeEmpresa) -> None:
    cfg = leer(db, org)
    if not completo(cfg):
        raise error(409, "almacen_sin_configurar")
    if mismo_destino(cfg):
        raise error(409, "almacen_mismo_destino")
    if not f.verificacion_ok or _cambiado_tras_probar(db, org, f):
        raise error(409, "almacen_sin_verificar")


def _cambiado_tras_probar(db: Session, org: str, f: AlmacenDeEmpresa) -> bool:
    """¿Se tocó el destino o sus claves después de la última prueba? Entonces la prueba ya no vale."""
    ultimo = db.query(func.max(IntegrationCredential.updated_at)).filter(
        IntegrationCredential.provider == PROVEEDOR, IntegrationCredential.organization_id == org,
        IntegrationCredential.conexion_id.is_(None)).scalar()
    if ultimo is None or f.verificado_en is None:
        return f.verificado_en is None
    return _sin_zona(ultimo) > _sin_zona(f.verificado_en)


def _sin_zona(momento):
    return momento.replace(tzinfo=None) if getattr(momento, "tzinfo", None) else momento


__all__ = ["PROVEEDOR", "CIFRADOS", "completo", "configuracion", "destino", "destino_propio", "destinos",
           "destinos_con_sesion", "estado",
           "fila", "guardar", "leer", "mismo_destino", "olvidar", "probar"]
