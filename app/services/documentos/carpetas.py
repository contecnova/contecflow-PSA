"""El árbol de carpetas: raíz por empresa, carpetas de ficha, crear, cambiar, mover y ver.

Manual: docs/DOCUMENTOS.md §2. La `ruta` materializada (`/id/id/…/id/`) es lo que hace barata la
herencia (una consulta para el árbol entero) y mover una rama (se reescribe el prefijo).
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import uuid

from app.core.codigos_de_error import error
from app.services.documentos import eventos
from app.services.documentos.comun import (
    RECURSO_CARPETA, auditar, empresa_de, nombre_de_texto, tiene_capacidad, validar_clasificacion,
)
from app.services.documentos.permisos import ADMIN, EDITOR, LECTOR, exigir_carpeta, mapa
from app.services.formato_regional import IDIOMA_DE_RESPALDO

#: Carpetas que siembra el sistema y no se borran ni se mueven (sí se renombran).
ENTIDADES_PROTEGIDAS = ("organizacion", "proyectos", "clientes", "project", "client")

#: Nombres sembrados, en el idioma de la empresa (`organizations.locale`); se pueden renombrar.
NOMBRES_SEMBRADOS = {
    "organizacion": {"es": "Documentos", "en": "Documents", "zh": "文档"},
    "proyectos": {"es": "Proyectos", "en": "Projects", "zh": "项目"},
    "clientes": {"es": "Clientes", "en": "Clients", "zh": "客户"},
}


def _idioma_de(db, org) -> str:
    from app.models.mfa import Organization
    fila = db.query(Organization.locale).filter(Organization.id == org).first()
    base = ((fila[0] if fila else None) or IDIOMA_DE_RESPALDO).split("-")[0].split("_")[0].lower()
    return base if base in ("es", "en", "zh") else IDIOMA_DE_RESPALDO


def _nueva(db, org, padre, nombre: str, *, entidad=None, entidad_id=None, usuario=None, **campos):
    from app.models.documents import DocumentoCarpeta
    ident = str(uuid.uuid4())
    ruta = f"{padre.ruta}{ident}/" if padre is not None else f"/{ident}/"
    c = DocumentoCarpeta(id=ident, organization_id=org, padre_id=padre.id if padre is not None else None,
                         nombre=nombre, ruta=ruta, profundidad=(padre.profundidad + 1) if padre is not None else 0,
                         entidad=entidad, entidad_id=entidad_id,
                         created_by=getattr(usuario, "id", None), **campos)
    db.add(c)
    db.flush()
    return c


def _sembrada(db, org, entidad: str, entidad_id: str, padre, nombre: str):
    from app.models.documents import DocumentoCarpeta
    c = (db.query(DocumentoCarpeta)
         .filter(DocumentoCarpeta.entidad == entidad, DocumentoCarpeta.entidad_id == entidad_id).first())
    if c is None:
        c = _nueva(db, org, padre, nombre, entidad=entidad, entidad_id=entidad_id)
    return c


def raiz(db, org):
    """La carpeta raíz de la empresa (la crea la primera vez)."""
    return _sembrada(db, org, "organizacion", org, None, NOMBRES_SEMBRADOS["organizacion"][_idioma_de(db, org)])


def carpeta_de_ficha(db, org, entidad: str, entidad_id: str):
    """La carpeta de un proyecto o un cliente, dentro de su contenedor (la crea si falta)."""
    from app.models.clients import Client
    from app.models.project import Project
    contenedor = {"project": "proyectos", "client": "clientes"}[entidad]
    modelo = Project if entidad == "project" else Client
    # Sin ids a la vista (30-11-2026): sin nombre, el código; nunca el id.
    ficha = db.query(modelo.id, modelo.name, getattr(modelo, "code", modelo.name)).filter(modelo.id == entidad_id).first()
    if ficha is None:
        raise error(404, "no_encontrado", que="proyecto" if entidad == "project" else "cliente")
    base = raiz(db, org)
    cont = _sembrada(db, org, contenedor, org, base, NOMBRES_SEMBRADOS[contenedor][_idioma_de(db, org)])
    nombre = ficha[1] or ficha[2] or contenedor
    return _sembrada(db, org, entidad, entidad_id, cont, nombre[:255])


def destino_por_defecto(db, org, *, project_id=None, client_id=None):
    """Dónde va un documento que no dice carpeta: la de su proyecto, la de su cliente o la raíz."""
    if project_id:
        return carpeta_de_ficha(db, org, "project", project_id)
    if client_id:
        return carpeta_de_ficha(db, org, "client", client_id)
    return raiz(db, org)


def obtener(db, carpeta_id: str, *, en_papelera: bool = False):
    from app.models.documents import DocumentoCarpeta
    c = db.query(DocumentoCarpeta).filter(DocumentoCarpeta.id == carpeta_id).first()
    if c is None or (c.eliminado_en is not None and not en_papelera):
        raise error(404, "no_encontrado", que="carpeta")
    return c


def cadena(db, carpeta) -> list:
    """Las carpetas de la raíz a `carpeta` (incluida), en una consulta."""
    from app.models.documents import DocumentoCarpeta
    ids = [p for p in carpeta.ruta.split("/") if p]
    filas = {c.id: c for c in db.query(DocumentoCarpeta).filter(DocumentoCarpeta.id.in_(ids))}
    return [filas[i] for i in ids if i in filas]


def descendientes(db, carpeta, *, incluida: bool = True) -> list:
    from app.models.documents import DocumentoCarpeta
    q = db.query(DocumentoCarpeta).filter(empieza_por(DocumentoCarpeta.ruta, carpeta.ruta))
    filas = q.all()
    return filas if incluida else [c for c in filas if c.id != carpeta.id]


def _hermana_con_nombre(db, padre_id, nombre: str, excepto=None) -> bool:
    from sqlalchemy import func
    from app.models.documents import DocumentoCarpeta
    q = db.query(DocumentoCarpeta.id).filter(DocumentoCarpeta.padre_id == padre_id,
                                             DocumentoCarpeta.eliminado_en.is_(None),
                                             func.lower(DocumentoCarpeta.nombre) == nombre.lower())
    if excepto:
        q = q.filter(DocumentoCarpeta.id != excepto)
    return q.first() is not None


def _validar_tipo(db, tipo_id):
    if not tipo_id:
        return None
    from app.models.documents import DocumentoTipo
    if db.query(DocumentoTipo.id).filter(DocumentoTipo.id == tipo_id).first() is None:
        raise error(404, "no_encontrado", que="tipo_documental")
    return tipo_id


def _validar_retencion(dias):
    if dias is None:
        return None
    if int(dias) < 1:
        raise error(422, "documentos_retencion_no_valida")
    return int(dias)


# ── Crear, cambiar, mover ────────────────────────────────────────────────────

def _conservar_acceso(db, usuario, carpeta) -> None:
    """Quien corta la herencia sigue administrando la carpeta, con una concesión suya a la vista y auditada.

    15-12-2026: sin ella, la carpeta se creaba y desaparecía para quien la acababa de crear (404), que
    tampoco podía dar acceso a nadie.
    """
    from app.models.documents import DocumentAccessLevel, DocumentoPermisoCarpeta
    db.flush()
    if (carpeta.hereda_permisos or tiene_capacidad(db, usuario, "documentos.administrar")
            or mapa(db, usuario).nivel_de_carpeta(carpeta.id).nivel >= ADMIN):
        return
    db.add(DocumentoPermisoCarpeta(organization_id=carpeta.organization_id, carpeta_id=carpeta.id,
                                   user_id=usuario.id, access_level=DocumentAccessLevel.admin, granted_by=usuario.id))
    auditar(db, usuario, "GRANT", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            despues={"user_id": usuario.id, "access_level": "admin", "motivo": "corta_la_herencia"})


def crear(db, usuario, datos: dict):
    """Carpeta nueva. Pide `documentos.gestionar` o ser editor de la carpeta padre."""
    org = empresa_de(db, usuario)
    padre = obtener(db, datos["padre_id"]) if datos.get("padre_id") else raiz(db, org)
    if not tiene_capacidad(db, usuario, "documentos.gestionar"):
        exigir_carpeta(db, usuario, padre.id, "editor")
    nombre = nombre_de_texto(datos.get("nombre"))
    if _hermana_con_nombre(db, padre.id, nombre):
        raise error(409, "carpeta_nombre_repetido", nombre=nombre)
    clasif = validar_clasificacion(datos.get("clasificacion"))
    c = _nueva(db, org, padre, nombre, usuario=usuario,
               tipo_por_defecto_id=_validar_tipo(db, datos.get("tipo_por_defecto_id")),
               clasificacion=clasif, retencion_dias=_validar_retencion(datos.get("retencion_dias")),
               hereda_permisos=bool(datos.get("hereda_permisos", True)))
    auditar(db, usuario, "CREATE", RECURSO_CARPETA, c.id, c.nombre,
            despues={"padre_id": padre.id, "clasificacion": clasif, "retencion_dias": c.retencion_dias,
                     "hereda_permisos": c.hereda_permisos})
    _conservar_acceso(db, usuario, c)
    db.commit()
    return c


_CAMPOS_EDITABLES = ("nombre", "tipo_por_defecto_id", "clasificacion", "retencion_dias", "hereda_permisos")


def _nombre_libre(db, carpeta, nuevo):
    nuevo = nombre_de_texto(nuevo)
    if _hermana_con_nombre(db, carpeta.padre_id, nuevo, excepto=carpeta.id):
        raise error(409, "carpeta_nombre_repetido", nombre=nuevo)
    return nuevo


def _clasificacion(db, carpeta, nuevo):
    return validar_clasificacion(nuevo)


def _retencion(db, carpeta, nuevo):
    return _validar_retencion(nuevo)


def _tipo_por_defecto(db, carpeta, nuevo):
    return _validar_tipo(db, nuevo)


def _herencia(db, carpeta, nuevo):
    """La raíz no hereda de nadie: no se le corta ni devuelve la herencia."""
    if carpeta.padre_id is None:
        raise error(409, "carpeta_protegida")
    return bool(nuevo)


def _tal_cual(db, carpeta, nuevo):
    return nuevo


#: Cómo se valida cada campo editable de una carpeta (el resto, tal cual).
_VALIDAR_CAMPO = {"nombre": _nombre_libre, "clasificacion": _clasificacion, "retencion_dias": _retencion,
                  "tipo_por_defecto_id": _tipo_por_defecto, "hereda_permisos": _herencia}


def actualizar(db, usuario, carpeta, datos: dict):
    """Cambiar nombre, tipo por defecto, clasificación, retención o la herencia de permisos.

    Pide administrar la carpeta (o `documentos.administrar`). Cortar o devolver la herencia y
    cambiar la clasificación quedan auditados con el antes y el después.
    """
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        exigir_carpeta(db, usuario, carpeta.id, "admin")
    antes, despues = {}, {}
    for campo in _CAMPOS_EDITABLES:
        if campo not in datos:
            continue
        nuevo = _VALIDAR_CAMPO.get(campo, _tal_cual)(db, carpeta, datos[campo])
        if getattr(carpeta, campo) != nuevo:
            antes[campo], despues[campo] = getattr(carpeta, campo), nuevo
            setattr(carpeta, campo, nuevo)
    if despues:
        accion = "CLASSIFY" if set(despues) == {"clasificacion"} else "UPDATE"
        auditar(db, usuario, accion, RECURSO_CARPETA, carpeta.id, carpeta.nombre, antes=antes, despues=despues)
        if "clasificacion" in despues:
            eventos.emitir(db, "clasificacion", carpeta.organization_id, carpeta_id=carpeta.id)
        if "hereda_permisos" in despues:
            _conservar_acceso(db, usuario, carpeta)
            eventos.emitir(db, "permisos", carpeta.organization_id, carpeta_id=carpeta.id)
    db.commit()
    return carpeta


def mover(db, usuario, carpeta, destino_id: str):
    """Mueve la rama entera bajo `destino_id`. Administrar la carpeta y editar el destino."""
    if carpeta.entidad in ENTIDADES_PROTEGIDAS:
        raise error(409, "carpeta_protegida")
    destino = obtener(db, destino_id)
    if destino.ruta.startswith(carpeta.ruta):
        raise error(409, "carpeta_mover_dentro_de_si")
    m = mapa(db, usuario)
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        exigir_carpeta(db, usuario, carpeta.id, "admin", m)
        exigir_carpeta(db, usuario, destino.id, "editor", m)
    if _hermana_con_nombre(db, destino.id, carpeta.nombre, excepto=carpeta.id):
        raise error(409, "carpeta_nombre_repetido", nombre=carpeta.nombre)
    viejo, nuevo = carpeta.ruta, f"{destino.ruta}{carpeta.id}/"
    salto = destino.profundidad + 1 - carpeta.profundidad
    for c in descendientes(db, carpeta):
        c.ruta = nuevo + c.ruta[len(viejo):]
        c.profundidad = c.profundidad + salto
    antes = carpeta.padre_id
    carpeta.padre_id = destino.id
    auditar(db, usuario, "MOVE", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            antes={"padre_id": antes}, despues={"padre_id": destino.id})
    eventos.emitir(db, "permisos", carpeta.organization_id, carpeta_id=carpeta.id, motivo="mover")
    db.commit()
    return carpeta


# ── Ver ──────────────────────────────────────────────────────────────────────

def a_dict(carpeta, decision=None, estado=None) -> dict:
    return {
        "id": carpeta.id, "padre_id": carpeta.padre_id, "nombre": carpeta.nombre, "ruta": carpeta.ruta,
        "profundidad": carpeta.profundidad, "entidad": carpeta.entidad, "entidad_id": carpeta.entidad_id,
        "tipo_por_defecto_id": carpeta.tipo_por_defecto_id, "clasificacion": carpeta.clasificacion,
        "retencion_dias": carpeta.retencion_dias, "hereda_permisos": bool(carpeta.hereda_permisos),
        "protegida": carpeta.entidad in ENTIDADES_PROTEGIDAS,
        "clasificacion_efectiva": estado.clasificacion if estado else None,
        "retencion_efectiva": estado.retencion_dias if estado else None,
        "mi_nivel": decision.a_publico() if decision else None,
        "eliminado_en": carpeta.eliminado_en.isoformat() if carpeta.eliminado_en else None,
    }


def arbol(db, usuario) -> list[dict]:
    """Las carpetas que se pueden ver, con las carpetas de camino hasta ellas.

    Se ve una carpeta si se puede leer, si dentro hay un documento legible (se enseña el camino)
    o si se tiene `documentos.administrar` (para poner permisos). Una carpeta denegada no sale
    (enseñar su nombre ya dice que existe), salvo como camino hacia algo que sí se puede ver
    dentro de ella (solo el nombre; su contenido sigue filtrado).
    """
    from sqlalchemy import distinct
    from app.models.documents import Document, DocumentoCarpeta
    from app.services.documentos.permisos import legibles
    m = mapa(db, usuario)
    todas = {c.id: c for c in db.query(DocumentoCarpeta).filter(DocumentoCarpeta.eliminado_en.is_(None))}
    administra = tiene_capacidad(db, usuario, "documentos.administrar")
    visibles: set = set()
    for i in todas:
        if administra or m.nivel_de_carpeta(i).nivel >= LECTOR:
            visibles.add(i)
    con_documentos = {cid for (cid,) in db.query(distinct(Document.carpeta_id)).filter(
        Document.carpeta_id.isnot(None), Document.eliminado_en.is_(None), legibles(db, usuario, m))}
    for i in list(visibles | con_documentos):
        c = todas.get(i)
        if c is None:
            continue
        # El camino hasta lo que se puede ver se enseña (si no, no se llega); solo el nombre.
        for anc in (p for p in c.ruta.split("/") if p):
            if anc in todas:
                visibles.add(anc)
    salida = []
    for i in visibles:
        c = todas.get(i)
        if c is None:
            continue
        salida.append(a_dict(c, m.nivel_de_carpeta(i), m.carpetas.get(i)))
    return sorted(salida, key=lambda x: (x["profundidad"], x["nombre"].lower()))


def detalle(db, usuario, carpeta) -> dict:
    m = mapa(db, usuario)
    d = m.nivel_de_carpeta(carpeta.id)
    if d.nivel < LECTOR and not tiene_capacidad(db, usuario, "documentos.administrar"):
        raise error(404, "no_encontrado", que="carpeta")
    salida = a_dict(carpeta, d, m.carpetas.get(carpeta.id))
    salida["camino"] = [{"id": c.id, "nombre": c.nombre} for c in cadena(db, carpeta)]
    salida["puede"] = {"crear": d.nivel >= EDITOR or tiene_capacidad(db, usuario, "documentos.gestionar"),
                       "administrar": d.nivel >= ADMIN or tiene_capacidad(db, usuario, "documentos.administrar")}
    return salida
