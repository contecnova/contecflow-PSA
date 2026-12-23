"""Sincroniza una definición de flujo con su proceso del BPM (docs/BPM.md §12.3).

Orquestación: el adaptador del tipo (`adaptadores.py`) lee la definición; el grafo se convierte en
BPMN (`grafo.py`) y el proceso se crea, versiona o archiva con las piezas de siempre del registro de
procesos (`bpmn_process_service.create_process` / `save_new_version`). No hay un segundo catálogo:
el proceso es un `bpmn_processes` más, con `source_kind = "flujo"` y `source_ref = "<tipo>:<id>"`,
y su vínculo en `bpm_flujos_origen`.

Reglas:
- **Huella** (SHA-256 del nombre, la descripción y el grafo normalizado): si no cambia, no hay
  versión nueva (idempotente: arrancar mil veces no crea versiones).
- Cambia la definición → versión nueva del proceso con la nota «sincronizado desde …» y la versión
  del origen, si la tiene. Las versiones anteriores se conservan (evidencia).
- Se borra o desactiva el origen → el proceso se **archiva** (no se borra: sus versiones son
  evidencia). Si vuelve a estar activo, se reactiva.
- Un origen inactivo que nunca tuvo proceso no lo crea.
- Cada alta, versión, archivado y reactivación queda en la auditoría encadenada (`audit_log`,
  recurso `bpmn_process`, acción `SYNC_CREATE` / `SYNC_VERSION` / `ARCHIVE` / `RESTORE`) con el origen, la
  versión y la huella.

Multitenant: todo se acota por `organization_id` explícito además del filtro de la sesión; quien
llama publica la empresa (`con_empresa`).
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.bpmn_process import BPMFlujoOrigen, BPMNProcess, BPMNProcessStatus
from app.services.bpm.flujos import uso as U
from app.services.bpm.flujos.adaptadores import ADAPTADORES, TIPOS, Definicion
from app.services.bpm.flujos.grafo import a_bpmn
from app.db.contexto_de_tenant import con_empresa
from app.models.politicas import Politica
from app.models.user import User
from sqlalchemy import func

logger = logging.getLogger(__name__)

#: `bpmn_processes.source_kind` de los procesos que vienen de un flujo (solo lectura en el BPM).
SOURCE_KIND = "flujo"


def clave_de_proceso(tipo: str, origen_id: str) -> str:
    return f"flujo_{tipo}_{origen_id}"[:120]


def xml_de(clave: str, defn: Definicion) -> str:
    """El XML del proceso: documentación o, en los tipos de la P4, la traducción ejecutable."""
    if defn.ejecutable:
        # import tardío: ciclo con app.services.flujos_comunes.traduccion
        from app.services.flujos_comunes.traduccion import ERRORES
        return a_bpmn(clave, defn.nombre, defn.grafo, ejecutable=True, errores=ERRORES)
    return a_bpmn(clave, defn.nombre, defn.grafo)


def huella(defn: Definicion) -> str:
    datos = {"nombre": defn.nombre, "descripcion": defn.descripcion or "", "grafo": defn.grafo.normalizado()}
    return hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf8")).hexdigest()


def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _auditar(db: Session, accion: str, proc: BPMNProcess, vinculo: BPMFlujoOrigen, **datos) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, None, accion, "bpmn_process", proc.id, proc.name,
              new_values={"origen": {"tipo": vinculo.tipo, "id": vinculo.origen_id},
                          "version": proc.latest_version, "huella": vinculo.huella,
                          "version_origen": vinculo.version_origen, **datos},
              metadata={"sincronizacion": "flujos_en_bpm"})


def vinculo_de(db: Session, org: str, tipo: str, origen_id: str) -> Optional[BPMFlujoOrigen]:
    return (db.query(BPMFlujoOrigen)
            .filter(BPMFlujoOrigen.organization_id == org, BPMFlujoOrigen.tipo == tipo,
                    BPMFlujoOrigen.origen_id == origen_id).first())


def vinculo_del_proceso(db: Session, proc: BPMNProcess) -> Optional[BPMFlujoOrigen]:
    if proc is None or proc.source_kind != SOURCE_KIND or proc.organization_id is None:
        return None
    return (db.query(BPMFlujoOrigen)
            .filter(BPMFlujoOrigen.organization_id == proc.organization_id,
                    BPMFlujoOrigen.process_id == proc.id).first())


def _vinculo_con_proceso(db: Session, org: str, tipo: str, origen_id: str):
    """(vínculo, proceso) del origen; si el proceso ya no existe, el vínculo se borra y ambos son None."""
    vinculo = vinculo_de(db, org, tipo, origen_id)
    if vinculo is None:
        return None, None
    proc = (db.query(BPMNProcess)
            .filter(BPMNProcess.id == vinculo.process_id, BPMNProcess.organization_id == org).first())
    if proc is None:
        # Alguien borró el proceso a mano (o una restauración parcial): el vínculo se rehace.
        db.delete(vinculo)
        db.flush()
        return None, None
    return vinculo, proc


def _archivar(db: Session, vinculo: Optional[BPMFlujoOrigen], proc, defn) -> str:
    """Origen borrado o inactivo: su proceso se archiva (si tenía y no lo estaba ya). Confirma."""
    if vinculo is None or vinculo.estado == "archivado":
        db.commit()
        return "omitido" if vinculo is None else "sin_cambios"
    vinculo.estado = "archivado"
    vinculo.archivado_at = vinculo.sincronizado_at = _ahora()
    proc.status = BPMNProcessStatus.archived
    proc.updated_at = _ahora()
    _auditar(db, "ARCHIVE", proc, vinculo, motivo="origen_borrado" if defn is None else "origen_inactivo")
    db.commit()
    return "archivado"


def _reenlazar_huerfano(db: Session, org: str, tipo: str, origen_id: str, clave: str, defn):
    """(vínculo, proceso) si el proceso existe pero perdió su vínculo; si no, (None, None).

    Se vuelve a enlazar y la huella vacía fuerza una versión con la definición de hoy."""
    huerfano = (db.query(BPMNProcess)
                .filter(BPMNProcess.organization_id == org, BPMNProcess.key == clave,
                        BPMNProcess.source_kind == SOURCE_KIND).first())
    if huerfano is None:
        return None, None
    proc = huerfano
    proc.is_active = True
    proc.status = BPMNProcessStatus.draft
    vinculo = BPMFlujoOrigen(organization_id=org, process_id=proc.id, tipo=tipo, origen_id=origen_id,
                             nombre=defn.nombre[:255], huella="", estado="activo")
    db.add(vinculo)
    db.flush()
    return vinculo, proc


def sincronizar_origen(db: Session, org: str, tipo: str, origen_id: str) -> str:
    """Pone al día el proceso de un origen. Devuelve lo hecho: creado, version, archivado,
    reactivado, sin_cambios u omitido. Confirma la transacción."""
    from app.services import bpmn_process_service as svc

    adaptador = ADAPTADORES.get(tipo)
    if adaptador is None or not org or not origen_id:
        return "omitido"
    defn = adaptador.leer(db, org, origen_id)
    vinculo, proc = _vinculo_con_proceso(db, org, tipo, origen_id)
    if defn is None or not defn.activo:
        return _archivar(db, vinculo, proc, defn)

    nueva = huella(defn)
    clave = clave_de_proceso(tipo, origen_id)
    if vinculo is None:
        vinculo, proc = _reenlazar_huerfano(db, org, tipo, origen_id, clave, defn)
    if vinculo is None:
        xml = xml_de(clave, defn)
        proc = svc.create_process(
            db, name=defn.nombre[:255], category=defn.categoria, key=clave,
            description=(defn.descripcion or None), bpmn_xml=xml, organization_id=org,
            created_by_user_id=None, is_seeded=False, source_kind=SOURCE_KIND,
            source_ref=f"{tipo}:{origen_id}"[:255],
        )
        vinculo = BPMFlujoOrigen(organization_id=org, process_id=proc.id, tipo=tipo, origen_id=origen_id,
                                 nombre=defn.nombre[:255], huella=nueva, version_origen=defn.version_origen,
                                 responsable_user_id=defn.responsable_user_id, estado="activo",
                                 sincronizado_at=_ahora())
        db.add(vinculo)
        db.flush()
        _auditar(db, "SYNC_CREATE", proc, vinculo)
        db.commit()
        return "creado"

    hecho = "sin_cambios"
    if vinculo.estado == "archivado":
        vinculo.estado, vinculo.archivado_at = "activo", None
        proc.status = BPMNProcessStatus.draft
        _auditar(db, "RESTORE", proc, vinculo)
        hecho = "reactivado"
    # Lo que no cambia la huella (responsable, versión del origen) se pone al día sin versión nueva.
    vinculo.responsable_user_id = defn.responsable_user_id
    vinculo.version_origen = defn.version_origen
    proc.category = defn.categoria
    if vinculo.huella != nueva:
        nota = f"sincronizado desde {tipo}" + (f" v{defn.version_origen}" if defn.version_origen else "")
        proc.name = defn.nombre[:255]
        proc.description = defn.descripcion or None
        vinculo.nombre = defn.nombre[:255]
        vinculo.huella = nueva
        vinculo.sincronizado_at = _ahora()
        db.flush()
        # `save_new_version` confirma: la auditoría de la versión va después, con la versión ya numerada.
        svc.save_new_version(db, process_id=proc.id, bpmn_xml=xml_de(clave, defn),
                             notes=nota[:500], created_by_user_id=None)
        db.refresh(proc)
        _auditar(db, "SYNC_VERSION", proc, vinculo)
        hecho = "version" if hecho == "sin_cambios" else hecho
    db.commit()
    return hecho


def sincronizar_empresa(db: Session, org: str) -> dict:
    """Todos los orígenes de la empresa (y los vínculos cuyo origen ya no existe). Idempotente."""
    resumen: dict[str, int] = {}
    for tipo, adaptador in ADAPTADORES.items():
        try:
            ids = set(adaptador.ids(db, org))
        except Exception:  # un tipo que falla no impide los demás
            logger.warning("flujos en BPM: no se pudieron listar los %s de %s", tipo, org, exc_info=True)
            db.rollback()
            continue
        ids |= {i for (i,) in db.query(BPMFlujoOrigen.origen_id)
                .filter(BPMFlujoOrigen.organization_id == org, BPMFlujoOrigen.tipo == tipo)}
        for origen_id in sorted(ids):
            try:
                hecho = sincronizar_origen(db, org, tipo, origen_id)
            except Exception:  # un origen roto no para el resto
                logger.warning("flujos en BPM: no se pudo sincronizar %s %s de %s", tipo, origen_id, org, exc_info=True)
                db.rollback()
                hecho = "error"
            resumen[hecho] = resumen.get(hecho, 0) + 1
    return resumen


def sincronizar_todas(db: Session) -> dict:
    """Arranque: todas las empresas activas, cada una con su contexto. Devuelve {org: resumen}."""
    # import tardío: los tests sustituyen `organizaciones_activas`
    from app.services.trabajos_de_fondo import organizaciones_activas

    total: dict = {}
    for org in organizaciones_activas(db):
        with con_empresa(db, org):
            r = sincronizar_empresa(db, org)
        if any(k in r for k in ("creado", "version", "archivado", "reactivado")):
            total[org] = r
    return total


def sincronizar_en_fondo(db: Session, tipo: str, clave: str) -> str:
    """Lo encola el enganche tras confirmar un cambio (`app/db/flujos_en_bpm.py`). La empresa la publica
    `segundo_plano` en la sesión (`_organizacion`); idempotente (huella) y solo con ids."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    adaptador = ADAPTADORES.get(tipo)
    if not org or adaptador is None:
        return "omitido"
    origen_id = adaptador.resolver(db, clave)
    if not origen_id:
        return "omitido"
    return sincronizar_origen(db, org, tipo, origen_id)


# ── Lectura para la pantalla ─────────────────────────────────────────────────

def origenes_de(db: Session, procesos: list) -> dict[str, dict]:
    """{process_id: origen serializado} de los procesos que vienen de un flujo (una consulta + nombres)."""

    ids = [p.id for p in procesos if p.source_kind == SOURCE_KIND]
    if not ids:
        return {}
    vinculos = db.query(BPMFlujoOrigen).filter(BPMFlujoOrigen.process_id.in_(ids)).all()
    personas = {u.id: u.full_name for u in db.query(User).filter(
        User.id.in_({v.responsable_user_id for v in vinculos if v.responsable_user_id}))} if vinculos else {}
    salida = {}
    for v in vinculos:
        defn_editor = _editor(db, v)
        salida[v.process_id] = {
            "tipo": v.tipo, "origen_id": v.origen_id, "estado": v.estado, "huella": v.huella,
            "version_origen": v.version_origen,
            "responsable": ({"id": v.responsable_user_id, "nombre": personas.get(v.responsable_user_id)}
                            if v.responsable_user_id else None),
            "sincronizado_at": v.sincronizado_at.isoformat() if v.sincronizado_at else None,
            "editor": defn_editor,
        }
    return salida


def _editor(db: Session, v: BPMFlujoOrigen) -> dict:
    """Dónde se edita (sin leer la definición entera)."""
    if v.tipo == "disenador_sd":
        return {"ruta": f"/sd/workflow-designer?id={v.origen_id}"}
    if v.tipo in ("automatizacion_regla", "automatizacion_flujo"):
        return {"ruta": "/automations"}
    if v.tipo == "politica":
        fila = db.query(Politica.dominio).filter(Politica.familia_id == v.origen_id,
                                                 Politica.organization_id == v.organization_id).first()
        return {"seccion": "policies", **({"consulta": f"dominio={fila[0]}"} if fila else {})}
    return {"seccion": {"aprobacion": "approval-workflows", "demanda": "demanda",
                        "estados_proyecto": "project-workflows", "ciclo_ticket": "sd"}.get(v.tipo, "")}


def uso_del_proceso(db: Session, proc: BPMNProcess, dias: int = U.DIAS_POR_DEFECTO) -> Optional[dict]:
    """Cifras medidas del flujo de origen del proceso (None si el proceso no viene de un flujo)."""
    v = vinculo_del_proceso(db, proc)
    if v is None:
        return None
    dias = max(1, min(int(dias or U.DIAS_POR_DEFECTO), U.DIAS_MAXIMO))
    desde = _ahora() - timedelta(days=dias)
    adaptador = ADAPTADORES.get(v.tipo)
    medido = adaptador.uso(db, v.organization_id, v.origen_id, desde) if adaptador else U.sin_ejecuciones()
    return {"tipo": v.tipo, **medido.a_dict(dias)}


def resumen_de_procesos(db: Session, org: str) -> dict:
    """Para la evidencia de Certificaciones (`procesos_documentados`): procesos de la empresa en el BPM,
    los que vienen de flujos y si cada uno tiene responsable y versión (medido, no declarado)."""
    procesos = (db.query(BPMNProcess.id, BPMNProcess.source_kind, BPMNProcess.latest_version, BPMNProcess.owner,
                         BPMNProcess.status)
                .filter(BPMNProcess.organization_id == org, BPMNProcess.is_active.is_(True)).all())
    activos = [p for p in procesos if p.status != BPMNProcessStatus.archived]
    vinculos = (db.query(BPMFlujoOrigen.tipo, BPMFlujoOrigen.estado, BPMFlujoOrigen.responsable_user_id,
                         func.count(BPMFlujoOrigen.id))
                .filter(BPMFlujoOrigen.organization_id == org)
                .group_by(BPMFlujoOrigen.tipo, BPMFlujoOrigen.estado, BPMFlujoOrigen.responsable_user_id).all())
    por_tipo: dict[str, int] = {t: 0 for t in TIPOS}
    sin_responsable = 0
    for tipo, estado, responsable, n in vinculos:
        if estado == "activo":
            por_tipo[tipo] = por_tipo.get(tipo, 0) + n
            if not responsable:
                sin_responsable += n
    propios_sin_responsable = sum(1 for p in activos if p.source_kind != SOURCE_KIND and not p.owner)
    return {"procesos_activos": len(activos),
            "de_flujos": sum(por_tipo.values()), "de_flujos_por_tipo": por_tipo,
            "de_flujos_sin_responsable": sin_responsable,
            "propios_sin_responsable": propios_sin_responsable,
            "con_varias_versiones": sum(1 for p in activos if (p.latest_version or 1) > 1)}
