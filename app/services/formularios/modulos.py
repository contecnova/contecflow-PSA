"""Formularios de otros módulos sobre el motor común (Auditorías F7, 30-11-2026; decisión D3).

Docs: docs/AUDITORIAS.md §16. PIR, evaluaciones de desempeño, actas de ALM, formularios públicos y
campos dinámicos del Service Desk guardan aquí su DEFINICIÓN (una plantilla del motor por
cuestionario, con versiones congeladas y huella) y sus RESPUESTAS (`frm_envios`, una fila por
registro del módulo, con la versión con la que se respondió y el resultado de `evaluar`). Cada
módulo sigue respondiendo por sus rutas con su forma de siempre: lo traduce
`formularios/adaptadores.py`.

- `plantilla_de_modulo`: la plantilla del módulo (la crea si falta). Su id es el del registro que
  la posee cuando lo hay (plantilla de PIR, ciclo de evaluación, formulario público, reglas del
  Service Desk); su `uso` es el del módulo, y por eso no sale en la biblioteca de Auditorías.
- `definir`: guarda una definición. Si es igual a la vigente (misma huella) no hace nada; si no,
  crea la versión siguiente, la guarda y la PUBLICA (congelada): las respuestas ya dadas siguen
  apuntando a la versión con la que se dieron. Con `borrador=True` (ciclo de evaluación aún en
  borrador) escribe en el borrador y no publica.
- `guardar_envio` / `envio` / `envios` / `borrar_envio`: las respuestas, evaluadas siempre con la
  evaluación común (`evaluar`, gemela de la de TypeScript) y su resumen guardado.

Todo por empresa (`organization_id` explícito). La auditoría encadenada la escribe cada módulo
(como antes), con su recurso.
"""
from __future__ import annotations

import uuid
from typing import Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.formularios import FrmEnvio, FrmPlantilla, FrmPregunta, FrmSeccion, FrmVersion
from app.services.formularios import adaptadores, esquema
from app.services.formularios.evaluar import evaluar


def clave_de(uso: str, ident: str) -> str:
    """Clave de la plantilla de un módulo: estable y válida (`<uso>_<id sin guiones>`)."""
    return f"{uso}_{str(ident).replace('-', '_').lower()}"[:80]


def plantilla_de_modulo(db: Session, org: str, *, uso: str, plantilla_id: Optional[str] = None,
                        clave: Optional[str] = None, nombres: Optional[dict] = None,
                        usuario_id: Optional[str] = None) -> FrmPlantilla:
    p = db.get(FrmPlantilla, plantilla_id) if plantilla_id else None
    if p is None and clave:
        p = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org, FrmPlantilla.clave == clave).first()
    if p is not None:
        if p.organization_id != org:
            from app.core.codigos_de_error import error
            raise error(404, "no_encontrado", que="formulario")
        if nombres and p.nombres != nombres:
            p.nombres = nombres
        return p
    p = FrmPlantilla(organization_id=org, clave=clave or clave_de(uso, plantilla_id or ""), uso=uso,
                     nombres=nombres or {"es": uso}, estado="borrador", sembrada=False, editada=True,
                     autor_id=usuario_id)
    if plantilla_id:
        p.id = plantilla_id
    db.add(p)
    db.flush()
    return p


def versiones(db: Session, plantilla: FrmPlantilla) -> list[FrmVersion]:
    return (db.query(FrmVersion).filter(FrmVersion.organization_id == plantilla.organization_id,
                                        FrmVersion.plantilla_id == plantilla.id)
            .order_by(FrmVersion.numero.desc()).all())


def vigente(db: Session, plantilla: FrmPlantilla) -> Optional[FrmVersion]:
    """La versión vigente (publicada) o, si no hay, la última (un borrador)."""
    vs = versiones(db, plantilla)
    if plantilla.version_vigente is not None:
        for v in vs:
            if v.numero == plantilla.version_vigente:
                return v
    return vs[0] if vs else None


def borrador(db: Session, plantilla: FrmPlantilla) -> Optional[FrmVersion]:
    return next((v for v in versiones(db, plantilla) if v.estado == "borrador"), None)


def definicion(db: Session, version: Optional[FrmVersion]) -> dict:
    """La definición de una versión en la forma de `evaluar` (con el id de cada pregunta)."""
    if version is None:
        return {"secciones": []}
    datos = esquema.contenido(db, version)
    ids = {p.clave: p.id for p in db.query(FrmPregunta.clave, FrmPregunta.id).filter(
        FrmPregunta.organization_id == version.organization_id, FrmPregunta.version_id == version.id)}
    for s in datos["secciones"]:
        for p in s["preguntas"]:
            p["id"] = ids.get(p["clave"])
    return {"secciones": datos["secciones"]}


def definiciones(db: Session, version_ids: Iterable[str], org: Optional[str] = None) -> dict:
    """{version_id: definición} de varias versiones en DOS consultas (secciones y preguntas), con la misma
    forma y el mismo orden que `definicion` (cierre de F7, 01-12-2026: las listas de evaluaciones y los
    agregados 360 ya no leen la definición versión a versión)."""
    ids = [i for i in set(version_ids or []) if i]
    if not ids:
        return {}
    qs = db.query(FrmSeccion).filter(FrmSeccion.version_id.in_(ids))
    qp = db.query(FrmPregunta).filter(FrmPregunta.version_id.in_(ids))
    if org is not None:
        qs = qs.filter(FrmSeccion.organization_id == org)
        qp = qp.filter(FrmPregunta.organization_id == org)
    secciones = qs.order_by(FrmSeccion.orden, FrmSeccion.clave).all()
    preguntas = qp.order_by(FrmPregunta.orden, FrmPregunta.clave).all()
    por_seccion: dict = {}
    for p in preguntas:
        fila = {k: getattr(p, k) for k in esquema.CAMPOS_PREGUNTA
                if k != "extra" or getattr(p, "extra", None) is not None}
        fila["id"] = p.id
        por_seccion.setdefault(p.seccion_id, []).append(fila)
    salida: dict = {i: {"secciones": []} for i in ids}
    for s in secciones:
        salida[s.version_id]["secciones"].append(
            {**{k: getattr(s, k) for k in esquema.CAMPOS_SECCION}, "preguntas": por_seccion.get(s.id, [])})
    return salida


def plantilla_por_clave(db: Session, org: str, clave: str) -> Optional[FrmPlantilla]:
    """La plantilla de módulo de la empresa con esa clave, sin crearla (lecturas)."""
    return db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org, FrmPlantilla.clave == clave).first()


def vigente_si_igual(db: Session, plantilla: Optional[FrmPlantilla], datos: dict) -> Optional[FrmVersion]:
    """La versión vigente publicada si su contenido es `datos` (forma de `evaluar`); si no, None. No escribe."""
    if plantilla is None:
        return None
    v = vigente(db, plantilla)
    return v if v is not None and v.estado == "publicada" and _misma(db, v, _limpia(datos)) else None


def limpia(datos: dict) -> dict:
    """La definición normalizada por el motor, sin ids ni órdenes (lo que guardaría `definir`)."""
    return _limpia(datos)


def _limpia(datos: dict) -> dict:
    """La definición normalizada (sin ids ni órdenes que no son contenido)."""
    return esquema.normalizar({"secciones": [
        {**{k: v for k, v in s.items() if k != "orden"},
         "preguntas": [{k: v for k, v in p.items() if k not in ("id", "orden")} for p in s.get("preguntas") or []]}
        for s in datos.get("secciones") or []]})


def _misma(db: Session, version: Optional[FrmVersion], datos: dict) -> bool:
    if version is None:
        return False
    actual = _limpia({"secciones": esquema.contenido(db, version)["secciones"]})
    return esquema.huella(actual) == esquema.huella(datos)


def _nueva_version(db: Session, plantilla: FrmPlantilla, usuario_id: Optional[str], idiomas=None) -> FrmVersion:
    numero = (db.query(func.max(FrmVersion.numero)).filter(FrmVersion.organization_id == plantilla.organization_id,
                                                          FrmVersion.plantilla_id == plantilla.id).scalar() or 0) + 1
    v = FrmVersion(organization_id=plantilla.organization_id, plantilla_id=plantilla.id, numero=numero,
                   estado="borrador", idiomas=idiomas, created_by=usuario_id)
    db.add(v)
    db.flush()
    return v


def definir(db: Session, plantilla: FrmPlantilla, datos: dict, *, usuario_id: Optional[str] = None,
            borrador_solo: bool = False, notas: Optional[str] = None, marcar_vigente: bool = True) -> FrmVersion:
    """Guarda la definición `datos` (forma de `evaluar`) en la plantilla; devuelve la versión a usar.

    `marcar_vigente=False` (el cuestionario propio de UN registro, p. ej. una PIR a la que se le
    añade un criterio): reutiliza una versión publicada con el mismo contenido o crea otra, pero la
    vigente de la plantilla no cambia.
    """
    limpia = _limpia(datos)
    if borrador_solo:
        v = borrador(db, plantilla) or _nueva_version(db, plantilla, usuario_id)
        esquema.guardar(db, v, limpia)
        return v
    actual = vigente(db, plantilla)
    if actual is not None and actual.estado == "publicada" and _misma(db, actual, limpia):
        return actual
    if not marcar_vigente:
        for v in versiones(db, plantilla):
            if v.estado == "publicada" and _misma(db, v, limpia):
                return v
        v = _nueva_version(db, plantilla, usuario_id)
    else:
        v = borrador(db, plantilla) or _nueva_version(db, plantilla, usuario_id)
    esquema.guardar(db, v, limpia)
    v.notas_cambio = notas
    esquema.publicar(db, v, usuario_id)
    if marcar_vigente or plantilla.version_vigente is None:
        plantilla.version_vigente = v.numero
    plantilla.estado = "publicada"
    db.flush()
    return v


def publicar_borrador(db: Session, plantilla: FrmPlantilla, usuario_id: Optional[str] = None) -> Optional[FrmVersion]:
    """Congela el borrador (p. ej. al activar un ciclo de evaluación)."""
    v = borrador(db, plantilla)
    if v is None:
        return vigente(db, plantilla)
    esquema.publicar(db, v, usuario_id)
    plantilla.version_vigente = v.numero
    plantilla.estado = "publicada"
    db.flush()
    return v


def seccion_unica(db: Session, version: FrmVersion, clave: str, titulos: dict) -> FrmSeccion:
    """La sección `clave` de una versión borrador (la crea si falta): para módulos de una sola lista."""
    esquema.exigir_editable(version)
    s = db.query(FrmSeccion).filter(FrmSeccion.organization_id == version.organization_id,
                                    FrmSeccion.version_id == version.id, FrmSeccion.clave == clave).first()
    if s is None:
        s = FrmSeccion(organization_id=version.organization_id, version_id=version.id, clave=clave, orden=0,
                       titulos=titulos, peso=1.0)
        db.add(s)
        db.flush()
    return s


# ── Envíos (respuestas) ──────────────────────────────────────────────────────

def envio(db: Session, org: str, origen_tipo: str, origen_id: str) -> Optional[FrmEnvio]:
    return db.query(FrmEnvio).filter(FrmEnvio.organization_id == org, FrmEnvio.origen_tipo == origen_tipo,
                                     FrmEnvio.origen_id == origen_id).first()


def envios(db: Session, origen_tipo: str, ids: Iterable[str], org: Optional[str] = None) -> dict:
    """{origen_id: envío} de varios registros en UNA consulta."""
    ids = [i for i in set(ids or []) if i]
    if not ids:
        return {}
    q = db.query(FrmEnvio).filter(FrmEnvio.origen_tipo == origen_tipo, FrmEnvio.origen_id.in_(ids))
    if org is not None:
        q = q.filter(FrmEnvio.organization_id == org)
    return {e.origen_id: e for e in q.all()}


def evaluar_envio(definicion_: dict, respuestas: dict, contexto: Optional[dict] = None) -> dict:
    return evaluar(definicion_, respuestas, {"contexto": contexto} if contexto else None)


def guardar_envio(db: Session, org: str, *, uso: str, origen_tipo: str, origen_id: str,
                  version: Optional[FrmVersion], respuestas: dict, usuario_id: Optional[str] = None,
                  combinar: bool = False, contexto: Optional[dict] = None, estado: Optional[str] = None,
                  definicion_: Optional[dict] = None) -> FrmEnvio:
    """Guarda (o pone al día) las respuestas del registro y su evaluación común."""
    e = envio(db, org, origen_tipo, origen_id)
    if e is None:
        e = FrmEnvio(id=origen_id, organization_id=org, uso=uso, origen_tipo=origen_tipo, origen_id=origen_id,
                     respuestas={})
        if db.get(FrmEnvio, origen_id) is not None:   # el id ya lo usa otro origen: uno nuevo
            e.id = str(uuid.uuid4())
        db.add(e)
    if version is not None:
        e.version_id = version.id
        e.plantilla_id = version.plantilla_id
    nuevas = dict(e.respuestas or {}) if combinar else {}
    nuevas.update(respuestas or {})
    e.respuestas = nuevas
    d = definicion_ if definicion_ is not None else definicion(db, db.get(FrmVersion, e.version_id)
                                                                if e.version_id else None)
    e.resultado = adaptadores.resumen(evaluar_envio(d, nuevas, contexto))
    if estado:
        e.estado = estado
    if usuario_id:
        e.respondido_por = usuario_id
    db.flush()
    return e


def resultado(db: Session, e: Optional[FrmEnvio], contexto: Optional[dict] = None) -> Optional[dict]:
    """El resumen de la evaluación común del envío; si falta (envío copiado por la migración 242), se calcula
    y se guarda."""
    if e is None:
        return None
    if e.resultado is None:
        e.resultado = adaptadores.resumen(evaluar_envio(definicion_de_envio(db, e), e.respuestas or {}, contexto))
    return e.resultado


def borrar_envio(db: Session, org: str, origen_tipo: str, origen_id: str) -> None:
    e = envio(db, org, origen_tipo, origen_id)
    if e is not None:
        db.delete(e)
        db.flush()


def definicion_de_envio(db: Session, e: Optional[FrmEnvio]) -> dict:
    if e is None or not e.version_id:
        return {"secciones": []}
    return definicion(db, db.get(FrmVersion, e.version_id))


def ser_formulario(db: Session, e: Optional[FrmEnvio], version: Optional[FrmVersion] = None) -> dict:
    """Lo que las pantallas necesitan para pintar el formulario con el ejecutor común."""
    v = version if version is not None else (db.get(FrmVersion, e.version_id) if e is not None and e.version_id
                                             else None)
    return {"version_id": v.id if v is not None else None, "version": v.numero if v is not None else None,
            "definicion": definicion(db, v), "respuestas": (e.respuestas if e is not None else {}) or {},
            "resultado": resultado(db, e)}
