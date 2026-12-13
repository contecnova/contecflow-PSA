"""Clasificación de la información y prototipos — PENDIENTE 54 (09-12-2026), docs/seguridad/clasificacion_de_la_informacion.md.

Catálogo de niveles por empresa ENCIMA de D6 (`app/services/documentos/comun.CLASIFICACIONES`): no lo duplica. Cada
nivel tiene una `base` D6 que decide los efectos; los cuatro de D6 están siempre (la empresa puede renombrarlos,
darles color, marcarlos como no exportables o de prototipo) y puede añadir niveles propios con su base.

Efectos (todos con la base D6 efectiva):
- **Exportación:** no salen las filas de un nivel `exportable=False` ni las de base por encima de
  `CLASIFICACION_MAX_EXPORTACION`; cada exportación lleva la columna de clasificación y el número de filas que se
  quedaron fuera queda en la auditoría.
- **IA externa:** la regla única de D6 (`conocimiento.proveedores.para_clasificacion`): por encima del tope, solo IA
  local; si no la hay, 409 `clasificacion_impide_ia`.
- **Prototipo (TISAX):** cada lectura de un proyecto o ticket de nivel `prototipo` deja `READ_PROTOTYPE` en la
  cadena de auditoría.
"""
from __future__ import annotations

import re
from typing import Optional

from app.core.codigos_de_error import error
from app.services.audit import audit_log
from app.services.documentos.comun import CLASIFICACIONES, clasificacion_por_defecto, maxima

RECURSO = "niveles_de_clasificacion"
#: Tono del kit (StatusBadge) por defecto de cada nivel D6.
COLOR_POR_DEFECTO = {"publico": "success", "interno": "info", "confidencial": "warning", "restringido": "danger"}
COLORES = ("neutral", "info", "success", "warning", "danger", "accent", "orange")
_CLAVE = re.compile(r"[a-z][a-z0-9_]{1,19}")


def _max_exportacion(db, org) -> str:
    from app.core.config import settings
    from app.services.settings_service import get_runtime_str
    nivel = get_runtime_str(db, "CLASIFICACION_MAX_EXPORTACION", org) or settings.CLASIFICACION_MAX_EXPORTACION
    return nivel if nivel in CLASIFICACIONES else "confidencial"


def _fila_a_dict(fila, propio: bool) -> dict:
    return {"clave": fila.clave, "nombre": fila.nombre, "descripcion": fila.descripcion, "base": fila.base,
            "orden": fila.orden, "color": fila.color or COLOR_POR_DEFECTO.get(fila.base, "neutral"),
            "exportable": bool(fila.exportable), "prototipo": bool(fila.prototipo), "activo": bool(fila.activo),
            "propio": propio}


def catalogo(db, org) -> list[dict]:
    """Los niveles de la empresa: los cuatro de D6 (con lo que la empresa cambió) y los propios, ordenados."""
    from app.models.clasificacion import NivelDeClasificacion as N
    filas = {f.clave: f for f in db.query(N).filter(N.organization_id == org).all()} if org else {}
    niveles = []
    for i, clave in enumerate(CLASIFICACIONES):
        if clave in filas:
            d = _fila_a_dict(filas[clave], propio=False)
            d["base"], d["activo"] = clave, True          # un nivel D6 no cambia de base ni se apaga
        else:
            d = {"clave": clave, "nombre": None, "descripcion": None, "base": clave, "orden": i * 10,
                 "color": COLOR_POR_DEFECTO[clave], "exportable": True, "prototipo": False, "activo": True,
                 "propio": False}
        niveles.append(d)
    # 13-12-2026: un nivel propio con una base que no es D6 (dato corrupto) se ignora; antes `index()` reventaba
    # el catálogo y con él la ficha de cada ticket (500).
    niveles += [_fila_a_dict(f, propio=True) for c, f in filas.items()
                if c not in CLASIFICACIONES and f.base in CLASIFICACIONES]
    maximo = CLASIFICACIONES.index(_max_exportacion(db, org))
    for d in niveles:
        d["sale_en_exportaciones"] = d["exportable"] and CLASIFICACIONES.index(d["base"]) <= maximo
    return sorted(niveles, key=lambda d: (CLASIFICACIONES.index(d["base"]), d["orden"], d["clave"]))


def _por_clave(db, org) -> dict[str, dict]:
    cache = db.info.setdefault("clasificacion_catalogo", {})
    if org not in cache:
        cache[org] = {d["clave"]: d for d in catalogo(db, org)}
    return cache[org]


def _olvidar(db) -> None:
    db.info.pop("clasificacion_catalogo", None)


def nivel(db, org, clave: Optional[str]) -> dict:
    """El nivel `clave` o, si no hay o no existe, el nivel D6 por defecto de la empresa."""
    niveles = _por_clave(db, org)
    if clave and clave in niveles:
        return niveles[clave]
    return niveles[clasificacion_por_defecto(db, org)]


def validar(db, org, clave: Optional[str]) -> Optional[str]:
    if clave in (None, ""):
        return None
    d = _por_clave(db, org).get(clave)
    if d is None or not d["activo"]:
        raise error(422, "clasificacion_nivel_no_valido", nivel=clave,
                    validos=", ".join(c for c, x in _por_clave(db, org).items() if x["activo"]))
    return clave


def base_efectiva(db, org, *claves: Optional[str]) -> str:
    """La base D6 más alta de los niveles dados (los vacíos cuentan como el por defecto de la empresa)."""
    return maxima(nivel(db, org, c)["base"] for c in (claves or (None,))) or clasificacion_por_defecto(db, org)


def marca(db, org, clave: Optional[str], *superiores: Optional[str]) -> dict:
    """Lo que pinta la pantalla: el nivel propio y la base efectiva (con la de lo que lo contiene)."""
    d = nivel(db, org, clave)
    efectiva = base_efectiva(db, org, clave, *superiores)
    return {"clave": d["clave"], "nombre": d["nombre"], "base": d["base"], "color": d["color"],
            "prototipo": d["prototipo"] or any(nivel(db, org, s)["prototipo"] for s in superiores if s),
            "efectiva": efectiva, "propia": bool(clave)}


def nombre_de(db, org, clave: Optional[str]) -> str:
    """El nombre del nivel para una salida (exportación): el propio de la empresa o el de D6 en el idioma de quien lee."""
    d = nivel(db, org, clave)
    if d["nombre"]:
        return d["nombre"]
    from app.services.textos_de_salida import texto
    return texto(f"clasificacion.{d['base']}")


def exportable(db, org, *claves: Optional[str]) -> bool:
    maximo = CLASIFICACIONES.index(_max_exportacion(db, org))
    return all(nivel(db, org, c)["exportable"] for c in claves or (None,)) and \
        CLASIFICACIONES.index(base_efectiva(db, org, *claves)) <= maximo


def para_ia(db, org, *claves: Optional[str]):
    """La elección de proveedor de IA (regla única de D6) para datos de estos niveles; 409 si no hay IA permitida."""
    from app.services.conocimiento import proveedores
    base = base_efectiva(db, org, *claves)
    eleccion = proveedores.para_clasificacion(db, org, base)
    if not eleccion.permitido:
        raise error(409, "clasificacion_impide_ia", nivel=base)
    return eleccion


def registrar_lectura(db, user, recurso: str, objeto_id: str, nombre: str, *claves: Optional[str]) -> None:
    """TISAX: cada lectura de algo de nivel prototipo queda en la cadena (`READ_PROTOTYPE`). Confirma la entrada sola."""
    org = getattr(user, "organization_id", None)
    if not org or not any(nivel(db, org, c)["prototipo"] for c in claves if c):
        return
    audit_log(db, user, "READ_PROTOTYPE", recurso, objeto_id, nombre,
              metadata={"clasificacion": [c for c in claves if c]}, organization_id=org)
    db.commit()


# ── Catálogo: administrar ─────────────────────────────────────────────────────

def _en_uso(db, org, clave: str) -> int:
    from app.models.project import Project
    from app.models.service_desk.tickets import Ticket
    return (db.query(Project).filter(Project.organization_id == org, Project.clasificacion == clave).count()
            + db.query(Ticket).filter(Ticket.organization_id == org, Ticket.clasificacion == clave).count())


def admin(db, org) -> dict:
    niveles = catalogo(db, org)
    for d in niveles:
        d["en_uso"] = _en_uso(db, org, d["clave"])
    return {"niveles": niveles, "bases": list(CLASIFICACIONES), "colores": list(COLORES),
            "max_exportacion": _max_exportacion(db, org)}


def guardar(db, user, clave: str, datos: dict) -> dict:
    from app.models.clasificacion import NivelDeClasificacion as N
    org = user.organization_id
    clave = (clave or "").strip().lower()
    if not _CLAVE.fullmatch(clave):
        raise error(422, "clasificacion_clave_no_valida", nivel=clave)
    base = clave if clave in CLASIFICACIONES else (datos.get("base") or "")
    if base not in CLASIFICACIONES:
        raise error(422, "documento_clasificacion_no_valida", nivel=base, validos=list(CLASIFICACIONES))
    color = datos.get("color") or COLOR_POR_DEFECTO[base]
    if color not in COLORES:
        raise error(422, "clasificacion_color_no_valido", color=color, validos=", ".join(COLORES))
    fila = db.query(N).filter(N.organization_id == org, N.clave == clave).first()
    antes = _fila_a_dict(fila, clave not in CLASIFICACIONES) if fila else None
    if fila is None:
        fila = N(organization_id=org, clave=clave)
        db.add(fila)
    fila.base, fila.color = base, color
    fila.nombre = (datos.get("nombre") or "").strip()[:80] or None
    if clave not in CLASIFICACIONES and not fila.nombre:
        raise error(422, "clasificacion_nombre_obligatorio")
    fila.descripcion = (datos.get("descripcion") or "").strip() or None
    fila.orden = int(datos.get("orden") or CLASIFICACIONES.index(base) * 10)
    fila.exportable = bool(datos.get("exportable", True))
    fila.prototipo = bool(datos.get("prototipo", False))
    fila.activo = True if clave in CLASIFICACIONES else bool(datos.get("activo", True))
    db.flush()
    despues = _fila_a_dict(fila, clave not in CLASIFICACIONES)
    audit_log(db, user, "UPDATE" if antes else "CREATE", RECURSO, fila.id, clave, old_values=antes,
              new_values=despues, organization_id=org)
    db.commit()
    _olvidar(db)
    return despues


def borrar(db, user, clave: str) -> None:
    """Un nivel propio sin uso se borra; un nivel D6 vuelve a su forma por defecto."""
    from app.models.clasificacion import NivelDeClasificacion as N
    org = user.organization_id
    fila = db.query(N).filter(N.organization_id == org, N.clave == clave).first()
    if fila is None:
        raise error(404, "clasificacion_nivel_no_valido", nivel=clave, validos="")
    if clave not in CLASIFICACIONES:
        usos = _en_uso(db, org, clave)
        if usos:
            raise error(409, "clasificacion_nivel_en_uso", nivel=clave, usos=usos)
    antes = _fila_a_dict(fila, clave not in CLASIFICACIONES)
    db.delete(fila)
    audit_log(db, user, "DELETE", RECURSO, fila.id, clave, old_values=antes, organization_id=org)
    db.commit()
    _olvidar(db)


# ── Asignar a proyectos y tickets ─────────────────────────────────────────────

def asignar(db, user, tipo: str, codigo: str, clave: Optional[str]) -> dict:
    """Nivel de un proyecto (por su código) o de un ticket (por su número), dentro de lo que la persona ve."""
    org = user.organization_id
    clave = validar(db, org, clave)
    if tipo == "proyecto":
        from app.models.project import Project
        from app.services.project_service import scope_projects_query
        objeto = scope_projects_query(db.query(Project), db, user).filter(Project.organization_id == org, Project.code == codigo).first()
        recurso, nombre = "projects", lambda o: f"{o.code} · {o.name}"
    elif tipo == "ticket":
        from app.models.service_desk.tickets import Ticket
        from app.services.service_desk.scoping import scope_ticket_query
        objeto = scope_ticket_query(db.query(Ticket), db, user).filter(Ticket.organization_id == org, Ticket.number == codigo).first()
        recurso, nombre = "sd_tickets", lambda o: f"{o.number} · {o.title}"
    else:
        raise error(404, "no_encontrado", que=tipo)
    if objeto is None:
        raise error(404, "no_encontrado", que=tipo)
    anterior = objeto.clasificacion
    objeto.clasificacion = clave
    audit_log(db, user, "CLASSIFY", recurso, objeto.id, nombre(objeto), old_values={"clasificacion": anterior},
              new_values={"clasificacion": clave, "efectiva": base_efectiva(db, org, clave)}, organization_id=org)
    db.commit()
    return marca(db, org, clave)
