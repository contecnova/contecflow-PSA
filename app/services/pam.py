"""Elevación temporal de privilegios (JIT) — PENDIENTE 54 (09-12-2026), docs/seguridad/elevacion_temporal.md.

- Pedir: capacidades del catálogo que la persona NO tiene por su rol (solo de empresa: las de plataforma y las de la
  propia elevación, `pam.*`, nunca), con motivo y minutos (máximo `PAM_MINUTOS_MAX`). Una petición sin decidir
  caduca a las `PAM_SOLICITUD_CADUCA_HORAS`.
- Aprobar o rechazar: otra persona con `pam.aprobar` POR SU ROL (nunca elevada) — quien pide no aprueba (SoD,
  409 `pam_sod_misma_persona`). Al aprobar empieza la ventana (`empieza_el`..`caduca_el`).
- Terminar: quien la pidió puede cancelarla (pendiente) o darla por acabada (activa); un aprobador la revoca.
- Caducidad automática: fuera de la ventana no cuenta nunca (se comprueba en cada uso) y la tarea
  `pam-caducar` la marca `caducada` con su rastro.
- Registro: cada petición atendida con una capacidad elevada (lecturas incluidas) deja `ELEVATED_ACCESS` en la
  cadena de auditoría de la empresa (método, ruta sin consulta, capacidad, código), en una sesión aparte que se
  confirma en el acto; y todo lo que se audite en esa petición lleva `elevation` en sus metadatos.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.services.audit import audit_log
from app.models.pam import ElevacionDePrivilegios as E
from app.models.user import User

logger = logging.getLogger(__name__)

RECURSO = "pam_elevaciones"
ACCION_DE_USO = "ELEVATED_ACCESS"
_CACHE = "pam_elevaciones"
_CACHE_SEGUNDOS = 30


def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _aware(valor: Optional[datetime]) -> Optional[datetime]:
    if valor is None or valor.tzinfo:
        return valor
    return valor.replace(tzinfo=timezone.utc)


def _ajuste(db, clave: str, org, tipo=int):
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_runtime_bool`
    from app.services.settings_service import get_runtime_bool, get_runtime_int, get_runtime_str
    lector = {int: get_runtime_int, bool: get_runtime_bool, str: get_runtime_str}[tipo]
    leido = lector(db, clave, org)
    return leido if leido is not None else getattr(settings, clave)


def _olvidar(db) -> None:
    (getattr(db, "info", None) or {}).pop(_CACHE, None)


# ── Lo que se puede pedir ─────────────────────────────────────────────────────

def elevables(db, user) -> list[str]:
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import CAPACIDADES, capacidades_de
    propias = set(capacidades_de(db, user))
    lista = (_ajuste(db, "PAM_CAPACIDADES_ELEVABLES", user.organization_id, str) or "").strip()
    permitidas = {c.strip() for c in lista.split(",") if c.strip()} if lista else None
    return sorted(n for n, c in CAPACIDADES.items()
                  if c.roles and not n.startswith("pam.") and n not in propias
                  and (permitidas is None or n in permitidas))


# ── Activas (se usan en cada guarda) ──────────────────────────────────────────

def _activas_de(db, user) -> dict[str, tuple[str, str]]:
    """{capacidad: (id, código)} de las elevaciones activas de `user` AHORA (caché corta en la sesión)."""
    cache = db.info.setdefault(_CACHE, {})
    guardada = cache.get(user.id)
    if guardada and guardada[0] > time.monotonic():
        return guardada[1]
    ahora = _ahora()
    mapa: dict[str, tuple[str, str]] = {}
    caduca_antes = None
    for e in db.query(E).filter(E.organization_id == user.organization_id, E.user_id == user.id,
                                E.estado == "activa").all():
        fin = _aware(e.caduca_el)
        if fin is None or fin <= ahora:
            continue
        caduca_antes = min(caduca_antes or fin, fin)
        for capacidad in e.capacidades or []:
            mapa.setdefault(capacidad, (e.id, e.codigo))
    vida = _CACHE_SEGUNDOS if caduca_antes is None else min(_CACHE_SEGUNDOS, (caduca_antes - ahora).total_seconds())
    cache[user.id] = (time.monotonic() + max(0.0, vida), mapa)
    return mapa


def capacidades_elevadas(db, user) -> list[str]:
    if db is None or getattr(user, "is_superadmin", False) or not getattr(user, "organization_id", None):
        return []
    try:
        return sorted(_activas_de(db, user))
    except Exception:  # sin la tabla (base antigua): sin elevaciones
        logger.debug("pam: sin elevaciones legibles", exc_info=True)
        return []


def elevacion_para(db, user, capacidad: str) -> Optional[tuple[str, str]]:
    if db is None or getattr(user, "is_superadmin", False) or not getattr(user, "organization_id", None):
        return None
    try:
        return _activas_de(db, user).get(capacidad)
    except Exception:
        logger.debug("pam: sin elevaciones legibles", exc_info=True)
        return None


def registrar_uso(db, request, user, elevacion: tuple[str, str], capacidad: str) -> None:
    """`ELEVATED_ACCESS` en una sesión aparte (queda aunque la petición falle). Nunca rompe la petición."""
    elevacion_id, codigo = elevacion
    db.info["elevacion"] = codigo
    estado = getattr(request, "state", None)
    hechas = getattr(estado, "pam_registradas", None) if estado is not None else None
    if hechas is not None and (codigo, capacidad) in hechas:
        return
    try:
        from app.db.session import SessionLocal, publicar_empresa
        from app.models.enterprise import AuditLog
        from app.models.pam import ElevacionDePrivilegios as E
        metodo = (getattr(request, "method", "") or "").upper()
        ruta = request.url.path if getattr(request, "url", None) is not None else ""
        cliente = getattr(request, "client", None)
        cabeceras = getattr(request, "headers", {}) or {}
        propia = SessionLocal()
        try:
            publicar_empresa(propia, user.organization_id)
            propia.add(AuditLog(organization_id=user.organization_id, user_id=user.id,
                                user_name=getattr(user, "full_name", None), action=ACCION_DE_USO, resource=RECURSO,
                                resource_id=elevacion_id, resource_name=f"{codigo} {metodo} {ruta}"[:255],
                                metadata_=json.dumps({"elevation": codigo, "capacidad": capacidad, "metodo": metodo,
                                                      "ruta": ruta[:500]}),
                                ip_address=(cliente.host if cliente else None),
                                user_agent=(cabeceras.get("user-agent") or "")[:500] or None))
            fila = propia.get(E, elevacion_id)
            if fila is not None:
                fila.usos = (fila.usos or 0) + 1
            propia.commit()
        finally:
            propia.close()
        if estado is not None:
            if hechas is None:
                hechas = set()
                estado.pam_registradas = hechas
            hechas.add((codigo, capacidad))
    except Exception:
        logger.warning("pam: no se pudo registrar el uso de la elevación %s", codigo, exc_info=True)


# ── Flujo ─────────────────────────────────────────────────────────────────────

def _ver(db, e) -> dict:
    ids = [x for x in (e.user_id, e.decidida_por_user_id, e.terminada_por_user_id) if x]
    nombres = {u.id: u.full_name for u in db.query(User).filter(User.organization_id == e.organization_id, User.id.in_(ids))}
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import nombre_de_capacidad
    ahora = _ahora()
    vigente = e.estado == "activa" and _aware(e.caduca_el) is not None and _aware(e.caduca_el) > ahora
    return {"codigo": e.codigo, "solicitante": nombres.get(e.user_id), "es_mia": False,
            "capacidades": list(e.capacidades or []),
            "capacidades_nombres": [nombre_de_capacidad(c) for c in e.capacidades or []],
            "motivo": e.motivo, "minutos": e.minutos,
            "estado": "caducada" if e.estado == "activa" and not vigente else e.estado,
            "pedida_el": e.created_at, "solicitud_caduca_el": e.solicitud_caduca_el,
            "decidida_por": nombres.get(e.decidida_por_user_id), "decidida_el": e.decidida_el,
            "comentario": e.comentario, "empieza_el": e.empieza_el, "caduca_el": e.caduca_el,
            "terminada_por": nombres.get(e.terminada_por_user_id), "terminada_el": e.terminada_el,
            "motivo_fin": e.motivo_fin, "usos": e.usos or 0}


def _por_codigo(db, user, codigo: str):
    e = db.query(E).filter(E.organization_id == user.organization_id, E.codigo == codigo).first()
    if e is None:
        raise error(404, "pam_elevacion_no_encontrada", elevacion=codigo)
    return e


def _puede_aprobar(db, user) -> bool:
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import capacidades_de
    return "pam.aprobar" in capacidades_de(db, user)


def listar(db, user) -> dict:
    """Las mías y, a quien aprueba, las de toda la empresa."""
    caducar(db, user.organization_id)
    aprueba = _puede_aprobar(db, user)
    q = db.query(E).filter(E.organization_id == user.organization_id)
    if not aprueba:
        q = q.filter(E.user_id == user.id)
    filas = []
    for e in q.order_by(E.created_at.desc()).limit(500).all():
        d = _ver(db, e)
        d["es_mia"] = e.user_id == user.id
        filas.append(d)
    org = user.organization_id
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import CAPACIDADES
    # Código y nombre de cada capacidad (la descripción del catálogo, como la pantalla de roles).
    return {"elevaciones": filas, "puede_aprobar": aprueba,
            "elevables": [{"capacidad": n, "descripcion": CAPACIDADES[n].descripcion} for n in elevables(db, user)],
            "activa": bool(_ajuste(db, "PAM_ELEVACION_ACTIVA", org, bool)),
            "minutos_por_defecto": int(_ajuste(db, "PAM_MINUTOS_POR_DEFECTO", org)),
            "minutos_max": int(_ajuste(db, "PAM_MINUTOS_MAX", org)),
            "motivo_min": int(_ajuste(db, "PAM_MOTIVO_MIN_CARACTERES", org)),
            "solicitud_caduca_horas": int(_ajuste(db, "PAM_SOLICITUD_CADUCA_HORAS", org))}


def pedir(db, user, capacidades: list[str], motivo: str, minutos: Optional[int]) -> dict:
    org = user.organization_id
    if not _ajuste(db, "PAM_ELEVACION_ACTIVA", org, bool):
        raise error(409, "pam_desactivada")
    pedidas = sorted({c for c in (capacidades or []) if c})
    if not pedidas:
        raise error(422, "pam_sin_capacidades")
    validas = set(elevables(db, user))
    malas = [c for c in pedidas if c not in validas]
    if malas:
        raise error(422, "pam_capacidad_no_elevable", capacidades=", ".join(malas))
    motivo = (motivo or "").strip()
    minimo = int(_ajuste(db, "PAM_MOTIVO_MIN_CARACTERES", org))
    if len(motivo) < minimo:
        raise error(422, "pam_motivo_corto", minimo=minimo)
    maximo = int(_ajuste(db, "PAM_MINUTOS_MAX", org))
    minutos = int(minutos or _ajuste(db, "PAM_MINUTOS_POR_DEFECTO", org))
    if not 1 <= minutos <= maximo:
        raise error(422, "pam_minutos_fuera_de_rango", maximo=maximo)
    abierta = db.query(E.codigo).filter(E.organization_id == org, E.user_id == user.id,
                                        E.estado == "pendiente").first()
    if abierta:
        raise error(409, "pam_ya_pendiente", elevacion=abierta[0])
    n = db.query(E).filter(E.organization_id == org).count()
    e = E(organization_id=org, codigo=f"ELV-{n + 1:04d}", user_id=user.id, capacidades=pedidas, motivo=motivo,
          minutos=minutos, estado="pendiente",
          solicitud_caduca_el=_ahora() + timedelta(hours=int(_ajuste(db, "PAM_SOLICITUD_CADUCA_HORAS", org))))
    db.add(e)
    db.flush()
    audit_log(db, user, "REQUEST", RECURSO, e.id, e.codigo,
              new_values={"capacidades": pedidas, "minutos": minutos, "motivo": motivo}, organization_id=org)
    db.commit()
    _avisar_aprobadores(db, user, e)
    return _ver(db, e)


def _avisar_aprobadores(db, user, e) -> None:
    """Aviso en la aplicación a quien puede aprobar (sin romper la petición si el aviso falla)."""
    try:
        from app.core.capacidades import capacidades_de
        from app.models.user import User
        from app.services.notifications import notify_user
        datos = {"codigo": e.codigo, "solicitante": user.full_name}
        for otro in db.query(User).filter(User.organization_id == user.organization_id, User.is_active.is_(True),
                                          User.id != user.id).all():
            if "pam.aprobar" in capacidades_de(db, otro):
                notify_user(db, otro.id, "pam_elevacion", e.codigo, resource=RECURSO, resource_id=e.id,
                            action_url="/settings/elevaciones",
                            aviso={"titulo": "pam.aviso.pedida", "cuerpo": None, "params": datos})
        db.commit()
    except Exception:
        logger.info("pam: aviso a aprobadores no enviado", exc_info=True)


def decidir(db, user, codigo: str, aprobar: bool, comentario: Optional[str]) -> dict:
    caducar(db, user.organization_id)
    if not _puede_aprobar(db, user):
        raise error(403, "capacidad_requerida", capacidad="pam.aprobar")
    e = _por_codigo(db, user, codigo)
    if e.user_id == user.id:
        raise error(409, "pam_sod_misma_persona")
    if e.estado != "pendiente":
        raise error(409, "pam_estado_no_valido", estado=e.estado)
    ahora = _ahora()
    e.decidida_por_user_id, e.decidida_el, e.comentario = user.id, ahora, (comentario or "").strip() or None
    if aprobar:
        e.estado, e.empieza_el, e.caduca_el = "activa", ahora, ahora + timedelta(minutes=e.minutos)
    else:
        e.estado = "rechazada"
    audit_log(db, user, "APPROVE" if aprobar else "REJECT", RECURSO, e.id, e.codigo,
              old_values={"estado": "pendiente"},
              new_values={"estado": e.estado, "caduca_el": e.caduca_el, "comentario": e.comentario,
                          "solicitante_id": e.user_id, "capacidades": list(e.capacidades or [])},
              organization_id=user.organization_id)
    db.commit()
    _olvidar(db)
    return _ver(db, e)


def terminar(db, user, codigo: str, motivo: Optional[str]) -> dict:
    """Cancelar (la mía, pendiente), dar por acabada (la mía, activa) o revocar (aprobador, activa)."""
    e = _por_codigo(db, user, codigo)
    propia = e.user_id == user.id
    if e.estado == "pendiente" and propia:
        nuevo = "cancelada"
    elif e.estado == "activa" and (propia or _puede_aprobar(db, user)):
        nuevo = "caducada" if propia else "revocada"
    elif e.estado in ("pendiente", "activa"):
        raise error(403, "capacidad_requerida", capacidad="pam.aprobar")
    else:
        raise error(409, "pam_estado_no_valido", estado=e.estado)
    anterior = e.estado
    e.estado, e.terminada_por_user_id, e.terminada_el = nuevo, user.id, _ahora()
    e.motivo_fin = (motivo or "").strip() or None
    audit_log(db, user, "REVOKE" if nuevo == "revocada" else "CANCEL", RECURSO, e.id, e.codigo,
              old_values={"estado": anterior}, new_values={"estado": nuevo, "motivo": e.motivo_fin},
              organization_id=user.organization_id)
    db.commit()
    _olvidar(db)
    return _ver(db, e)


def caducar(db, org) -> int:
    """Marca `caducada` lo que pasó su ventana o su plazo de decisión, con su rastro. Confirma si cambia algo."""
    ahora = _ahora()
    cambiadas = 0
    for e in db.query(E).filter(E.organization_id == org, E.estado.in_(("pendiente", "activa"))).all():
        limite = _aware(e.solicitud_caduca_el if e.estado == "pendiente" else e.caduca_el)
        if limite is None or limite > ahora:
            continue
        anterior, e.estado, e.terminada_el = e.estado, "caducada", ahora
        audit_log(db, None, "EXPIRE", RECURSO, e.id, e.codigo, old_values={"estado": anterior},
                  new_values={"estado": "caducada", "usos": e.usos or 0}, organization_id=org)
        cambiadas += 1
    if cambiadas:
        db.commit()
        _olvidar(db)
    return cambiadas
