"""Guarda: una versión de formulario publicada no se toca, venga de donde venga el cambio (Auditorías F1).

`app/services/formularios/esquema.exigir_editable` ya lo comprueba en cada escritura del servicio,
pero un cambio puede llegar por otro camino (una herramienta, una siembra, un script). Este
enganche de `before_flush` mira las filas nuevas, cambiadas o borradas de `frm_secciones` y
`frm_preguntas` de una versión y, si esa versión NO estaba en borrador al empezar la transacción
de la fila, corta con 409 `frm_version_congelada`. En `frm_versiones` publicadas o retiradas solo
se deja cambiar el estado (publicada → retirada) y las notas de cambio; ni huella, ni número, ni
idiomas, ni quién o cuándo se publicó, ni borrarla.

Lo que no ve (un `UPDATE` masivo con `query().update()`, SQL a mano) lo destapa
`esquema.intacta()`: la huella deja de cuadrar. Docs: docs/AUDITORIAS.md §10.4.
"""
from __future__ import annotations

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from app.core.codigos_de_error import error

#: Campos de una versión publicada que no cambian nunca.
_FIJOS = ("huella", "numero", "plantilla_id", "idiomas", "publicada_por", "publicada_en", "organization_id")


def _estado_previo(version) -> str:
    """El estado de la versión antes de los cambios pendientes (si se publica en esta misma
    transacción, sus filas aún se pueden escribir: es lo que hace la siembra)."""
    historia = inspect(version).attrs.estado.history
    if historia.deleted:
        return historia.deleted[0]
    return version.estado


def _congelada(session: Session, version_id: str, borradas: set) -> object:
    # import tardío: ciclo con app.models.formularios
    from app.models.formularios import FrmVersion
    if not version_id or version_id in borradas:
        return None
    with session.no_autoflush:
        version = session.get(FrmVersion, version_id)
    if version is None or _estado_previo(version) == "borrador":
        return None
    return version


def antes_de_guardar(session: Session, flush_context, instances) -> None:
    # import tardío: ciclo con app.models.formularios
    from app.models.formularios import FrmPregunta, FrmSeccion, FrmVersion
    versiones_borradas = {o.id for o in session.deleted if isinstance(o, FrmVersion) and o.estado == "borrador"}
    for o in session.deleted:
        if isinstance(o, FrmVersion) and _estado_previo(o) != "borrador":
            raise error(409, "frm_version_congelada", numero=o.numero)
    # 01-12-2026: con etiqueta. `session.dirty` devuelve un conjunto NUEVO en cada lectura, así que
    # `grupo is session.dirty` no era nunca cierto y una versión publicada se podía cambiar por el ORM.
    for nombre, grupo in (("new", session.new), ("dirty", session.dirty), ("deleted", session.deleted)):
        for o in grupo:
            if isinstance(o, (FrmSeccion, FrmPregunta)):
                _comprobar_parte(session, o, nombre, versiones_borradas)
            elif isinstance(o, FrmVersion) and nombre == "dirty" and _estado_previo(o) != "borrador":
                _comprobar_version_cambiada(o)


def _comprobar_parte(session: Session, o, nombre: str, versiones_borradas: set) -> None:
    """Una sección o pregunta no se crea, cambia ni borra en una versión congelada."""
    if nombre == "dirty" and not session.is_modified(o):
        return
    version = _congelada(session, getattr(o, "version_id", None), versiones_borradas)
    if version is not None:
        raise error(409, "frm_version_congelada", numero=version.numero)


def _comprobar_version_cambiada(o) -> None:
    """Una versión no borrador no cambia sus campos fijos ni vuelve a borrador."""
    estado = inspect(o).attrs
    if any(estado[c].history.has_changes() for c in _FIJOS):
        raise error(409, "frm_version_congelada", numero=o.numero)
    if o.estado == "borrador":
        raise error(409, "frm_version_congelada", numero=o.numero)


def registrar() -> None:
    if not event.contains(Session, "before_flush", antes_de_guardar):
        event.listen(Session, "before_flush", antes_de_guardar)
