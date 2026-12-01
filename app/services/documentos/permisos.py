"""Quién puede qué sobre una carpeta o un documento: herencia por el árbol y excepciones.

Manual: docs/DOCUMENTOS.md §3. Idea traída del origen («la concesión más cercana manda»),
expresada con los sujetos de contecflow (persona, rol, departamento, equipo) y sus niveles
(lector, editor, administrador).

REGLAS, en este orden:

1. **El autor** de un documento es su administrador. Siempre.
2. **Denegación sobre el documento** (`document_permissions.denegar`) para alguno de tus sujetos
   → nada. Gana a todo lo demás (también al rol de dirección y a ser del proyecto).
3. **Concesión sobre el documento** → ese nivel (y gana a una denegación heredada de carpeta).
4. **La carpeta más cercana con concesiones para ti** decide, subiendo por el árbol hasta la
   raíz o hasta una carpeta que **no hereda** (`hereda_permisos = False`, la excepción: desde ahí
   hacia abajo solo cuenta lo suyo). En una misma carpeta, una denegación gana; si no, el nivel
   más alto. Denegada → nada (salvo la regla 3).
5. **Accesos implícitos**, que **no** valen si la clasificación efectiva es «restringido»:
   rol de dirección (o superadmin) → administrador; miembro del proyecto del documento o de la
   carpeta de un proyecto (sin corte de herencia por medio) → lector.
6. Si nada concede, no hay acceso (como antes del gestor: sin carpeta no se veía nada ajeno).

`legibles(db, user)` es **la única** forma de filtrar documentos legibles en SQL: la usan la lista,
la carpeta, la papelera y la usará el índice de F2 (filtrar ANTES de ordenar por similitud). Un
test de contrato comprueba que da lo mismo que `nivel_en_documento` documento a documento.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy import and_, false, func, or_, select, true

from app.core.codigos_de_error import error
from app.services.documentos.comun import CLASIFICACIONES, NIVELES, ahora, aware, maxima, valor

LECTOR, EDITOR, ADMIN = 0, 1, 2
NINGUNO = -1

MOTIVO_AUTOR = "autor"
MOTIVO_DOC_DENEGADO = "documento_denegado"
MOTIVO_DOC_CONCEDIDO = "documento_concedido"
MOTIVO_CARPETA_DENEGADA = "carpeta_denegada"
MOTIVO_CARPETA_CONCEDIDA = "carpeta_concedida"
MOTIVO_DIRECCION = "direccion"
MOTIVO_PROYECTO = "proyecto"
MOTIVO_SIN_ACCESO = "sin_acceso"
MOTIVO_DE_MODULO = "de_modulo"         # D-27: documento de un módulo (lo decide el módulo)


@dataclass(frozen=True)
class Decision:
    nivel: int
    motivo: str

    @property
    def permitido(self) -> bool:
        return self.nivel >= LECTOR

    def a_publico(self) -> dict:
        return {"nivel": NIVELES[self.nivel] if self.nivel >= 0 else None, "motivo": self.motivo}


# ── Sujetos ──────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Sujetos:
    user_id: str
    rol: str
    departamento: str
    equipo: str
    direccion: bool          # rol admin o superadmin: acceso implícito (salvo «restringido»)


def sujetos_de(user) -> Sujetos:
    rol = valor(getattr(user, "role", "")) or ""
    return Sujetos(
        user_id=user.id, rol=rol,
        departamento=(getattr(user, "department", None) or "").strip().lower(),
        equipo=(getattr(user, "team", None) or "").strip().lower(),
        direccion=bool(getattr(user, "is_superadmin", False)) or rol == "admin",
    )


def _aplica(concesion, s: Sujetos, momento) -> bool:
    """La concesión es para alguno de los sujetos y no ha caducado.

    Como en `documents_service` desde 2026-09: si declara varios sujetos, tiene que cumplirlos
    todos; una concesión sin ningún sujeto está mal formada y no se aplica.
    """
    if not (concesion.user_id or concesion.role or concesion.department or getattr(concesion, "team", None)):
        return False
    if concesion.user_id and concesion.user_id != s.user_id:
        return False
    if concesion.role and concesion.role != s.rol:
        return False
    if concesion.department and concesion.department.strip().lower() != s.departamento:
        return False
    equipo = getattr(concesion, "team", None)
    if equipo and equipo.strip().lower() != s.equipo:
        return False
    caduca = aware(concesion.expires_at)
    return not (caduca and caduca < momento)


def _resolver(concesiones, s: Sujetos, momento) -> Optional[int]:
    """De las concesiones de UN objeto: None si ninguna aplica, NINGUNO si alguna deniega, si no
    el nivel más alto."""
    aplican = [c for c in concesiones if _aplica(c, s, momento)]
    if not aplican:
        return None
    if any(bool(getattr(c, "denegar", False)) for c in aplican):
        return NINGUNO
    return max(NIVELES.index(valor(c.access_level)) for c in aplican)


def _filtro_sql(M, s: Sujetos):
    """Predicado SQL «la concesión `M` es para estos sujetos y no ha caducado» (misma regla)."""
    al_menos_uno = or_(M.user_id.isnot(None), M.role.isnot(None), M.department.isnot(None), M.team.isnot(None))
    return and_(
        al_menos_uno,
        or_(M.user_id.is_(None), M.user_id == s.user_id),
        or_(M.role.is_(None), M.role == s.rol),
        or_(M.department.is_(None), func.lower(func.trim(M.department)) == s.departamento),
        or_(M.team.is_(None), func.lower(func.trim(M.team)) == s.equipo),
        or_(M.expires_at.is_(None), M.expires_at >= ahora()),
    )


# ── Mapa de carpetas (una pasada por petición) ───────────────────────────────

@dataclass
class EstadoDeCarpeta:
    concesion: Optional[int]     # la que manda por herencia (None, NINGUNO o nivel)
    proyecto: bool               # cuelga de la carpeta de un proyecto mío sin corte por medio
    clasificacion: str           # efectiva (propia, heredada o la de la empresa)
    retencion_dias: Optional[int]
    ruta: str
    eliminada: bool


@dataclass
class Mapa:
    sujetos: Sujetos
    carpetas: dict = field(default_factory=dict)    # id -> EstadoDeCarpeta
    tipos_minimos: dict = field(default_factory=dict)  # tipo_id -> clasificación mínima
    defecto: str = "interno"
    mis_proyectos: frozenset = frozenset()

    def nivel_de_carpeta(self, carpeta_id: Optional[str]) -> Decision:
        e = self.carpetas.get(carpeta_id)
        if e is None:
            return Decision(NINGUNO, MOTIVO_SIN_ACCESO)
        if e.concesion == NINGUNO:
            return Decision(NINGUNO, MOTIVO_CARPETA_DENEGADA)
        candidatos = []
        if e.concesion is not None:
            candidatos.append(Decision(e.concesion, MOTIVO_CARPETA_CONCEDIDA))
        if e.clasificacion != "restringido":
            if self.sujetos.direccion:
                candidatos.append(Decision(ADMIN, MOTIVO_DIRECCION))
            if e.proyecto:
                candidatos.append(Decision(LECTOR, MOTIVO_PROYECTO))
        return max(candidatos, key=lambda d: d.nivel) if candidatos else Decision(NINGUNO, MOTIVO_SIN_ACCESO)

    def clasificacion_de(self, doc) -> str:
        carpeta = self.carpetas.get(doc.carpeta_id)
        return maxima([doc.clasificacion, carpeta.clasificacion if carpeta else None,
                       self.tipos_minimos.get(doc.tipo_id), self.defecto]) or self.defecto


def mapa(db, user, *, org=None) -> Mapa:
    """Las carpetas de la empresa con lo que heredan para `user` (2 consultas + proyectos)."""
    from app.models.documents import DocumentoCarpeta, DocumentoPermisoCarpeta, DocumentoTipo
    from app.models.project import ProjectMember
    from app.services.documentos.comun import clasificacion_por_defecto, empresa_de

    s = sujetos_de(user)
    org = org or empresa_de(db, user)
    m = Mapa(sujetos=s, defecto=clasificacion_por_defecto(db, org))
    m.mis_proyectos = frozenset(p for (p,) in db.query(ProjectMember.project_id).filter(
        ProjectMember.user_id == s.user_id, ProjectMember.is_active.isnot(False)))
    m.tipos_minimos = {i: c for i, c in db.query(DocumentoTipo.id, DocumentoTipo.clasificacion_minima)
                       .filter(DocumentoTipo.clasificacion_minima.isnot(None))}
    filas = db.query(DocumentoCarpeta).order_by(DocumentoCarpeta.profundidad).all()
    concesiones: dict = {}
    for c in db.query(DocumentoPermisoCarpeta).filter(_filtro_sql(DocumentoPermisoCarpeta, s)):
        concesiones.setdefault(c.carpeta_id, []).append(c)
    momento = ahora()
    for f in filas:
        padre = m.carpetas.get(f.padre_id) if f.padre_id else None
        propia = _resolver(concesiones.get(f.id, []), s, momento)
        hereda = bool(f.hereda_permisos) and padre is not None
        concesion = propia if propia is not None else (padre.concesion if hereda else None)
        proyecto = (f.entidad == "project" and f.entidad_id in m.mis_proyectos) or (hereda and padre.proyecto)
        clasif = maxima([f.clasificacion, padre.clasificacion if padre else None]) or m.defecto
        retencion = f.retencion_dias if f.retencion_dias is not None else (padre.retencion_dias if padre else None)
        m.carpetas[f.id] = EstadoDeCarpeta(concesion, proyecto, clasif, retencion, f.ruta,
                                           f.eliminado_en is not None or bool(padre and padre.eliminada))
    return m


# ── Documento ────────────────────────────────────────────────────────────────

def _concesiones_de_documento(doc):
    return list(doc.permissions or [])


def nivel_en_documento(db, user, doc, m: Optional[Mapa] = None) -> Decision:
    """La decisión completa (nivel y motivo) para `user` sobre `doc`."""
    s = sujetos_de(user)
    if getattr(doc, "modulo", None):
        # D-27 (docs/DOCUMENTOS.md §28): documento propiedad de un módulo; su permiso lo decide el
        # módulo dueño (`app/services/documentos/adjuntos.py`), nunca el gestor.
        return Decision(NINGUNO, MOTIVO_DE_MODULO)
    if doc.created_by == s.user_id:
        return Decision(ADMIN, MOTIVO_AUTOR)
    propia = _resolver(_concesiones_de_documento(doc), s, ahora())
    if propia == NINGUNO:
        return Decision(NINGUNO, MOTIVO_DOC_DENEGADO)
    m = m or mapa(db, user, org=doc.organization_id)
    candidatos = []
    if propia is not None:
        candidatos.append(Decision(propia, MOTIVO_DOC_CONCEDIDO))
    carpeta = m.carpetas.get(doc.carpeta_id) if doc.carpeta_id else None
    if carpeta is not None and carpeta.concesion == NINGUNO:
        return max(candidatos, key=lambda d: d.nivel) if candidatos else Decision(NINGUNO, MOTIVO_CARPETA_DENEGADA)
    if carpeta is not None and carpeta.concesion is not None:
        candidatos.append(Decision(carpeta.concesion, MOTIVO_CARPETA_CONCEDIDA))
    if m.clasificacion_de(doc) != "restringido":
        if s.direccion:
            candidatos.append(Decision(ADMIN, MOTIVO_DIRECCION))
        # F4 (D13): el proyecto del documento son sus enlaces de proyecto (`documentos_enlaces`).
        proyectos = {e.entidad_id for e in (doc.enlaces or []) if e.entidad == "project"}
        if (proyectos & m.mis_proyectos) or (carpeta is not None and carpeta.proyecto):
            candidatos.append(Decision(LECTOR, MOTIVO_PROYECTO))
    return max(candidatos, key=lambda d: d.nivel) if candidatos else Decision(NINGUNO, MOTIVO_SIN_ACCESO)


def exigir_documento(db, user, doc, nivel) -> Decision:
    d = nivel_en_documento(db, user, doc)
    if d.nivel < NIVELES.index(valor(nivel)):
        raise error(403, "documento_acceso_insuficiente", detail="Insufficient access level to this document",
                    motivo=d.motivo)
    return d


def exigir_carpeta(db, user, carpeta_id, nivel, m: Optional[Mapa] = None) -> Decision:
    m = m or mapa(db, user)
    d = m.nivel_de_carpeta(carpeta_id)
    if d.nivel < NIVELES.index(valor(nivel)):
        raise error(403, "carpeta_acceso_insuficiente", motivo=d.motivo)
    return d


# ── El predicado SQL (la única forma de filtrar documentos legibles) ────────

def legibles(db, user, m: Optional[Mapa] = None):
    """Expresión booleana sobre `Document`: lo que `user` puede LEER (misma regla que arriba).

    No mira la papelera ni el archivo: eso lo decide quien lista. Contrato para F2: el índice
    filtra los fragmentos por los documentos que cumplan esto antes de ordenar.
    """
    from app.models.documents import Document, DocumentPermission

    m = m or mapa(db, user)
    s = m.sujetos
    concedidos = select(DocumentPermission.document_id).where(
        _filtro_sql(DocumentPermission, s), DocumentPermission.denegar.isnot(True))
    denegados = select(DocumentPermission.document_id).where(
        _filtro_sql(DocumentPermission, s), DocumentPermission.denegar.is_(True))

    carpetas_denegadas = [i for i, e in m.carpetas.items() if e.concesion == NINGUNO]
    carpetas_concedidas = [i for i, e in m.carpetas.items() if e.concesion is not None and e.concesion >= LECTOR]
    carpetas_de_proyecto = [i for i, e in m.carpetas.items() if e.proyecto and e.concesion != NINGUNO]
    carpetas_restringidas = [i for i, e in m.carpetas.items() if e.clasificacion == "restringido"]
    tipos_restringidos = [i for i, c in m.tipos_minimos.items() if c == "restringido"]

    if m.defecto == "restringido":
        restringido = true()
    else:
        # 01-12-2026: con la clasificación propia vacía (NULL), `= 'restringido'` da NULL en SQL y
        # `NOT (…)` también: el documento no salía por el acceso implícito (dirección, proyecto)
        # aunque la ficha sí lo abría. `_en` ya cubría el mismo caso para carpeta y tipo.
        restringido = or_(and_(Document.clasificacion.isnot(None), Document.clasificacion == "restringido"),
                          _en(Document.carpeta_id, carpetas_restringidas),
                          _en(Document.tipo_id, tipos_restringidos))
    implicito = or_(
        true() if s.direccion else false(),
        _enlazado(Document, "project", list(m.mis_proyectos)),
        _en(Document.carpeta_id, carpetas_de_proyecto),
    )
    # D-27 (docs/DOCUMENTOS.md §28): los documentos propiedad de un módulo nunca salen por el gestor
    # (listas, carpetas, búsqueda, índice de conocimiento); los sirve su módulo con su permiso.
    return and_(Document.modulo.is_(None), or_(
        Document.created_by == s.user_id,
        and_(Document.id.in_(concedidos), ~Document.id.in_(denegados)),
        and_(
            ~Document.id.in_(denegados),
            or_(Document.carpeta_id.is_(None), ~_en(Document.carpeta_id, carpetas_denegadas)),
            or_(_en(Document.carpeta_id, carpetas_concedidas), and_(~restringido, implicito)),
        ),
    ))


def _enlazado(Document, entidad: str, ids: list):
    """F4 (D13): el documento tiene un enlace a alguna de esas fichas (`documentos_enlaces`)."""
    from app.models.documents import DocumentoEnlace
    if not ids:
        return false()
    return Document.enlaces.any(and_(DocumentoEnlace.entidad == entidad, DocumentoEnlace.entidad_id.in_(ids)))


def _en(columna, ids: list):
    """`columna IN (ids)` que da falso (no NULL) con la columna vacía."""
    if not ids:
        return false()
    return and_(columna.isnot(None), columna.in_(ids))


def puede_administrar_politicas(db, user) -> bool:
    from app.services.documentos.comun import tiene_capacidad
    return tiene_capacidad(db, user, "documentos.administrar")


__all__ = ["Decision", "Mapa", "mapa", "nivel_en_documento", "exigir_documento", "exigir_carpeta", "legibles",
           "sujetos_de", "LECTOR", "EDITOR", "ADMIN", "NINGUNO", "CLASIFICACIONES"]
