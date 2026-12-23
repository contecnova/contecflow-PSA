"""Solicitudes de actualización de la plataforma, guardadas en la cadena de auditoría (PENDIENTE 53).

La versión es de la **instalación**, no de una empresa: solo decide el superadministrador de plataforma
(`require_superadmin`, capacidad `plataforma.actualizaciones`). Por eso no hay tabla nueva: cada solicitud es una
serie de sucesos de la cadena HMAC de la plataforma (`audit_logs` con `organization_id` NULL, recurso
`actualizacion_de_plataforma`) y su estado se deduce leyéndolos en orden:

    ACTUALIZACION_PROPUESTA → ACTUALIZACION_APROBADA → ACTUALIZACION_PASO… → ACTUALIZACION_RESULTADO
                            ↘ ACTUALIZACION_RECHAZADA

Así el historial está donde manda CLAUDE.md (la cadena, no tablas sueltas), a prueba de manipulación, y la
aprobación queda firmada por la misma cadena. Las consultas al origen dejan `ACTUALIZACION_CONSULTA`.

Separación de funciones: quien propone no aprueba (y el ejecutor lo vuelve a comprobar en la orden firmada).
Los pasos del ejecutor llegan por su diario (`ejecutor.Diario`) y se incorporan a la cadena al leer el estado: si
la actualización se revierte y la base vuelve a la copia previa, lo que se hubiera escrito en ella se perdería.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.core.config import settings
from app.models.enterprise import AuditLog
from app.models.user import User
from app.services.acceso_de_superadmin import fila_de_plataforma
from app.core import actualizaciones_ajustes as aj
from app.services.actualizaciones import ejecutor as eje
from app.services.actualizaciones import firma as fir
from app.services.actualizaciones import origen as ori
from app.services.actualizaciones import versiones as ver
from app.services.audit import audit_log, metadatos

logger = logging.getLogger(__name__)

RECURSO = "actualizacion_de_plataforma"
A_CONSULTA = "ACTUALIZACION_CONSULTA"
A_PROPUESTA = "ACTUALIZACION_PROPUESTA"
A_APROBADA = "ACTUALIZACION_APROBADA"
A_RECHAZADA = "ACTUALIZACION_RECHAZADA"
A_PASO = "ACTUALIZACION_PASO"
A_RESULTADO = "ACTUALIZACION_RESULTADO"
ACTIVAS = ("propuesta", "aprobada", "en_curso")
RAIZ = Path(__file__).resolve().parents[3]
NOMBRE_DEL_EJECUTOR = "Ejecutor de actualizaciones"

_cache: dict = {"t": 0.0, "lista": None, "error": None, "fecha": None}
_cerrojo = threading.Lock()


def _ajustes() -> dict:
    return aj.de_settings(settings)


def trabajo() -> Path:
    return eje.carpeta_de_trabajo(RAIZ, _ajustes())


def instalada() -> dict:
    return eje.leer_instalada(RAIZ, _ajustes())


def _tipo_de_origen(origen: str) -> str:
    return "carpeta" if ori._es_carpeta(origen) else "github"


# ── Cadena ────────────────────────────────────────────────────────────────────

def _auditar(db: Session, user, accion: str, solicitud_id: Optional[str], codigo: Optional[str], meta: dict) -> None:
    with fila_de_plataforma(db):
        audit_log(db, user, accion, RECURSO, solicitud_id, codigo, metadata=meta, organization_id=None,
                  user_name=None if user else NOMBRE_DEL_EJECUTOR, action_literal=True)
        db.flush()


def _sucesos(db: Session) -> list:
    with fila_de_plataforma(db):
        return (db.query(AuditLog)
                .filter(AuditLog.resource == RECURSO, AuditLog.organization_id.is_(None),
                        AuditLog.action != A_CONSULTA)
                .order_by(AuditLog.created_at, AuditLog.seq).all())


def _plegar(sucesos: list) -> list[dict]:
    """Estado de cada solicitud a partir de sus sucesos (en orden)."""
    por_id: dict[str, dict] = {}
    for s in sucesos:
        m = metadatos(s)
        if s.action == A_PROPUESTA:
            por_id[s.resource_id] = {
                "id": s.resource_id, "codigo": s.resource_name, "desde": m.get("desde"), "hasta": m.get("hasta"),
                "motivo": m.get("motivo"), "referencia_cab": m.get("referencia_cab"), "estado": "propuesta",
                "propuesta_por": s.user_id, "propuesta_por_nombre": s.user_name, "propuesta_el": s.created_at,
                "aprobada_por_nombre": None, "aprobada_el": None, "comentario": None, "pasos": [], "resultado": None,
            }
            continue
        sol = por_id.get(s.resource_id)
        if sol is None:
            continue
        if s.action == A_APROBADA:
            sol.update(estado="aprobada", aprobada_por=s.user_id, aprobada_por_nombre=s.user_name,
                       aprobada_el=s.created_at, comentario=m.get("comentario"))
        elif s.action == A_RECHAZADA:
            sol.update(estado="rechazada", rechazada_por_nombre=s.user_name, rechazada_el=s.created_at,
                       comentario=m.get("motivo"))
        elif s.action == A_PASO:
            sol["pasos"].append({k: m.get(k) for k in ("n", "paso", "estado", "detalle", "fecha")})
            if sol["estado"] == "aprobada":
                sol["estado"] = "en_curso"
        elif s.action == A_RESULTADO:
            sol.update(estado=m.get("estado") or "fallida", resultado={k: m.get(k) for k in ("estado", "paso", "motivo", "fecha")})
    return sorted(por_id.values(), key=lambda x: x["codigo"] or "", reverse=True)


def solicitudes(db: Session) -> list[dict]:
    return _plegar(_sucesos(db))


def _buscar(db: Session, codigo: str) -> dict:
    sol = next((s for s in solicitudes(db) if s["codigo"] == codigo), None)
    if sol is None:
        raise error(404, "no_encontrado", que="solicitud_de_actualizacion")
    return sol


# ── Origen (consulta auditada) ────────────────────────────────────────────────

def consultar(db: Session, user, *, forzar: bool = False) -> dict:
    """Versiones publicadas. Se guarda en memoria `ACTUALIZACIONES_CONSULTA_CADA_S`; cada consulta real al origen
    queda en la cadena (`ACTUALIZACION_CONSULTA`), también si falla."""
    ajustes = _ajustes()
    with _cerrojo:
        fresca = _cache["lista"] is not None and time.time() - _cache["t"] < aj.entero(ajustes, "ACTUALIZACIONES_CONSULTA_CADA_S")
        if fresca and not forzar:
            return dict(_cache)
        origen = str(ajustes.get("ACTUALIZACIONES_ORIGEN") or "")
        lista, fallo = None, None
        try:
            lista = ori.publicadas(origen, token=str(ajustes.get("ACTUALIZACIONES_TOKEN") or ""),
                                   timeout=aj.entero(ajustes, "ACTUALIZACIONES_TIMEOUT_S"),
                                   prepublicaciones=bool(ajustes.get("ACTUALIZACIONES_PREPUBLICACIONES")))
        except ori.OrigenNoDisponible as e:
            fallo = str(e)
        _cache.update(t=time.time(), lista=lista, error=fallo, fecha=eje.ahora())
        _auditar(db, user, A_CONSULTA, None, None, {
            "origen": _tipo_de_origen(origen), "instalada": instalada()["version"], "publicadas": len(lista or []),
            "ultima": (lista or [{}])[-1].get("version") if lista else None, "error": fallo})
        db.commit()
        return dict(_cache)


def olvidar_consulta() -> None:
    _cache.update(t=0.0, lista=None, error=None, fecha=None)


def _plan(lista: Optional[list]) -> Optional[dict]:
    if lista is None:
        return None
    return ver.plan(instalada()["version"], [p["version"] for p in lista])


# ── Diario del ejecutor → cadena ──────────────────────────────────────────────

def incorporar_diario(db: Session) -> int:
    """Lleva a la cadena los pasos y el resultado que el ejecutor ha apuntado y aún no están. Devuelve cuántos."""
    carpeta = trabajo()
    cerrojo = carpeta / "incorporar.lock"
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        if cerrojo.exists() and time.time() - cerrojo.stat().st_mtime > 300:
            cerrojo.unlink()
        fd = os.open(cerrojo, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return 0
    os.close(fd)
    nuevos = 0
    try:
        for sol in solicitudes(db):
            if sol["estado"] not in ("aprobada", "en_curso"):
                continue
            for fila in eje.leer_diario(carpeta, sol["id"])[len(sol["pasos"]):]:
                _auditar(db, None, A_PASO, sol["id"], sol["codigo"], fila)
                nuevos += 1
            resultado = eje.leer_resultado(carpeta, sol["id"])
            if resultado:
                _auditar(db, None, A_RESULTADO, sol["id"], sol["codigo"], resultado)
                nuevos += 1
                olvidar_consulta()
        if nuevos:
            db.commit()
    finally:
        cerrojo.unlink(missing_ok=True)
    return nuevos


# ── Proponer, aprobar, rechazar ───────────────────────────────────────────────

def _activa(db: Session) -> Optional[dict]:
    return next((s for s in solicitudes(db) if s["estado"] in ACTIVAS), None)


def proponer(db: Session, user, version: str, motivo: str, referencia_cab: Optional[str]) -> dict:
    motivo = (motivo or "").strip()
    if len(motivo) < 5:
        raise error(422, "act_motivo")
    if bool(settings.ACTUALIZACIONES_EXIGIR_CAB) and not (referencia_cab or "").strip():
        raise error(422, "act_falta_cab")
    activa = _activa(db)
    if activa:
        raise error(409, "act_en_curso", solicitud=activa["codigo"])
    consulta = consultar(db, user)
    if consulta["lista"] is None:
        raise error(503, "act_origen_no_disponible")
    actual = instalada()["version"]
    destino = ver.normalizar(version or "")
    if not ver.destino_permitido(actual, destino, [p["version"] for p in consulta["lista"]]):
        plan = _plan(consulta["lista"])
        raise error(422, "act_no_permitida", version=destino, instalada=actual,
                    recomendada=(plan or {}).get("recomendada") or "—")
    n = sum(1 for s in _sucesos(db) if s.action == A_PROPUESTA)
    sid, codigo = str(uuid.uuid4()), f"ACT-{n + 1:04d}"
    _auditar(db, user, A_PROPUESTA, sid, codigo, {"desde": actual, "hasta": destino, "motivo": motivo[:2000],
                                                  "referencia_cab": (referencia_cab or "").strip()[:200] or None})
    db.commit()
    return _buscar(db, codigo)


def aprobar(db: Session, user, codigo: str, comentario: Optional[str]) -> dict:
    sol = _buscar(db, codigo)
    if sol["estado"] != "propuesta":
        raise error(409, "act_estado", solicitud=codigo)
    if sol["propuesta_por"] and sol["propuesta_por"] == getattr(user, "id", None):
        raise error(403, "act_sod")
    actual = instalada()["version"]
    if ver.normalizar(actual) != ver.normalizar(sol["desde"] or ""):
        raise error(409, "act_instalada_cambio", instalada=actual, desde=sol["desde"])
    ajustes = _ajustes()
    orden = eje.firmar_orden({
        "id": sol["id"], "codigo": codigo, "desde": sol["desde"], "hasta": sol["hasta"],
        "propuesta_por": sol["propuesta_por"], "aprobada_por": user.id, "aprobada_el": eje.ahora(),
    }, str(ajustes.get("SECRET_KEY") or ""))
    eje.escribir_orden(trabajo(), orden)
    modo_ejecutor = str(ajustes.get("ACTUALIZACIONES_EJECUTOR") or "anfitrion")
    _auditar(db, user, A_APROBADA, sol["id"], codigo, {"comentario": (comentario or "").strip()[:2000] or None,
                                                       "ejecutor": modo_ejecutor, "desde": sol["desde"],
                                                       "hasta": sol["hasta"]})
    db.commit()
    if modo_ejecutor == "proceso":
        lanzar_ejecutor()
    return _buscar(db, codigo)


def lanzar_ejecutor() -> None:
    """Modo `proceso` (instalaciones locales): el ejecutor en segundo plano y en su propia sesión del sistema, para
    que sobreviva al reinicio de la API que él mismo provoca."""
    carpeta = trabajo()
    carpeta.mkdir(parents=True, exist_ok=True)
    registro = open(carpeta / "ejecutor.log", "a", encoding="utf-8")  # lo hereda el hijo
    opciones = {"creationflags": 0x00000008} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, str(RAIZ / "scripts" / "actualizar.py"), "aplicar"], cwd=RAIZ,
                     stdout=registro, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **opciones)


def rechazar(db: Session, user, codigo: str, motivo: str) -> dict:
    sol = _buscar(db, codigo)
    if sol["estado"] != "propuesta":
        raise error(409, "act_estado", solicitud=codigo)
    if len((motivo or "").strip()) < 5:
        raise error(422, "act_motivo")
    _auditar(db, user, A_RECHAZADA, sol["id"], codigo, {"motivo": motivo.strip()[:2000]})
    db.commit()
    return _buscar(db, codigo)


# ── Lo que falta para poder actualizar (PENDIENTE 160) ────────────────────────

def firmantes_validos(ajustes: dict) -> int:
    """Firmantes Ed25519 que admitiría la verificación del ejecutor (sin ellos, se rechaza todo paquete)."""
    ruta = Path(str(ajustes.get("ACTUALIZACIONES_FIRMANTES") or aj.DEFECTOS["ACTUALIZACIONES_FIRMANTES"]))
    ruta = ruta if ruta.is_absolute() else RAIZ / ruta
    try:
        return len(fir.leer_firmantes(ruta.read_text(encoding="utf-8")))
    except OSError:
        return 0


def superadmins_activos(db: Session) -> int:
    with fila_de_plataforma(db):
        return db.query(User).filter(User.is_superadmin.is_(True), User.is_active.is_(True)).count()


def avisos(db: Session, ajustes: dict) -> list[dict]:
    """Lo que impediría completar una actualización, para que la pantalla lo diga antes de proponer nada."""
    lista = []
    if firmantes_validos(ajustes) == 0:
        lista.append({"clave": "sin_firmantes"})
    if superadmins_activos(db) < 2:
        lista.append({"clave": "sin_segundo_aprobador"})
    if str(ajustes.get("ACTUALIZACIONES_EJECUTOR") or "anfitrion") == "anfitrion":
        latido = eje.leer_latido(trabajo())
        if not eje.ejecutor_activo(trabajo()):
            lista.append({"clave": "sin_ejecutor", "ultimo": latido.get("fecha")})
    return lista


# ── Lo que ve la pantalla (sin identificadores) ───────────────────────────────

def publica(sol: dict) -> dict:
    """Solicitud para la pantalla: código y nombres, nunca ids."""
    return {k: v for k, v in sol.items() if k not in ("id", "propuesta_por", "aprobada_por")}


def estado(db: Session, user, *, forzar: bool = False) -> dict:
    incorporar_diario(db)
    consulta = consultar(db, user, forzar=forzar)
    inst = instalada()
    plan = _plan(consulta["lista"])
    permitidas = set((plan or {}).get("permitidas") or [])
    publicadas = [{"version": p["version"], "fecha": p.get("fecha"), "notas": p.get("notas") or "",
                   "permitida": p["version"] in permitidas,
                   "instalada": p["version"] == ver.normalizar(inst["version"])}
                  for p in reversed(consulta["lista"] or [])]
    ajustes = _ajustes()
    return {
        "instalada": inst["version"], "historial": list(reversed(inst.get("historial") or [])),
        "plan": plan, "publicadas": publicadas, "consultado_el": consulta.get("fecha"), "error_origen": consulta.get("error"),
        # PENDIENTE 160: lista vacía sin error ≠ «al día»: no hay con qué comparar.
        "sin_publicadas": consulta.get("lista") == [] and not consulta.get("error"),
        "avisos": avisos(db, ajustes),
        "solicitudes": [publica(s) for s in solicitudes(db)],
        "ejecutor": str(ajustes.get("ACTUALIZACIONES_EJECUTOR") or "anfitrion"),
        "modo": str(ajustes.get("ACTUALIZACIONES_MODO") or "docker"),
        "origen": _tipo_de_origen(str(ajustes.get("ACTUALIZACIONES_ORIGEN") or "")),
        "exigir_cab": bool(ajustes.get("ACTUALIZACIONES_EXIGIR_CAB")),
    }


def aviso(db: Session, user) -> dict:
    """Para el aviso de la aplicación: hay versión nueva y si es obligatoria (fuera de N-1)."""
    # 09-12-2026: el aviso se pide en cada pantalla; si la carpeta de trabajo no se puede escribir (instalación mal
    # montada) se registra y el aviso sigue respondiendo, en vez de un 500 en toda la aplicación. El diario no se
    # pierde: se incorpora en la siguiente llamada que pueda (y en la pantalla de Actualizaciones, que sí falla).
    try:
        incorporar_diario(db)
    except OSError:
        logger.warning("actualizaciones: no se puede usar ACTUALIZACIONES_DIR (%s); el diario queda para luego",
                       trabajo(), exc_info=True)
    plan = _plan(consultar(db, user)["lista"]) or {}
    return {"instalada": instalada()["version"], "hay_nueva": bool(plan.get("hay_nueva")),
            "obligatoria": bool(plan.get("fuera_de_n1")), "ultima": plan.get("ultima"),
            "recomendada": plan.get("recomendada")}
