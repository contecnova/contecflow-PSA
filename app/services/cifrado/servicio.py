"""Claves de cifrado de la empresa: alta, rotación, recifrado, comprobación e informe (PENDIENTE 54).

Docs: docs/seguridad/cifrado_en_reposo.md. Todo cambio queda en la cadena de auditoría (`claves_de_cifrado`:
`CREATE` al dar de alta, `ROTATE` al rotar, `REENCRYPT` al recifrar, `VERIFY` al comprobar, `GENERATE` al emitir el
informe). La DEK, la envuelta y la clave maestra nunca van a la auditoría ni a la respuesta: solo versión, proveedor,
referencia (enmascarada) y huella.
"""
from __future__ import annotations

import logging
import base64
import hashlib
from datetime import datetime
from typing import Optional

from app.core.codigos_de_error import error
from app.core.config import settings
from app.services.audit import audit_log
from app.services.cifrado import proveedores, sobres
from app.core.encryption import decrypt_value
from app.db import cadena_auditoria
from app.models.claves_de_cifrado import ClaveDeCifrado
from app.models.documents import DocumentVersion
from app.models.settings import IntegrationCredential

RECURSO = "claves_de_cifrado"


def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _enmascarar(referencia: Optional[str]) -> Optional[str]:
    """La referencia se reconoce sin exponerla entera (las 6 últimas posiciones)."""
    if not referencia:
        return None
    return referencia if len(referencia) <= 12 else f"…{referencia[-6:]}"


def ver(fila) -> dict:
    return {"version": fila.version, "proveedor": fila.proveedor, "referencia": _enmascarar(fila.referencia),
            "estado": fila.estado, "huella": fila.huella[:16], "creada_el": fila.created_at,
            "retirada_el": fila.retirada_el, "comprobada_el": fila.comprobada_el}


def listar(db, org: str) -> list[dict]:
    filas = db.query(ClaveDeCifrado).filter(ClaveDeCifrado.organization_id == org) \
        .order_by(ClaveDeCifrado.version.desc()).all()
    return [ver(f) for f in filas]


def estado(db, org: str) -> dict:
    return {"claves": listar(db, org), "proveedores": proveedores.nombres(),
            "local_configurada": proveedores.clave_local_configurada(),
            "ficheros_locales": bool(settings.CIFRADO_FICHEROS_LOCALES),
            "s3_cifrado_servidor": _ficheros_modo(org)}


def _ficheros_modo(org: str) -> Optional[str]:
    """El cifrado del servidor que se pide en el destino S3 activo de la empresa (None en disco o sin cifrado)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import LocalFileStorage, file_storage
    activo = file_storage._destinos(None, org)[0]
    return None if isinstance(activo, LocalFileStorage) else (activo.cabeceras_de_cifrado() or {}).get("ServerSideEncryption")


def crear(db, user, proveedor: str, referencia: Optional[str]) -> dict:
    """Alta o rotación: nueva versión activa con el KMS indicado. Confirma."""
    org = user.organization_id
    previa = db.query(ClaveDeCifrado).filter(ClaveDeCifrado.organization_id == org,
                                             ClaveDeCifrado.estado == "activa").first()
    fila = sobres.crear_version(db, org, (proveedor or "").strip(), (referencia or "").strip() or None, user.id)
    audit_log(db, user, "ROTATE" if previa else "CREATE", RECURSO, str(fila.version), f"v{fila.version}",
              old_values={"version": previa.version, "proveedor": previa.proveedor} if previa else None,
              new_values={"version": fila.version, "proveedor": fila.proveedor,
                          "referencia": _enmascarar(fila.referencia), "huella": fila.huella[:16]},
              organization_id=org)
    db.commit()
    return ver(fila)


def comprobar(db, user) -> list[dict]:
    """Desenvuelve cada versión con su KMS y compara la huella. Confirma (deja `comprobada_el`)."""
    org = user.organization_id
    resultado = []
    for fila in db.query(ClaveDeCifrado).filter(ClaveDeCifrado.organization_id == org) \
            .order_by(ClaveDeCifrado.version).all():
        try:
            sobres.desenvolver(fila)
            ok, motivo = True, None
            fila.comprobada_el = _ahora()
        except Exception as exc:  # se informa, no se corta
            logging.getLogger(__name__).warning("cifrado: la clave %s no se puede desenvolver", fila.version, exc_info=True)
            ok, motivo = False, getattr(exc, "code", None) or type(exc).__name__
        resultado.append({"version": fila.version, "proveedor": fila.proveedor, "ok": ok, "motivo": motivo})
    audit_log(db, user, "VERIFY", RECURSO, None, None, new_values={"resultado": resultado}, organization_id=org)
    db.commit()
    return resultado


def _secretos_de(db, org: str):
    return db.query(IntegrationCredential).filter(IntegrationCredential.organization_id == org,
                                                  IntegrationCredential.value_encrypted.isnot(None)).all()


def recifrar(db, user) -> dict:
    """Pasa los secretos de la empresa a su clave activa (los antiguos y los de versiones retiradas). Confirma."""
    org = user.organization_id
    activa = sobres.version_activa(org, db)
    if activa is None:
        raise error(409, "kms_sin_clave_activa")
    cambiados, ilegibles = 0, 0
    for fila in _secretos_de(db, org):
        valor = fila.value_encrypted
        if valor.startswith(sobres.PREFIJO_TEXTO):
            nuevo = sobres.recifrar_texto(valor, db)
        else:
            plano = decrypt_value(valor)
            nuevo = sobres.cifrar_texto(org, plano, db) if plano else None
            ilegibles += 0 if plano else 1
        if nuevo:
            fila.value_encrypted = nuevo
            cambiados += 1
    audit_log(db, user, "REENCRYPT", RECURSO, str(activa), f"v{activa}",
              new_values={"recifrados": cambiados, "ilegibles": ilegibles}, organization_id=org)
    db.commit()
    return {"version": activa, "recifrados": cambiados, "ilegibles": ilegibles}


# ── Informe verificable ───────────────────────────────────────────────────────

def _formato(valor: str) -> str:
    for prefijo, nombre in ((sobres.PREFIJO_TEXTO, "sobre"), ("v3:", "llavero"), ("v2:", "secret_key"), ("kmsv1:", "kms_global")):
        if valor.startswith(prefijo):
            return nombre
    return "otro"


def _ficheros(db, org: str) -> dict:
    """El destino activo de la empresa (PENDIENTE 52): en disco, muestra de ficheros con la cabecera del sobre; en S3,
    el cifrado del lado del servidor que se pide al escribir (el de la plataforma o el de la empresa)."""
    # import tardío: los tests sustituyen `file_storage`
    from app.services.s3_service import LocalFileStorage, file_storage
    activo = file_storage._destinos(None, org)[0]
    if not isinstance(activo, LocalFileStorage):
        return {"almacen": "s3", "cifrado_servidor": (activo.cabeceras_de_cifrado() or {}).get("ServerSideEncryption"),
                "comprobados": 0, "cifrados": 0}
    # import tardío: los tests sustituyen `_LOCAL_UPLOAD_ROOT`
    from app.services.s3_service import _LOCAL_UPLOAD_ROOT
    claves = [k for (k,) in db.query(DocumentVersion.file_key).filter(DocumentVersion.organization_id == org,
                                                                       DocumentVersion.file_key.isnot(None))
              .order_by(DocumentVersion.created_at.desc()).limit(max(0, settings.CIFRADO_INFORME_MAX_FICHEROS))]
    comprobados = cifrados = 0
    raiz = _LOCAL_UPLOAD_ROOT.resolve()
    for clave in claves:
        ruta = (raiz / clave).resolve()
        if not ruta.is_relative_to(raiz) or not ruta.exists():
            continue
        with open(ruta, "rb") as f:
            cabecera = f.read(len(sobres.CABECERA_FICHERO))
        comprobados += 1
        cifrados += 1 if cabecera == sobres.CABECERA_FICHERO else 0
    return {"almacen": "local", "comprobados": comprobados, "cifrados": cifrados}


def informe(db, user) -> dict:
    """Informe de cifrado en reposo de la empresa, firmado Ed25519 (la clave de exportación de la auditoría).

    Se comprueba sin acceso al sistema con la clave pública que lleva (como la exportación de la cadena):
    `app.db.cadena_auditoria.comprobar_firma(doc)`.
    """
    org = user.organization_id
    comprobacion = comprobar(db, user)
    secretos: dict[str, int] = {}
    for fila in _secretos_de(db, org):
        secretos[_formato(fila.value_encrypted)] = secretos.get(_formato(fila.value_encrypted), 0) + 1
    activa = sobres.version_activa(org, db)
    avisos = []
    if activa is None:
        avisos.append("sin_clave_activa")
    if secretos.get("secret_key") or secretos.get("otro"):
        avisos.append("secretos_sin_sobre")
    ficheros = _ficheros(db, org)
    if ficheros["comprobados"] and ficheros["cifrados"] < ficheros["comprobados"]:
        avisos.append("ficheros_sin_cifrar")
    if ficheros["almacen"] == "s3" and not ficheros.get("cifrado_servidor"):
        avisos.append("s3_sin_cifrado_servidor")
    if not settings.CIFRADO_BD_EVIDENCIA:
        avisos.append("bd_sin_evidencia")
    if any(not c["ok"] for c in comprobacion):
        avisos.append("clave_no_comprobada")
    doc = {
        "format": "contecflow-cifrado-en-reposo/v1",
        "organization_id": org,
        "generated_at": _ahora().isoformat(),
        "claves": [{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in c.items()} for c in listar(db, org)],
        "comprobacion": comprobacion,
        "version_activa": activa,
        "secretos": secretos,
        "ficheros": ficheros,
        "base_de_datos": {"evidencia_declarada": settings.CIFRADO_BD_EVIDENCIA or None},
        "avisos": avisos,
        "public_key_pem": cadena_auditoria.clave_publica_pem(),
        "signature_alg": "Ed25519 over the canonical JSON of this document without «signature»",
    }
    doc["signature"] = base64.b64encode(cadena_auditoria.firmar_bytes(cadena_auditoria.canonico(doc))).decode()
    huella = hashlib.sha256(cadena_auditoria.canonico(doc)).hexdigest()
    audit_log(db, user, "GENERATE", RECURSO, None, "informe", new_values={"huella": huella, "avisos": avisos},
              organization_id=org)
    db.commit()
    return doc
