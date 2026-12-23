"""Migración de los ficheros de una empresa entre destinos de almacenamiento (PENDIENTE 52, 09-12-2026).

`iniciar` crea la migración (`MIG-0001`, `almacen_migraciones`) y la manda al worker (`encolar`); `reanudar` vuelve a
mandar una interrumpida o con fallos, que sigue desde su cursor. `ejecutar` recorre las versiones de la empresa
guardadas en el almacén común (`document_versions.almacen = 'documentos'`) por lotes de `ALMACEN_MIGRACION_LOTE`
ordenados por id, y al final de cada lote confirma el progreso y el cursor: si el proceso muere, se reanuda ahí.

Cada fichero:

1. Clave con la empresa: las antiguas `documents/<carpeta>/v<n>/<f>` pasan a `documents/<empresa>/<carpeta>/v<n>/<f>`
   (así el enrutador sabe su empresa sin consultar nada); la versión se actualiza (y su URL firmada se olvida).
2. Si ya está en el destino con el mismo tamaño: `omitido` (repetir una migración no duplica nada). Si no, se copia
   con el cifrado del destino y se comprueba el tamaño: `copiado`, o `fallido` (el origen no se toca).
3. Se borra del origen: ninguna copia queda olvidada (RGPD).

Lo que retiene un bloqueo legal activo no se toca (`retenido`): ni se copia, ni se renombra, ni se borra; sigue legible
donde está (el enrutador lee de los dos destinos). Al levantar el bloqueo, repetir la migración lo mueve.

Cada lote y el resultado quedan en la cadena de auditoría con las versiones renombradas.
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.codigos_de_error import error
from app.models.almacen import MODO_PLATAFORMA, MODO_PROPIO, MigracionDeAlmacen
from app.db.bloqueo_legal import bloqueos_activos, documento_retenido
from app.models.documents import DocumentVersion
from app.services.documentos.adjuntos import ALMACEN_DOCUMENTOS
from app.services.s3_service import empresa_de_la_clave

logger = logging.getLogger(__name__)

ABIERTAS = ("pendiente", "en_curso")
REANUDABLES = ("interrumpida", "fallida")
_CAMPOS = ("codigo", "origen", "destino", "estado", "total", "copiados", "omitidos", "retenidos", "fallidos", "error")


def publica(m: MigracionDeAlmacen) -> dict:
    d = {c: getattr(m, c) for c in _CAMPOS}
    hechos = m.copiados + m.omitidos + m.retenidos + m.fallidos
    d["hechos"] = hechos
    d["porcentaje"] = 100 if not m.total else min(100, round(100 * hechos / m.total))
    for c in ("created_at", "updated_at", "terminada_en"):
        valor = getattr(m, c)
        d[c] = valor.isoformat() if valor else None
    return d


def publicas(db: Session, org: str) -> list[dict]:
    filas = (db.query(MigracionDeAlmacen).filter(MigracionDeAlmacen.organization_id == org)
             .order_by(MigracionDeAlmacen.created_at.desc(), MigracionDeAlmacen.codigo.desc()).limit(20).all())
    return [publica(m) for m in filas]


def _versiones(db: Session, org: str):
    return db.query(DocumentVersion).filter(DocumentVersion.organization_id == org,
                                            DocumentVersion.almacen == ALMACEN_DOCUMENTOS)


def _siguiente_codigo(db: Session, org: str) -> str:
    n = db.query(MigracionDeAlmacen).filter(MigracionDeAlmacen.organization_id == org).count()
    return f"MIG-{n + 1:04d}"


def _exigir_destinos(db: Session, org: str) -> dict:
    from app.services import almacen_por_empresa as _alm
    cfg = _alm.leer(db, org)
    if not _alm.completo(cfg):
        raise error(409, "almacen_sin_configurar")
    if _alm.mismo_destino(cfg):
        raise error(409, "almacen_mismo_destino")
    return cfg


def iniciar(db: Session, usuario, org: str, destino: str) -> dict:
    """Crea la migración hacia `destino` (`propio` o `plataforma`) desde el otro y la manda al worker."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if destino not in (MODO_PROPIO, MODO_PLATAFORMA):
        raise error(422, "valor_no_valido", valor=destino)
    _exigir_destinos(db, org)
    abierta = (db.query(MigracionDeAlmacen).filter(MigracionDeAlmacen.organization_id == org,
                                                   MigracionDeAlmacen.estado.in_(ABIERTAS)).first())
    if abierta is not None:
        raise error(409, "almacen_migracion_en_curso", migracion=abierta.codigo)
    origen = MODO_PLATAFORMA if destino == MODO_PROPIO else MODO_PROPIO
    m = MigracionDeAlmacen(organization_id=org, codigo=_siguiente_codigo(db, org), origen=origen, destino=destino,
                           estado="pendiente", total=_versiones(db, org).count(),
                           creada_por=getattr(usuario, "id", None))
    db.add(m)
    db.flush()
    audit_log(db, usuario, "CREATE", "almacen_migracion", m.id, m.codigo, organization_id=org,
              new_values={"origen": origen, "destino": destino, "total": m.total})
    db.commit()
    return _mandar(db, m)


def reanudar(db: Session, usuario, org: str, codigo: str) -> dict:
    """Vuelve a mandar una migración interrumpida o con fallos: sigue desde su cursor (lo hecho no se repite)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    m = (db.query(MigracionDeAlmacen).filter(MigracionDeAlmacen.organization_id == org,
                                             MigracionDeAlmacen.codigo == codigo).first())
    if m is None:
        raise error(404, "no_encontrado", que="migracion_de_almacen")
    if m.estado not in REANUDABLES:
        raise error(409, "almacen_migracion_no_reanudable", migracion=m.codigo, estado=m.estado)
    _exigir_destinos(db, org)
    if m.estado == "fallida":
        # Con fallos se repasa todo desde el principio: lo ya movido sale como `omitido`.
        m.cursor, m.copiados, m.omitidos, m.retenidos, m.fallidos = None, 0, 0, 0, 0
        m.total = _versiones(db, org).count()
    m.estado, m.error = "pendiente", None
    audit_log(db, usuario, "UPDATE", "almacen_migracion", m.id, m.codigo, organization_id=org,
              new_values={"estado": "pendiente", "reanudada_desde": m.cursor})
    db.commit()
    return _mandar(db, m)


def _mandar(db: Session, m: MigracionDeAlmacen) -> dict:
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import encolar
    encolar(ejecutar, migracion_id=m.id, _sesion=db)
    db.refresh(m)
    return publica(m)


# ── Ejecución (worker) ───────────────────────────────────────────────────────

def clave_con_empresa(clave: str, org: str) -> str:
    """La clave con la empresa (`documents/<empresa>/...`); la que ya la lleva, igual."""
    if empresa_de_la_clave(clave):
        return clave
    resto = clave[len("documents/"):] if clave.startswith("documents/") else clave
    return f"documents/{org}/{resto}"


def _ya_esta(destino, clave: str, tamano: Optional[int]) -> bool:
    actual = destino.get_file_size(clave)
    return actual is not None and (tamano is None or actual == tamano)


def _mover(db: Session, version, origen, destino, bloqueos: list) -> tuple[str, bool]:
    """`(resultado, renombrada)` de una versión: copiado | omitido | retenido | fallido."""
    if documento_retenido(db, version.document, bloqueos) is not None:
        return "retenido", False   # bajo bloqueo legal no se toca: sigue legible donde está
    vieja = version.file_key
    nueva = clave_con_empresa(vieja, version.organization_id)
    if not _ya_esta(destino, nueva, version.file_size):
        try:
            datos = origen.get_file_bytes(vieja)
            destino.put_bytes(nueva, datos, version.file_mime_type or "application/octet-stream")
        except Exception:  # un fichero que falla no para la migración; queda contado
            logger.warning("migración de almacén: no se pudo copiar la versión %s", version.id, exc_info=True)
            return "fallido", False
        if destino.get_file_size(nueva) != len(datos):
            return "fallido", False
        resultado = "copiado"
    else:
        resultado = "omitido"
    renombrada = nueva != vieja
    version.file_key, version.s3_url, version.s3_url_expires_at = nueva, None, None
    origen.delete_file(vieja)
    return resultado, renombrada


def _lote(db: Session, m: MigracionDeAlmacen, origen, destino) -> bool:
    """Un lote: mueve, confirma el progreso y el cursor. False si no quedaba nada."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    q = _versiones(db, m.organization_id)
    if m.cursor:
        q = q.filter(DocumentVersion.id > m.cursor)
    versiones = q.order_by(DocumentVersion.id).limit(max(1, int(settings.ALMACEN_MIGRACION_LOTE))).all()
    if not versiones:
        return False
    bloqueos = bloqueos_activos(db, m.organization_id)
    renombradas = []
    for v in versiones:
        resultado, renombrada = _mover(db, v, origen, destino, bloqueos)
        campo = {"copiado": "copiados", "omitido": "omitidos", "retenido": "retenidos"}.get(resultado, "fallidos")
        setattr(m, campo, getattr(m, campo) + 1)
        if renombrada:
            renombradas.append(v.id)
    m.cursor = versiones[-1].id
    audit_log(db, None, "UPDATE", "almacen_migracion", m.id, m.codigo, organization_id=m.organization_id,
              new_values={"copiados": m.copiados, "omitidos": m.omitidos, "retenidos": m.retenidos,
                          "fallidos": m.fallidos, "cursor": m.cursor},
              metadata={"versiones_renombradas": renombradas} if renombradas else None)
    db.commit()
    return True


def ejecutar(db: Session, migracion_id: str) -> Optional[dict]:
    """Ejecuta (o continúa) la migración. Idempotente: solo avanza desde `pendiente` o `en_curso`."""
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware
    from app.services import almacen_por_empresa as _alm
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    m = db.get(MigracionDeAlmacen, migracion_id)
    if m is None or m.estado not in ABIERTAS:
        return None
    m.estado = "en_curso"
    db.commit()
    try:
        cfg = _alm.leer(db, m.organization_id)
        origen, destino = _alm.destino(m.origen, cfg), _alm.destino(m.destino, cfg)
        while _lote(db, m, origen, destino):
            pass
    except Exception as exc:  # queda interrumpida con su cursor: se reanuda
        logger.warning("migración de almacén %s interrumpida", migracion_id, exc_info=True)
        db.rollback()
        m = db.get(MigracionDeAlmacen, migracion_id)
        m.estado, m.error = "interrumpida", str(exc)[:500]
    else:
        m.estado = "fallida" if m.fallidos else "terminada"
        m.terminada_en = utcnow_aware()
    audit_log(db, None, "UPDATE", "almacen_migracion", m.id, m.codigo, organization_id=m.organization_id,
              new_values={"estado": m.estado, "copiados": m.copiados, "omitidos": m.omitidos,
                          "retenidos": m.retenidos, "fallidos": m.fallidos})
    db.commit()
    _alm.olvidar(m.organization_id)
    return publica(m)


__all__ = ["ABIERTAS", "REANUDABLES", "clave_con_empresa", "ejecutar", "iniciar", "publica", "publicas", "reanudar"]
