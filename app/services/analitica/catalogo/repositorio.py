"""Capa semántica de una empresa: lectura (esquema en memoria) y edición gobernada (docs/MOTOR_ANALITICO.md §3).

Todo acotado a la empresa (`organization_id` explícito en cada consulta, además del
filtro de la sesión). La empresa (capacidad `analitica.catalogo`) puede renombrar,
describir, añadir sinónimos y `value_map`, ocultar columnas o entidades, marcar
sensibilidad y declarar relaciones manuales; nunca cambia el DDL de las vistas.

Las escrituras confirman (la transacción la decide el servicio, no la API).

Privilegios: BAJAR la sensibilidad de una columna (p. ej. de `salarial` a `interna`) o
quitarle la capacidad que pide es desclasificar datos: solo con `analitica.certificar`
(administración). Cada cambio deja auditoría (`analitica.catalogo.cambiar`).
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.analitica import (
    SENSIBILIDADES, AnaliticaColumna, AnaliticaEntidad, AnaliticaGlosario, AnaliticaRelacion,
)
from app.services.analitica.ajustes import cargar, texto, volcar
from app.services.analitica.catalogo.esquema import Columna, Entidad, Esquema, Relacion
from app.services.formato_regional import idioma_en_curso

_RANGO = {s: i for i, s in enumerate(SENSIBILIDADES)}


def _no_encontrado(clave: str):
    from app.core.codigos_de_error import error
    return error(404, "analitica_elemento_no_encontrado", clave=clave)


def _invalido(campo: str):
    from app.core.codigos_de_error import error
    return error(422, "analitica_campo_no_valido", campo=campo)


def legibles_de_semilla() -> dict[str, tuple[str, ...]]:
    """Columnas legibles (código y nombre) de cada entidad: son del producto (como el DDL), no de la empresa."""
    from app.services.analitica.catalogo.vistas import semilla
    return {e["clave"]: tuple(e.get("legibles") or ()) for e in semilla("entidades").get("entidades") or []}


def esquema_de(db: Session, org: str) -> Esquema:
    """El esquema semántico vigente de la empresa (siembra la primera vez)."""
    from app.services.analitica.catalogo.semilla import asegurar
    entidades = db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org).all()
    if not entidades:
        # Punto 41 (09-12-2026): la siembra se comprueba con esta misma lectura (antes, una consulta más siempre).
        asegurar(db, org)
        entidades = db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org).all()
    por_id = {e.id: e for e in entidades}
    columnas: dict[str, list] = {}
    filas_columnas = db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == org).order_by(
        AnaliticaColumna.columna).all()
    for c in filas_columnas:
        columnas.setdefault(c.entidad_id, []).append(Columna(c.columna, c.tipo, c.sensibilidad, c.capacidad_requerida,
                                                             bool(c.visible)))
    legibles = legibles_de_semilla()
    salida = {e.clave: Entidad(e.clave, e.vista, tuple(columnas.get(e.id, [])), e.columna_fecha, e.columna_proyecto,
                               e.columna_usuario, bool(e.activa), legibles.get(e.clave, ()))
              for e in entidades}
    relaciones = []
    for r in db.query(AnaliticaRelacion).filter(AnaliticaRelacion.organization_id == org,
                                                AnaliticaRelacion.activa.is_(True)):
        o, d = por_id.get(r.entidad_origen_id), por_id.get(r.entidad_destino_id)
        if o and d:
            relaciones.append(Relacion(o.clave, r.columna_origen, d.clave, r.columna_destino, bool(r.admite_nulos)))
    return Esquema(salida, tuple(relaciones), filas_entidades=tuple(entidades), filas_columnas=tuple(filas_columnas))


# ── Serialización ─────────────────────────────────────────────────────────────

def serializar_entidad(e: AnaliticaEntidad, columnas: Optional[list] = None, idioma: Optional[str] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    datos = {"id": e.id, "clave": e.clave, "vista": e.vista, "etiqueta": texto(e.etiqueta_i18n, idioma),
             "etiqueta_i18n": cargar(e.etiqueta_i18n, {}), "descripcion": texto(e.descripcion_i18n, idioma),
             "descripcion_i18n": cargar(e.descripcion_i18n, {}), "columna_fecha": e.columna_fecha,
             "activa": bool(e.activa), "origen": e.origen, "version_semilla": e.version_semilla,
             "almacen": {"estado": e.almacen_estado, "filas": e.almacen_filas,
                         "cargado_en": e.almacen_cargado_en.isoformat() if e.almacen_cargado_en else None}}
    if columnas is not None:
        datos["columnas"] = [serializar_columna(c, idioma) for c in columnas]
    return datos


def serializar_columna(c: AnaliticaColumna, idioma: Optional[str] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    return {"id": c.id, "columna": c.columna, "tipo": c.tipo, "etiqueta": texto(c.etiqueta_i18n, idioma),
            "etiqueta_i18n": cargar(c.etiqueta_i18n, {}), "descripcion_i18n": cargar(c.descripcion_i18n, {}),
            "value_map": cargar(c.value_map, {}), "unidad": c.unidad, "sinonimos": cargar(c.sinonimos, []),
            "sensibilidad": c.sensibilidad, "capacidad_requerida": c.capacidad_requerida, "visible": bool(c.visible),
            "origen": c.origen}


def listar_entidades(db: Session, org: str, idioma: Optional[str] = None, con_columnas: bool = True) -> list[dict]:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.services.analitica.catalogo.semilla import asegurar
    asegurar(db, org)
    entidades = (db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org)
                 .order_by(AnaliticaEntidad.clave).all())
    cols: dict[str, list] = {}
    if con_columnas:
        for c in db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == org).order_by(
                AnaliticaColumna.columna):
            cols.setdefault(c.entidad_id, []).append(c)
    return [serializar_entidad(e, cols.get(e.id, []) if con_columnas else None, idioma) for e in entidades]


def _entidad(db: Session, org: str, clave: str) -> AnaliticaEntidad:
    e = db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org,
                                          AnaliticaEntidad.clave == clave).first()
    if e is None:
        raise _no_encontrado(clave)
    return e


def _i18n(valor: Any, campo: str) -> Optional[str]:
    if valor is None:
        return None
    if not isinstance(valor, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in valor.items()):
        raise _invalido(campo)
    return volcar({k: v[:2000] for k, v in valor.items() if k in ("es", "en", "zh") and v})


def _auditar(db: Session, usuario, recurso: str, ident: str, nombre: str, antes: dict, despues: dict) -> None:
    from app.services.audit import audit_log
    audit_log(db, usuario, "UPDATE", recurso, ident, nombre, old_values=antes, new_values=despues,
              metadata={"evento": "analitica.catalogo.cambiar"})


def editar_entidad(db: Session, usuario, org: str, clave: str, datos: dict) -> dict:
    e = _entidad(db, org, clave)
    antes = {k: getattr(e, k) for k in ("etiqueta_i18n", "descripcion_i18n", "activa")}
    if "etiqueta_i18n" in datos:
        e.etiqueta_i18n = _i18n(datos["etiqueta_i18n"], "etiqueta_i18n")
    if "descripcion_i18n" in datos:
        e.descripcion_i18n = _i18n(datos["descripcion_i18n"], "descripcion_i18n")
    if "activa" in datos and datos["activa"] is not None:
        e.activa = bool(datos["activa"])
    e.origen = "empresa"
    despues = {k: getattr(e, k) for k in antes}
    _auditar(db, usuario, "analitica_entidades", e.id, e.clave, antes, despues)
    db.commit()
    return serializar_entidad(e)


def _exigir_certificar(capacidades: set) -> None:
    """Rebajar la protección de una columna pide `analitica.certificar`."""
    if "analitica.certificar" not in capacidades:
        from app.core.codigos_de_error import error
        raise error(403, "capacidad_requerida", capacidad="analitica.certificar")


def _editar_sensibilidad(c: AnaliticaColumna, datos: dict, capacidades: set) -> None:
    if "sensibilidad" not in datos or datos["sensibilidad"] is None:
        return
    nueva = str(datos["sensibilidad"])
    if nueva not in _RANGO:
        raise _invalido("sensibilidad")
    if _RANGO[nueva] < _RANGO.get(c.sensibilidad, 1):
        _exigir_certificar(capacidades)
    c.sensibilidad = nueva


def _editar_capacidad(c: AnaliticaColumna, datos: dict, capacidades: set) -> None:
    from app.core.capacidades import CAPACIDADES
    if "capacidad_requerida" not in datos:
        return
    nueva = datos["capacidad_requerida"] or None
    if nueva is not None and nueva not in CAPACIDADES:
        raise _invalido("capacidad_requerida")
    if c.capacidad_requerida and nueva != c.capacidad_requerida:
        _exigir_certificar(capacidades)
    c.capacidad_requerida = nueva


def _sinonimos(lista: Any) -> Optional[str]:
    if lista is not None and (not isinstance(lista, list) or not all(isinstance(s, str) for s in lista)):
        raise _invalido("sinonimos")
    return volcar([s[:100] for s in lista][:50] if lista else None)


def _editar_descripcion(c: AnaliticaColumna, datos: dict) -> None:
    """Textos, códigos, sinónimos, unidad y visibilidad (lo que no rebaja la protección)."""
    if "etiqueta_i18n" in datos:
        c.etiqueta_i18n = _i18n(datos["etiqueta_i18n"], "etiqueta_i18n")
    if "descripcion_i18n" in datos:
        c.descripcion_i18n = _i18n(datos["descripcion_i18n"], "descripcion_i18n")
    if "value_map" in datos:
        if datos["value_map"] is not None and not isinstance(datos["value_map"], dict):
            raise _invalido("value_map")
        c.value_map = volcar(datos["value_map"])
    if "sinonimos" in datos:
        c.sinonimos = _sinonimos(datos["sinonimos"])
    if "unidad" in datos:
        c.unidad = (datos["unidad"] or None) and str(datos["unidad"])[:30]
    if "visible" in datos and datos["visible"] is not None:
        c.visible = bool(datos["visible"])


def editar_columna(db: Session, usuario, org: str, clave: str, columna: str, datos: dict, capacidades: set) -> dict:
    e = _entidad(db, org, clave)
    c = db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == org, AnaliticaColumna.entidad_id == e.id,
                                          AnaliticaColumna.columna == columna).first()
    if c is None:
        raise _no_encontrado(f"{clave}.{columna}")
    campos = ("etiqueta_i18n", "descripcion_i18n", "value_map", "unidad", "sinonimos", "sensibilidad",
              "capacidad_requerida", "visible")
    antes = {k: getattr(c, k) for k in campos}
    _editar_sensibilidad(c, datos, capacidades)
    _editar_capacidad(c, datos, capacidades)
    _editar_descripcion(c, datos)
    c.origen = "empresa"
    _auditar(db, usuario, "analitica_columnas", c.id, f"{clave}.{columna}", antes, {k: getattr(c, k) for k in campos})
    db.commit()
    return serializar_columna(c)


# ── Glosario ─────────────────────────────────────────────────────────────────

def serializar_termino(g: AnaliticaGlosario, idioma: Optional[str] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    return {"id": g.id, "termino": g.termino, "definicion": texto(g.definicion_i18n, idioma),
            "definicion_i18n": cargar(g.definicion_i18n, {}), "alias": cargar(g.alias, []),
            "entidad_id": g.entidad_id, "metrica_clave": g.metrica_clave, "origen": g.origen}


def listar_glosario(db: Session, org: str, idioma: Optional[str] = None) -> list[dict]:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    return [serializar_termino(g, idioma) for g in db.query(AnaliticaGlosario)
            .filter(AnaliticaGlosario.organization_id == org).order_by(AnaliticaGlosario.termino)]


def guardar_termino(db: Session, usuario, org: str, datos: dict, termino_id: Optional[str] = None) -> dict:
    if termino_id:
        g = db.query(AnaliticaGlosario).filter(AnaliticaGlosario.organization_id == org,
                                               AnaliticaGlosario.id == termino_id).first()
        if g is None:
            raise _no_encontrado(termino_id)
    else:
        termino = (datos.get("termino") or "").strip()
        if not termino:
            raise _invalido("termino")
        if db.query(AnaliticaGlosario.id).filter(AnaliticaGlosario.organization_id == org,
                                                 AnaliticaGlosario.termino == termino).first():
            from app.core.codigos_de_error import error
            raise error(409, "analitica_clave_existente", clave=termino)
        g = AnaliticaGlosario(organization_id=org, termino=termino[:200])
        db.add(g)
    if "definicion_i18n" in datos:
        g.definicion_i18n = _i18n(datos["definicion_i18n"], "definicion_i18n")
    if "alias" in datos:
        alias = datos["alias"] or []
        if not isinstance(alias, list):
            raise _invalido("alias")
        g.alias = volcar([str(a)[:100] for a in alias][:50])
    if "entidad" in datos:
        g.entidad_id = _entidad(db, org, datos["entidad"]).id if datos["entidad"] else None
    if "metrica_clave" in datos:
        g.metrica_clave = (datos["metrica_clave"] or None)
    g.origen = "empresa"
    db.flush()
    _auditar(db, usuario, "analitica_glosario", g.id, g.termino, {}, serializar_termino(g))
    db.commit()
    return serializar_termino(g)


def borrar_termino(db: Session, usuario, org: str, termino_id: str) -> None:
    g = db.query(AnaliticaGlosario).filter(AnaliticaGlosario.organization_id == org,
                                           AnaliticaGlosario.id == termino_id).first()
    if g is None:
        raise _no_encontrado(termino_id)
    from app.services.audit import audit_log
    audit_log(db, usuario, "DELETE", "analitica_glosario", g.id, g.termino,
              metadata={"evento": "analitica.catalogo.cambiar"})
    db.delete(g)
    db.commit()


# ── Relaciones ───────────────────────────────────────────────────────────────

def listar_relaciones(db: Session, org: str) -> list[dict]:
    por_id = {e.id: e.clave for e in db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org)}
    return [{"id": r.id, "origen": por_id.get(r.entidad_origen_id), "columna_origen": r.columna_origen,
             "destino": por_id.get(r.entidad_destino_id), "columna_destino": r.columna_destino,
             "cardinalidad": r.cardinalidad, "admite_nulos": bool(r.admite_nulos), "origen_dato": r.origen,
             "activa": bool(r.activa)}
            for r in db.query(AnaliticaRelacion).filter(AnaliticaRelacion.organization_id == org)]


def crear_relacion(db: Session, usuario, org: str, datos: dict) -> dict:
    o, d = _entidad(db, org, datos.get("origen") or ""), _entidad(db, org, datos.get("destino") or "")
    for ent, col, campo in ((o, datos.get("columna_origen"), "columna_origen"),
                            (d, datos.get("columna_destino"), "columna_destino")):
        if not db.query(AnaliticaColumna.id).filter(AnaliticaColumna.organization_id == org,
                                                    AnaliticaColumna.entidad_id == ent.id,
                                                    AnaliticaColumna.columna == (col or "")).first():
            raise _invalido(campo)
    r = AnaliticaRelacion(organization_id=org, entidad_origen_id=o.id, columna_origen=datos["columna_origen"],
                          entidad_destino_id=d.id, columna_destino=datos["columna_destino"], cardinalidad="n:1",
                          admite_nulos=bool(datos.get("admite_nulos", True)), origen="manual", activa=True)
    db.add(r)
    db.flush()
    _auditar(db, usuario, "analitica_relaciones", r.id, f"{o.clave}->{d.clave}", {}, {"columna": r.columna_origen})
    db.commit()
    return {"id": r.id}


def activar_relacion(db: Session, usuario, org: str, relacion_id: str, activa: bool) -> dict:
    r = db.query(AnaliticaRelacion).filter(AnaliticaRelacion.organization_id == org,
                                           AnaliticaRelacion.id == relacion_id).first()
    if r is None:
        raise _no_encontrado(relacion_id)
    antes = {"activa": bool(r.activa)}
    r.activa = bool(activa)
    _auditar(db, usuario, "analitica_relaciones", r.id, r.columna_origen, antes, {"activa": r.activa})
    db.commit()
    return {"id": r.id, "activa": r.activa}
