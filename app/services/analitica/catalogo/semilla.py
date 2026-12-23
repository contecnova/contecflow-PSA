"""Sincroniza la semilla de producto (`app/data/analitica/*.yaml`) con la capa semántica de cada empresa.

Docs: docs/MOTOR_ANALITICO.md §3. Mismo patrón que el catálogo BPM y la biblioteca de
Certificaciones sembrados:

- inserta lo que falta, con `origen='semilla'` y la `version_semilla` de la semilla;
- pone al día las filas `origen='semilla'` de una versión anterior;
- respeta lo que la empresa ha cambiado (`origen='empresa'`): no se toca;
- una métrica de semilla cuya definición cambia vuelve a `borrador` (su certificación
  era de la definición anterior: D9), y queda auditado. Excepción (30-11-2026, §18.7): si
  el cambio SOLO añade dimensiones (la cifra no cambia) y compila, sigue certificada y se
  audita como recertificación automática con las dos huellas.
- PENDIENTE 102 (22-12-2026): una métrica de semilla en `borrador` cuya definición es la de la
  semilla (misma huella) y se puede servir (compila o su cálculo existe) la certifica el
  producto (`certificada_por` vacío), auditado (`analitica.certificar.sistema`). Así nace la
  siembra, así se arreglan solas las empresas ya sembradas en el arranque y así queda una
  métrica de semilla tras una versión nueva que cambia su definición (caduca la certificación
  anterior y la nueva definición la certifica el producto, los dos eventos en la cadena). Las
  retiradas y las editadas por la empresa (`origen='empresa'`, D9 con separación de funciones)
  no se tocan.

Se llama en el arranque (`sincronizar_todas`) y, de forma perezosa, la primera vez que
una empresa usa el motor (`asegurar`), así que una empresa nueva no necesita un gancho
en su alta. `sincronizar_empresa` no confirma; `asegurar` confirma la siembra única.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.analitica import (
    AnaliticaColumna, AnaliticaEntidad, AnaliticaGlosario, AnaliticaMetrica, AnaliticaRelacion,
)
from app.services.analitica.ajustes import volcar
from app.services.analitica.catalogo.vistas import nombre_de_vista, semilla
from app.services.textos_de_salida import texto
from app.db.contexto_de_tenant import con_empresa
from app.db.session import sin_filtro_de_tenant
from app.models.enterprise import AuditLog
from app.models.mfa import Organization
from app.services.analitica.catalogo.esquema import desde_semilla
from app.services.analitica.catalogo.fichas import FICHEROS_DE_METRICAS, fichero
from app.services.analitica.metricas.calculadas import existe
from app.services.analitica.metricas.compilador import compilar
from app.services.analitica.metricas.modelo import MetricQuery, definicion_de_fila, definicion_de_semilla
from app.services.analitica.metricas.version import campos_versionados, version_de

logger = logging.getLogger("contecflow.analitica")


def _i18n(d: Optional[dict]) -> Optional[str]:
    return volcar(d) if d else None


def _entidades(db: Session, org: str) -> dict[str, AnaliticaEntidad]:
    return {e.clave: e for e in db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org)}


def _sincronizar_entidad(db: Session, org: str, e: dict, existentes: dict, version: int, informe: dict) -> None:
    fila = existentes.get(e["clave"])
    campos = dict(vista=nombre_de_vista(e["clave"]), etiqueta_i18n=_i18n(e.get("etiqueta")),
                  descripcion_i18n=_i18n(e.get("descripcion")), columna_fecha=e.get("columna_fecha"),
                  columna_proyecto=e.get("columna_proyecto"), columna_usuario=e.get("columna_usuario"))
    if fila is None:
        fila = AnaliticaEntidad(organization_id=org, clave=e["clave"], origen="semilla", activa=True,
                                version_semilla=version, **campos)
        db.add(fila)
        existentes[e["clave"]] = fila
        informe["entidades"] += 1
    elif fila.origen == "semilla" and (fila.version_semilla or 0) < version:
        for k, v in campos.items():
            setattr(fila, k, v)
        fila.version_semilla = version
        informe["entidades"] += 1
    else:
        # La vista y las columnas de alcance son del producto (DDL): siempre al día.
        fila.vista = campos["vista"]
        fila.columna_proyecto, fila.columna_usuario = campos["columna_proyecto"], campos["columna_usuario"]


def _al_dia_si_cambia(actual: AnaliticaColumna, campos: dict) -> bool:
    """Pone al día una columna de semilla; True si algo ha cambiado."""
    cambio = False
    for k, v in campos.items():
        if getattr(actual, k) != v:
            setattr(actual, k, v)
            cambio = True
    return cambio


def _sincronizar_columna(db: Session, org: str, e: dict, fila: AnaliticaEntidad, c: dict, actual,
                         informe: dict) -> None:
    campos = dict(tipo=c.get("tipo", "texto"), etiqueta_i18n=_i18n(c.get("etiqueta")),
                  descripcion_i18n=_i18n(c.get("descripcion")), value_map=volcar(c.get("value_map")),
                  unidad=c.get("unidad"), sinonimos=volcar(c.get("sinonimos")),
                  sensibilidad=c.get("sensibilidad", "interna"),
                  # F6 de Auditorías: la entidad puede fijar la capacidad de todas sus columnas.
                  capacidad_requerida=c.get("capacidad_requerida") or e.get("capacidad_requerida"))
    if actual is None:
        db.add(AnaliticaColumna(organization_id=org, entidad_id=fila.id, columna=c["columna"],
                                origen="semilla", visible=True, **campos))
        informe["columnas"] += 1
    elif actual.origen == "semilla":
        informe["columnas"] += int(_al_dia_si_cambia(actual, campos))
    else:
        # La empresa la editó: se respeta, salvo el tipo (es del DDL de la vista).
        actual.tipo = campos["tipo"]


def _sincronizar_columnas(db: Session, org: str, e: dict, fila: AnaliticaEntidad, informe: dict) -> None:
    cols = {c.columna: c for c in db.query(AnaliticaColumna).filter(
        AnaliticaColumna.organization_id == org, AnaliticaColumna.entidad_id == fila.id)}
    for c in e.get("columnas") or []:
        _sincronizar_columna(db, org, e, fila, c, cols.get(c["columna"]), informe)
    # Columnas que la vista ya no tiene: se ocultan (no se borran: pueden tener historial).
    quitadas = set(cols) - {c["columna"] for c in e.get("columnas") or []}
    for nombre in quitadas:
        cols[nombre].visible = False


def _sincronizar_entidades(db: Session, org: str, datos: dict, informe: dict) -> dict[str, AnaliticaEntidad]:
    version = int(datos.get("version") or 1)
    existentes = _entidades(db, org)
    for e in datos.get("entidades") or []:
        _sincronizar_entidad(db, org, e, existentes, version, informe)
    db.flush()
    for e in datos.get("entidades") or []:
        _sincronizar_columnas(db, org, e, existentes[e["clave"]], informe)
    db.flush()
    return existentes


def _sincronizar_relaciones(db: Session, org: str, datos: dict, entidades: dict, informe: dict) -> None:
    hechas = {(r.entidad_origen_id, r.columna_origen, r.entidad_destino_id) for r in db.query(AnaliticaRelacion)
              .filter(AnaliticaRelacion.organization_id == org)}
    for r in datos.get("relaciones") or []:
        origen, destino = entidades.get(r["origen"]), entidades.get(r["destino"])
        if origen is None or destino is None:
            continue
        clave = (origen.id, r["columna_origen"], destino.id)
        if clave in hechas:
            continue
        db.add(AnaliticaRelacion(organization_id=org, entidad_origen_id=origen.id, columna_origen=r["columna_origen"],
                                 entidad_destino_id=destino.id, columna_destino=r["columna_destino"],
                                 cardinalidad="n:1", admite_nulos=bool(r.get("admite_nulos", True)), origen="fk",
                                 activa=True))
        hechas.add(clave)
        informe["relaciones"] += 1


def _sincronizar_glosario(db: Session, org: str, datos: dict, entidades: dict, informe: dict) -> None:
    filas = {g.termino: g for g in db.query(AnaliticaGlosario).filter(AnaliticaGlosario.organization_id == org)}
    for t in datos.get("terminos") or []:
        entidad = entidades.get(t.get("entidad") or "")
        campos = dict(definicion_i18n=_i18n(t.get("definicion")), alias=volcar(t.get("alias")),
                      entidad_id=entidad.id if entidad else None, metrica_clave=t.get("metrica"))
        fila = filas.get(t["termino"])
        if fila is None:
            db.add(AnaliticaGlosario(organization_id=org, termino=t["termino"], origen="semilla", **campos))
            informe["glosario"] += 1
        elif fila.origen == "semilla":
            for k, v in campos.items():
                setattr(fila, k, v)


def _campos_de_metrica(m: dict) -> dict:
    return dict(etiqueta_i18n=_i18n(m.get("etiqueta")), descripcion_i18n=_i18n(m.get("descripcion")),
                categoria=m.get("categoria"), tipo=m.get("tipo", "declarativa"), expresion=m.get("expresion"),
                entidad_base=m.get("entidad_base"), dimensiones=volcar(m.get("dimensiones") or []),
                filtros_defecto=volcar(m.get("filtros_defecto") or {}), grano=m.get("grano"),
                grafico_defecto=m.get("grafico_defecto"), handler=m.get("handler"),
                capacidad_requerida=m.get("capacidad_requerida"))


def _actualizar_de_semilla(fila: AnaliticaMetrica, campos: dict, definicion, nueva_version: str,
                           version_semilla: int, informe: dict) -> None:
    """Una fila de semilla de una versión anterior: se pone al día; si su definición cambia, su certificación
    caduca (D9) salvo que solo añada dimensiones y compile (§18.7)."""
    antes = campos_versionados(definicion_de_fila(fila))
    version_anterior = fila.version
    for k, v in campos.items():
        setattr(fila, k, v)
    fila.version_semilla = version_semilla
    informe["metricas"] += 1
    if fila.version == nueva_version:
        return
    fila.version = nueva_version
    if fila.estado != "certificada":
        return
    if solo_anade_dimensiones(antes, campos_versionados(definicion)) and _compila(definicion):
        # §18.7: la cifra no cambia (misma expresión, base, filtros, grano y cálculo; solo cortes
        # nuevos): la certificación sigue y queda auditado con las dos huellas.
        informe["recertificadas"].append({"clave": fila.clave, "antes": version_anterior, "ahora": nueva_version})
    else:
        fila.estado, fila.certificada_por, fila.certificada_en = "borrador", None, None
        informe["descertificadas"].append(fila.clave)


def _certificar_de_producto(fila: AnaliticaMetrica, definicion, nueva_version: str, informe: dict) -> None:
    """PENDIENTE 102: una métrica de semilla en borrador cuya definición es EXACTAMENTE la de la semilla
    (misma huella) y que se puede servir (compila o su cálculo existe) la certifica el producto: sin persona
    (`certificada_por` vacío), auditado en la cadena (`analitica.certificar.sistema`). Nunca toca una retirada
    (decisión de la empresa) ni una editada (`origen='empresa'`: sigue D9 con separación de funciones)."""
    if fila.origen != "semilla" or fila.estado != "borrador" or fila.version != nueva_version:
        return
    if not _servible(definicion, nueva_version):
        return
    fila.estado, fila.certificada_por, fila.certificada_en = "certificada", None, datetime.now(timezone.utc)
    informe["certificadas_producto"].append({"clave": fila.clave, "version": nueva_version})


def _sincronizar_metricas(db: Session, org: str, datos: dict, informe: dict) -> None:
    version_semilla = int(datos.get("version") or 1)
    filas = {m.clave: m for m in db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org)}
    for m in datos.get("metricas") or []:
        definicion = definicion_de_semilla(m)
        campos = _campos_de_metrica(m)
        nueva_version = version_de(definicion)
        fila = filas.get(m["clave"])
        if fila is None:
            fila = AnaliticaMetrica(organization_id=org, clave=m["clave"], estado="borrador", origen="semilla",
                                    version=nueva_version, version_semilla=version_semilla, **campos)
            db.add(fila)
            informe["metricas"] += 1
        elif fila.origen == "semilla" and (fila.version_semilla or 0) < version_semilla:
            _actualizar_de_semilla(fila, campos, definicion, nueva_version, version_semilla, informe)
        _certificar_de_producto(fila, definicion, nueva_version, informe)


def solo_anade_dimensiones(antes: dict, ahora: dict) -> bool:
    """¿El cambio de definición solo AÑADE dimensiones? Entonces ninguna cifra ya certificada cambia (§18.7)."""
    fijos = [k for k in set(antes) | set(ahora) if k != "dimensiones"]
    if any(antes.get(k) != ahora.get(k) for k in fijos):
        return False
    previas, nuevas = set(antes.get("dimensiones") or []), set(ahora.get("dimensiones") or [])
    return previas < nuevas


#: Resultado de comprobar cada definición de producto, por huella (`version_de`, que incluye la clave). Las
#: definiciones de semilla son las mismas en todas las empresas: se compilan una vez por proceso, no por empresa.
_SERVIBLES: dict[str, bool] = {}


def _servible(definicion, version: str) -> bool:
    """¿Se puede servir tal cual? Declarativa: compila con todas sus dimensiones; calculada: su cálculo existe."""
    if version not in _SERVIBLES:
        if (definicion.tipo or "declarativa") == "calculada":
            _SERVIBLES[version] = existe(definicion.handler)
        else:
            _SERVIBLES[version] = _compila(definicion)
    return _SERVIBLES[version]


def _maximo_de_dimensiones() -> int:
    """El tope de dimensiones por consulta del contrato (`MetricQuery.dimensions`), sin repetirlo aquí."""
    topes = [getattr(r, "max_length", None) for r in MetricQuery.model_fields["dimensions"].metadata]
    return next((t for t in topes if t), 1)


def _compila(definicion) -> bool:
    """Todas las dimensiones existen y se unen sin duplicar filas (compilación pura con la semilla, sin datos).
    Se comprueban en tandas del tope por consulta: una métrica puede declarar más cortes de los que una sola
    consulta pide a la vez (p. ej. `auditorias_total`, 11)."""
    dims, tope = list(definicion.dimensiones), _maximo_de_dimensiones()
    tandas = [dims[i:i + tope] for i in range(0, len(dims), tope)] or [[]]
    try:
        esquema = desde_semilla(semilla("entidades"))
        for tanda in tandas:
            compilar(definicion, MetricQuery(metric=definicion.clave, dimensions=tanda), esquema, solo_validar=True)
        return True
    except Exception:  # si no compila, a borrador como siempre
        logger.debug("_compila: excepcion ignorada", exc_info=True)
        return False


def sincronizar_empresa(db: Session, org: str) -> dict:
    """Pone al día la capa semántica de `org` con la semilla. No confirma."""
    informe = {"entidades": 0, "columnas": 0, "relaciones": 0, "glosario": 0, "metricas": 0, "descertificadas": [],
               "recertificadas": [], "certificadas_producto": []}
    datos = semilla("entidades")
    entidades = _sincronizar_entidades(db, org, datos, informe)
    _sincronizar_relaciones(db, org, datos, entidades, informe)
    _sincronizar_glosario(db, org, semilla("glosario"), entidades, informe)
    # F5: catálogo único. Las declarativas, las 108 restantes del registro Python y las 133 series de
    # las alertas (cada fichero con su `version`; `catalogo/fichas.py`).
    for nombre in FICHEROS_DE_METRICAS:
        _sincronizar_metricas(db, org, fichero(nombre), informe)
    db.flush()
    if informe["descertificadas"]:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, None, "UPDATE", "analitica_metricas", None, _nombre_de_lote(informe["descertificadas"]),
                  new_values={"estado": "borrador"},
                  metadata={"evento": "analitica.descertificar.semilla", "metricas": informe["descertificadas"],
                            "motivo": texto("metrica.semilla_cambio")},
                  organization_id=org)
    if informe["recertificadas"]:
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, None, "APPROVE", "analitica_metricas", None,
                  _nombre_de_lote([r["clave"] for r in informe["recertificadas"]]),
                  new_values={"estado": "certificada"},
                  metadata={"evento": "analitica.certificar.automatica", "metricas": informe["recertificadas"],
                            "motivo": texto("metrica.semilla_dimensiones")},
                  organization_id=org)
    _auditar_certificadas_por_el_producto(db, org, informe["certificadas_producto"])
    return informe


def _nombre_de_lote(claves: list[str]) -> str:
    """El nombre legible del evento (`resource_name`, 255): las claves que caben; la lista entera va en `metricas`."""
    tope = AuditLog.__table__.c.resource_name.type.length
    nombre = ", ".join(claves)
    return nombre if len(nombre) <= tope else nombre[:tope - 1] + "…"


def _auditar_certificadas_por_el_producto(db: Session, org: str, certificadas: list[dict]) -> None:
    """Un solo evento encadenado por sincronización (no uno por métrica: 287 en la siembra), con cada clave y
    su huella: quién (el producto, sin persona), qué definición y por qué."""
    if not certificadas:
        return
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, None, "APPROVE", "analitica_metricas", None, _nombre_de_lote([c["clave"] for c in certificadas]),
              new_values={"estado": "certificada"},
              metadata={"evento": "analitica.certificar.sistema", "metricas": certificadas,
                        "motivo": texto("metrica.semilla_certificada")},
              organization_id=org)


def asegurar(db: Session, org: str) -> None:
    """La primera vez que la empresa usa el motor, siembra su capa semántica."""
    hay = db.query(AnaliticaEntidad.id).filter(AnaliticaEntidad.organization_id == org).first()
    if hay is None:
        sincronizar_empresa(db, org)
        db.commit()   # siembra única de la empresa: se confirma aunque quien llama solo lea


def sincronizar_todas(db: Session) -> int:
    """Arranque: todas las empresas, cada una con su contexto. Confirma por empresa. Devuelve cuántas cambiaron."""
    with sin_filtro_de_tenant(db):
        orgs = [o for (o,) in db.query(Organization.id).all()]
    cambiadas = 0
    for org in orgs:
        try:
            with con_empresa(db, org):
                informe = sincronizar_empresa(db, org)
                db.commit()
            cambiadas += int(any(v for k, v in informe.items()))
        except Exception:  # una empresa no impide las demás
            db.rollback()
            logger.warning("analitica: no se pudo sincronizar la semilla de %s", org, exc_info=True)
    return cambiadas
