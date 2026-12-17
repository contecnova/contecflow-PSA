"""Incorporación de los datos del cliente (PENDIENTE 75, docs/FDE.md §1.7).

Cada fuente avanza por fases en orden (`FASES_DE_INCORPORACION`): acceso pedido → acceso concedido → conectada →
calidad revisada (con resultado `ok|con_reservas|ko` y notas) → mapeo hecho → validada por el cliente (firma de un
contacto del cliente). Cada fase guarda su fecha y quién (`fases`, JSON); su historial va a la cadena de auditoría
(acción `PHASE`). Se puede deshacer la última fase (por error), también con rastro. Avance = % de fases hechas, por
fuente y por cliente.
"""
from __future__ import annotations

from typing import Optional

from app.core.codigos_de_error import error
from app.models.fde import FASES_DE_INCORPORACION as FASES, RESULTADOS_DE_CALIDAD
from app.services.audit import audit_log
from app.services.fde import comun


def avance(fases: Optional[dict]) -> float:
    hechas = sum(1 for f in FASES if (fases or {}).get(f))
    return round(hechas / len(FASES) * 100, 1)


def _ver(f, usuarios: dict, contactos: dict, despliegues: dict) -> dict:
    fases = []
    for nombre in FASES:
        dato = (f.fases or {}).get(nombre)
        fases.append({"fase": nombre, "hecha": bool(dato), "fecha": (dato or {}).get("fecha"),
                      "por": usuarios.get((dato or {}).get("por")), "contacto": contactos.get((dato or {}).get("contacto")),
                      "resultado": (dato or {}).get("resultado"), "notas": (dato or {}).get("notas")})
    siguiente = next((x["fase"] for x in fases if not x["hecha"]), None)
    return {"codigo": f.codigo, "nombre": f.nombre, "client_id": f.client_id,
            "responsable_contacto_id": f.responsable_contacto_id, "responsable": contactos.get(f.responsable_contacto_id),
            "despliegue": despliegues.get(f.despliegue_id), "fases": fases, "siguiente": siguiente, "avance": avance(f.fases)}


def _nombres(db, org: str, filas: list) -> tuple[dict, dict, dict]:
    from app.models.fde import ClienteDespliegue as D
    usuarios, contactos = set(), {f.responsable_contacto_id for f in filas}
    for f in filas:
        for dato in (f.fases or {}).values():
            usuarios.add((dato or {}).get("por"))
            contactos.add((dato or {}).get("contacto"))
    ids = {f.despliegue_id for f in filas if f.despliegue_id}
    despliegues = {i: {"codigo": c, "nombre": n} for i, c, n in db.query(D.id, D.codigo, D.nombre)
                   .filter(D.organization_id == org, D.id.in_(ids))} if ids else {}
    return (comun.nombres_de_usuarios(db, org, usuarios), comun.nombres_de_contactos(db, org, contactos),
            despliegues)


def listar(db, user, client_id: str) -> list[dict]:
    from app.models.fde import IncorporacionFuente as F
    comun.exigir_cuenta(db, user, client_id)
    org = user.organization_id
    filas = db.query(F).filter(F.organization_id == org, F.client_id == client_id).order_by(F.codigo).all()
    nombres = _nombres(db, org, filas)
    return [_ver(f, *nombres) for f in filas]


def avance_de_cliente(db, org: str, client_id: str) -> dict:
    return avance_de_clientes(db, org, [client_id])[client_id]


def avance_de_clientes(db, org: str, client_ids: list) -> dict:
    """Avance de la incorporación de datos de varios clientes en UNA consulta (13-12-2026)."""
    from app.models.fde import IncorporacionFuente as F
    fases: dict = {c: [] for c in client_ids}
    if client_ids:
        for cid, f in db.query(F.client_id, F.fases).filter(F.organization_id == org,
                                                             F.client_id.in_(list(client_ids))).all():
            fases[cid].append(f)
    salida = {}
    for cid, filas in fases.items():
        salida[cid] = {"fuentes": 0, "avance": None, "validadas": 0} if not filas else {
            "fuentes": len(filas), "avance": round(sum(avance(f) for f in filas) / len(filas), 1),
            "validadas": sum(1 for f in filas if (f or {}).get(FASES[-1]))}
    return salida


def _fuente(db, org: str, codigo: str):
    from app.models.fde import IncorporacionFuente as F
    f = db.query(F).filter(F.organization_id == org, F.codigo == comun.codigo_dado(codigo)).first()
    if f is None:
        raise error(404, "no_encontrado", que="fuente_de_datos")
    return f


def _vista(db, org: str, f) -> dict:
    return _ver(f, *_nombres(db, org, [f]))


def guardar(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    from app.models.fde import ClienteDespliegue as D, IncorporacionFuente as F
    org = user.organization_id
    f = _fuente(db, org, codigo) if codigo else None
    client_id = f.client_id if f is not None else datos.get("client_id")
    c = comun.exigir_cuenta(db, user, client_id)
    antes = None if f is None else {"nombre": f.nombre, "responsable_contacto_id": f.responsable_contacto_id}
    if f is None:
        f = F(organization_id=org, client_id=c.id, codigo=comun.codigo_nuevo(db, "fde_incorporacion", org), fases={})
        db.add(f)
    nombre = comun.texto(datos.get("nombre", f.nombre), 255)
    if not nombre:
        raise error(422, "campo_obligatorio", campo="nombre")
    f.nombre = nombre
    if "responsable_contacto_id" in datos:
        ct = comun.contacto_del_cliente(db, org, c.id, datos.get("responsable_contacto_id"))
        f.responsable_contacto_id = ct.id if ct else None
    if "despliegue" in datos:
        if datos["despliegue"]:
            d = db.query(D).filter(D.organization_id == org, D.client_id == c.id,
                                   D.codigo == datos["despliegue"]).first()
            if d is None:
                raise error(404, "no_encontrado", que="despliegue")
            f.despliegue_id = d.id
        else:
            f.despliegue_id = None
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "incorporacion_fuentes", f.id, f"{f.codigo} · {f.nombre}",
              old_values=antes, new_values={"nombre": f.nombre, "responsable_contacto_id": f.responsable_contacto_id},
              organization_id=org)
    db.commit()
    return _vista(db, org, f)


def marcar_fase(db, user, codigo: str, datos: dict) -> dict:
    """Marca la fase `fase` (la siguiente en orden) o, con `deshacer`, quita la última hecha."""
    org = user.organization_id
    f = _fuente(db, org, codigo)
    comun.exigir_cuenta(db, user, f.client_id)
    fase = comun.opcion("fase", datos.get("fase"), FASES)
    fases = dict(f.fases or {})
    i = FASES.index(fase)
    if datos.get("deshacer"):
        posteriores = [x for x in FASES[i + 1:] if fases.get(x)]
        if posteriores:
            raise error(422, "fde_fase_fuera_de_orden", fase=posteriores[0], anterior=fase)
        anterior = fases.pop(fase, None)
        audit_log(db, user, "PHASE", "incorporacion_fuentes", f.id, f"{f.codigo} · {fase}",
                  old_values={fase: anterior}, new_values={fase: None}, organization_id=org)
    else:
        if i > 0 and not fases.get(FASES[i - 1]):
            raise error(422, "fde_fase_fuera_de_orden", fase=fase, anterior=FASES[i - 1])
        dato = {"fecha": (comun.fecha(datos.get("fecha"), "fecha") or comun.hoy()).isoformat(), "por": user.id}
        if fase == "calidad_revisada":
            dato["resultado"] = comun.opcion("resultado", datos.get("resultado"), RESULTADOS_DE_CALIDAD)
        if fase == "validada_por":
            ct = comun.contacto_del_cliente(db, org, f.client_id, datos.get("contacto_id"))
            if ct is None:
                raise error(422, "campo_obligatorio", campo="contacto_id")
            dato["contacto"] = ct.id
        notas = comun.texto(datos.get("notas"), 2000)
        if notas:
            dato["notas"] = notas
        fases[fase] = dato
        audit_log(db, user, "PHASE", "incorporacion_fuentes", f.id, f"{f.codigo} · {fase}",
                  new_values={fase: dato}, organization_id=org)
    f.fases = fases
    db.commit()
    return _vista(db, org, f)
