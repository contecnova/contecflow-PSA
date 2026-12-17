"""Zonas y conductos de la CMDB (IEC 62443-3-2) — PENDIENTE 54 (09-12-2026), docs/CMDB_ZONAS_Y_CONDUCTOS.md.

- Zona: código, nombre, descripción, responsable y SL objetivo (SL-T) y alcanzado (SL-A) por requisito fundamental
  (FR1 IAC … FR7 RA, 0-4). El objetivo por defecto de una zona nueva es `CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO`.
- Conducto: une dos zonas distintas, con protocolos, si va cifrado y sus SL.
- Cada CI pertenece como mucho a una zona (`sd_configuration_items.zona_id`).
- Brecha = objetivo − alcanzado por requisito (nunca negativa); «cumple» si no hay brecha.
Todo por código (nunca id) y todo cambio en la cadena de auditoría (`cmdb_zonas`, `cmdb_conductos`,
`sd_configuration_items` con `ZONE_ASSIGN`).
"""
from __future__ import annotations

import re
from typing import Optional

from app.core.codigos_de_error import error
from app.models.cmdb_zonas import REQUISITOS_FUNDAMENTALES as FR
from app.services.audit import audit_log

_CODIGO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,29}")


def _objetivo_por_defecto(db, org) -> int:
    from app.core.config import settings
    from app.services.settings_service import get_runtime_int
    leido = get_runtime_int(db, "CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO", org)
    valor = int(leido if leido is not None else settings.CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO)
    return min(4, max(1, valor))


def _sl(valor, por_defecto: int) -> dict:
    """{fr: 0-4} completo; 422 `cmdb_sl_no_valido` si algo no cuadra."""
    valor = valor or {}
    if not isinstance(valor, dict) or any(k not in FR for k in valor):
        raise error(422, "cmdb_sl_no_valido", validos=", ".join(FR))
    res = {}
    for fr in FR:
        n = valor.get(fr, por_defecto)
        if not isinstance(n, int) or not 0 <= n <= 4:
            raise error(422, "cmdb_sl_no_valido", validos=", ".join(FR))
        res[fr] = n
    return res


def brecha(objetivo: dict, alcanzado: dict) -> dict:
    return {fr: max(0, int((objetivo or {}).get(fr, 0)) - int((alcanzado or {}).get(fr, 0))) for fr in FR}


def _codigo(texto: str) -> str:
    texto = (texto or "").strip()
    if not _CODIGO.fullmatch(texto):
        raise error(422, "cmdb_codigo_no_valido", codigo=texto)
    return texto


def _ver_zona(z, cis: int, nombres: dict) -> dict:
    b = brecha(z.sl_objetivo, z.sl_alcanzado)
    return {"code": z.code, "name": z.name, "descripcion": z.descripcion, "sl_objetivo": z.sl_objetivo,
            "sl_alcanzado": z.sl_alcanzado, "brecha": b, "cumple": not any(b.values()), "cis": cis,
            "responsable": nombres.get(z.responsable_user_id)}


def listar(db, org) -> dict:
    from sqlalchemy import func
    from app.models.cmdb_zonas import ConductoDeSeguridad as C, ZonaDeSeguridad as Z
    from app.models.service_desk.cmdb import ConfigurationItem as CI
    from app.models.user import User
    zonas = db.query(Z).filter(Z.organization_id == org, Z.is_active.is_(True)).order_by(Z.code).all()
    por_zona = dict(db.query(CI.zona_id, func.count(CI.id)).filter(CI.organization_id == org, CI.is_active.is_(True),
                                                                   CI.zona_id.isnot(None)).group_by(CI.zona_id).all())
    sin_zona = db.query(func.count(CI.id)).filter(CI.organization_id == org, CI.is_active.is_(True),
                                                  CI.zona_id.is_(None)).scalar() or 0
    nombres = {u.id: u.full_name for u in db.query(User).filter(User.organization_id == org)}
    codigos = {z.id: (z.code, z.name) for z in zonas}
    conductos = []
    for c in db.query(C).filter(C.organization_id == org, C.is_active.is_(True)).order_by(C.code).all():
        b = brecha(c.sl_objetivo, c.sl_alcanzado)
        conductos.append({"code": c.code, "name": c.name, "descripcion": c.descripcion,
                          "origen": codigos.get(c.zona_origen_id, ("", ""))[0],
                          "origen_nombre": codigos.get(c.zona_origen_id, ("", ""))[1],
                          "destino": codigos.get(c.zona_destino_id, ("", ""))[0],
                          "destino_nombre": codigos.get(c.zona_destino_id, ("", ""))[1],
                          "protocolos": c.protocolos, "cifrado": bool(c.cifrado), "sl_objetivo": c.sl_objetivo,
                          "sl_alcanzado": c.sl_alcanzado, "brecha": b, "cumple": not any(b.values())})
    return {"requisitos": list(FR), "objetivo_por_defecto": _objetivo_por_defecto(db, org),
            "zonas": [_ver_zona(z, por_zona.get(z.id, 0), nombres) for z in zonas], "conductos": conductos,
            "cis_sin_zona": int(sin_zona)}


def _zona(db, org, code: str, obligatoria: bool = True):
    from app.models.cmdb_zonas import ZonaDeSeguridad as Z
    z = db.query(Z).filter(Z.organization_id == org, Z.code == code, Z.is_active.is_(True)).first()
    if z is None and obligatoria:
        raise error(404, "cmdb_zona_no_encontrada", zona=code)
    return z


def cis_de_la_zona(db, org, code: str) -> list[dict]:
    """Los CI activos de una zona, por nombre (PENDIENTE 88: antes solo se veía cuántos eran)."""
    from app.models.service_desk.cmdb import ConfigurationItem as CI
    z = _zona(db, org, code)
    filas = db.query(CI.id, CI.code, CI.name).filter(
        CI.organization_id == org, CI.is_active.is_(True), CI.zona_id == z.id).order_by(CI.name).limit(500)
    return [{"id": i, "code": c, "name": n} for i, c, n in filas]


def guardar_zona(db, user, code: str, datos: dict) -> dict:
    from app.models.cmdb_zonas import ZonaDeSeguridad as Z
    org = user.organization_id
    code = _codigo(code)
    nombre = (datos.get("name") or "").strip()
    if not nombre:
        raise error(422, "cmdb_nombre_obligatorio")
    z = _zona(db, org, code, obligatoria=False)
    antes = None if z is None else {"name": z.name, "sl_objetivo": z.sl_objetivo, "sl_alcanzado": z.sl_alcanzado}
    if z is None:
        z = Z(organization_id=org, code=code)
        db.add(z)
    defecto = _objetivo_por_defecto(db, org)
    z.name, z.descripcion = nombre[:255], (datos.get("descripcion") or "").strip() or None
    z.sl_objetivo = _sl(datos.get("sl_objetivo") if datos.get("sl_objetivo") is not None else (antes or {}).get("sl_objetivo"), defecto)
    z.sl_alcanzado = _sl(datos.get("sl_alcanzado") if datos.get("sl_alcanzado") is not None else (antes or {}).get("sl_alcanzado"), 0)
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "cmdb_zonas", z.id, f"{z.code} · {z.name}", old_values=antes,
              new_values={"name": z.name, "sl_objetivo": z.sl_objetivo, "sl_alcanzado": z.sl_alcanzado},
              organization_id=org)
    db.commit()
    return _ver_zona(z, 0, {})


def borrar_zona(db, user, code: str) -> None:
    """Baja lógica: los CI de la zona quedan sin zona y sus conductos se dan de baja (con su rastro)."""
    from app.models.cmdb_zonas import ConductoDeSeguridad as C
    from app.models.service_desk.cmdb import ConfigurationItem as CI
    org = user.organization_id
    z = _zona(db, org, code)
    z.is_active = False
    cis = db.query(CI).filter(CI.organization_id == org, CI.zona_id == z.id).all()
    for ci in cis:
        ci.zona_id = None
    conductos = db.query(C).filter(C.organization_id == org, C.is_active.is_(True),
                                   (C.zona_origen_id == z.id) | (C.zona_destino_id == z.id)).all()
    for c in conductos:
        c.is_active = False
    audit_log(db, user, "DELETE", "cmdb_zonas", z.id, f"{z.code} · {z.name}",
              new_values={"cis_sin_zona": len(cis), "conductos_de_baja": [c.code for c in conductos]},
              organization_id=org)
    db.commit()


def guardar_conducto(db, user, code: str, datos: dict) -> dict:
    from app.models.cmdb_zonas import ConductoDeSeguridad as C
    org = user.organization_id
    code = _codigo(code)
    nombre = (datos.get("name") or "").strip()
    if not nombre:
        raise error(422, "cmdb_nombre_obligatorio")
    origen, destino = _zona(db, org, datos.get("origen") or ""), _zona(db, org, datos.get("destino") or "")
    if origen.id == destino.id:
        raise error(422, "cmdb_conducto_misma_zona")
    c = db.query(C).filter(C.organization_id == org, C.code == code, C.is_active.is_(True)).first()
    antes = None if c is None else {"name": c.name, "protocolos": c.protocolos, "cifrado": c.cifrado,
                                    "sl_objetivo": c.sl_objetivo, "sl_alcanzado": c.sl_alcanzado}
    if c is None:
        c = C(organization_id=org, code=code)
        db.add(c)
    defecto = max(_sl(origen.sl_objetivo, 0)[fr] for fr in FR)
    c.name, c.descripcion = nombre[:255], (datos.get("descripcion") or "").strip() or None
    c.zona_origen_id, c.zona_destino_id = origen.id, destino.id
    c.protocolos = (datos.get("protocolos") or "").strip()[:255] or None
    c.cifrado = bool(datos.get("cifrado", False))
    c.sl_objetivo = _sl(datos.get("sl_objetivo") if datos.get("sl_objetivo") is not None else (antes or {}).get("sl_objetivo"), defecto)
    c.sl_alcanzado = _sl(datos.get("sl_alcanzado") if datos.get("sl_alcanzado") is not None else (antes or {}).get("sl_alcanzado"), 0)
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "cmdb_conductos", c.id, f"{c.code} · {c.name}",
              old_values=antes, new_values={"origen": origen.code, "destino": destino.code, "protocolos": c.protocolos,
                                            "cifrado": c.cifrado, "sl_objetivo": c.sl_objetivo,
                                            "sl_alcanzado": c.sl_alcanzado}, organization_id=org)
    db.commit()
    return {"code": c.code, "name": c.name, "origen": origen.code, "destino": destino.code}


def borrar_conducto(db, user, code: str) -> None:
    from app.models.cmdb_zonas import ConductoDeSeguridad as C
    org = user.organization_id
    c = db.query(C).filter(C.organization_id == org, C.code == code, C.is_active.is_(True)).first()
    if c is None:
        raise error(404, "cmdb_conducto_no_encontrado", conducto=code)
    c.is_active = False
    audit_log(db, user, "DELETE", "cmdb_conductos", c.id, f"{c.code} · {c.name}", organization_id=org)
    db.commit()


def asignar_ci(db, user, ci_code: str, zona_code: Optional[str]) -> dict:
    from app.models.service_desk.cmdb import ConfigurationItem as CI
    org = user.organization_id
    ci = db.query(CI).filter(CI.organization_id == org, CI.code == ci_code, CI.is_active.is_(True)).first()
    if ci is None:
        raise error(404, "no_encontrado", que="ci")
    zona = _zona(db, org, zona_code) if zona_code else None
    anterior = ci.zona_id
    ci.zona_id = zona.id if zona else None
    audit_log(db, user, "ZONE_ASSIGN", "sd_configuration_items", ci.id, f"{ci.code} · {ci.name}",
              old_values={"zona_id": anterior}, new_values={"zona": zona.code if zona else None}, organization_id=org)
    db.commit()
    return {"ci": ci.code, "zona": zona.code if zona else None}
