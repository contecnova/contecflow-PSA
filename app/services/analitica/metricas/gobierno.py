"""Gobierno de las métricas: crear, editar, ensayar, certificar (D9) y retirar (docs/MOTOR_ANALITICO.md §4).

Ciclo: `borrador` → (ensayo) → `certificada` → `retirada`.

- Crear y editar: `analitica.catalogo`. Cambiar lo que define el SQL cambia la huella
  (`version`); si la métrica estaba certificada vuelve a `borrador` (su certificación era
  de la definición anterior) y queda auditado.
- Ensayar: compila con `WHERE 1 = 0` y lo ejecuta contra la vista de la empresa (no lee
  datos): valida expresión, dimensiones, uniones y permisos de columna. Guarda la
  versión ensayada.
- Certificar (D9): solo `analitica.certificar` (administración) y NUNCA quien la creó
  (separación de funciones); exige que la versión actual sea la ensayada. Las métricas
  de semilla no tienen autor: con la definición de fábrica tal cual las certifica el producto
  al sembrarlas (`catalogo/semilla.py`, PENDIENTE 102, `certificada_por` vacío); la que no se
  pudo servir así la certifica cualquier administrador. Editarla la pasa a `origen='empresa'`.
- Retirar: `analitica.certificar`. Una retirada no se consulta.
Cada paso confirma (la transacción la decide el servicio) y deja auditoría encadenada (`analitica.certificar`, `analitica.retirar`,
`analitica.catalogo.cambiar`).
"""
from __future__ import annotations
import logging

import re
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaMetrica
from app.services.analitica.ajustes import cargar, texto, volcar
from app.services.analitica.metricas.modelo import GRAFICOS, GRANOS, definicion_de_fila
from app.services.analitica.metricas.version import campos_versionados, version_de
from app.services.textos_de_salida import texto as texto_de_salida
from app.services.formato_regional import idioma_en_curso
from app.core.codigos_de_error import error
from app.services.analitica.ajustes import limites
from app.services.analitica.catalogo.repositorio import esquema_de
from app.services.analitica.catalogo.semilla import asegurar
from app.services.analitica.gobierno.alcance import alcance_de
from app.services.analitica.metricas.calculadas import existe
from app.services.analitica.metricas.compilador import compilar
from app.services.analitica.metricas.modelo import MetricQuery
from app.services.analitica.motor.ejecutar import dialecto_principal
from app.services.analitica.salida import legible
from app.services.analitica.sql.politica import aplicar, contexto_de
from app.services.analitica.sql.sesion import ejecutar_principal

_CLAVE = re.compile(r"^[a-z][a-z0-9_]{1,79}$")
_VERSIONADOS = ("tipo", "expresion", "entidad_base", "dimensiones", "filtros_defecto", "grano", "handler")


def _error(status: int, codigo: str, **datos):
    return error(status, codigo, **datos)


def serializar(m: AnaliticaMetrica, idioma: Optional[str] = None, detalle: bool = False) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    datos = {"id": m.id, "clave": m.clave, "etiqueta": texto(m.etiqueta_i18n, idioma),
             "descripcion": texto(m.descripcion_i18n, idioma), "categoria": m.categoria, "tipo": m.tipo,
             "entidad_base": m.entidad_base, "dimensiones": cargar(m.dimensiones, []), "grano": m.grano,
             "grafico_defecto": m.grafico_defecto, "estado": m.estado, "version": m.version,
             "certificada_por": m.certificada_por,
             "certificada_en": m.certificada_en.isoformat() if m.certificada_en else None,
             "propietario_id": m.propietario_id, "origen": m.origen,
             "capacidad_requerida": m.capacidad_requerida}
    if detalle:
        datos.update({"etiqueta_i18n": cargar(m.etiqueta_i18n, {}), "descripcion_i18n": cargar(m.descripcion_i18n, {}),
                      "expresion": m.expresion, "filtros_defecto": cargar(m.filtros_defecto, {}),
                      "handler": m.handler, "creada_por": m.creada_por,
                      "validada_en": m.validada_en.isoformat() if m.validada_en else None,
                      "validada_version": m.validada_version,
                      "retirada_en": m.retirada_en.isoformat() if m.retirada_en else None})
    return datos


def listar(db: Session, org: str, caps: set, idioma: Optional[str] = None, estado: Optional[str] = None,
           categoria: Optional[str] = None) -> list[dict]:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    asegurar(db, org)
    q = db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org)
    if "analitica.catalogo" not in caps:
        q = q.filter(AnaliticaMetrica.estado == "certificada")   # el resto solo ve lo gobernado
    elif estado:
        q = q.filter(AnaliticaMetrica.estado == estado)
    if categoria:
        q = q.filter(AnaliticaMetrica.categoria == categoria)
    # F5: las que exigen una capacidad extra (salarial o personal) solo las ve quien la tiene.
    filas = [m for m in q.order_by(AnaliticaMetrica.categoria, AnaliticaMetrica.clave)
             if not m.capacidad_requerida or m.capacidad_requerida in caps]
    return con_etiquetas_de_dimension(db, org, idioma, [serializar(m, idioma) for m in filas])


def con_etiquetas_de_dimension(db: Session, org: str, idioma: str, metricas: list[dict]) -> list[dict]:
    """§18.7: cada dimensión con su etiqueta de negocio (`dimensiones_etiquetas`), para que ninguna pantalla
    enseñe `usuario_id` ni `proyectos.nombre`. Misma capa que la salida (`salida/legible`). Nunca lanza."""
    try:
        from app.services.analitica.catalogo.repositorio import esquema_de
        cat = legible.catalogo(db, org, idioma, esquema_de(db, org))
    except Exception:  # sin catálogo: nombres humanizados
        logging.getLogger(__name__).debug("con_etiquetas_de_dimension: excepcion ignorada", exc_info=True)
        cat = legible.Catalogo(idioma=idioma)
    for m in metricas:
        base = m.get("entidad_base")
        m["dimensiones_etiquetas"] = {
            d: legible.etiqueta_de_columna(cat, str(d).replace(".", "_"), base) for d in m.get("dimensiones") or []}
    return metricas


def cargar_metrica(db: Session, org: str, clave: str) -> AnaliticaMetrica:
    m = db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org,
                                          AnaliticaMetrica.clave == clave).first()
    if m is None:
        raise _error(404, "analitica_metrica_no_encontrada", clave=clave)
    return m


def existe_metrica(db: Session, org: Optional[str], clave: str) -> bool:
    """¿Tiene la empresa `org` una métrica con esa clave? (sin empresa, no)."""
    return bool(org) and db.query(AnaliticaMetrica.id).filter(
        AnaliticaMetrica.organization_id == org, AnaliticaMetrica.clave == clave).first() is not None


_OMITIR = object()   # el campo no se guarda (p. ej. `entidad_base` de una calculada)


def _no_valido(campo: str):
    return _error(422, "analitica_campo_no_valido", campo=campo)


def _v_entidad_base(db: Session, org: str, valor, tipo: str, campo: str):
    if tipo != "declarativa":
        return _OMITIR
    if esquema_de(db, org).entidad(valor or "") is None:
        raise _no_valido(campo)
    return valor


def _v_expresion(db: Session, org: str, valor, tipo: str, campo: str):
    expr = (valor or "").strip()
    if tipo == "declarativa" and not expr:
        raise _no_valido(campo)
    if len(expr) > 4000 or ";" in expr:
        raise _no_valido(campo)
    return expr or None


def _v_dimensiones(db: Session, org: str, valor, tipo: str, campo: str):
    dims = valor or []
    if not isinstance(dims, list) or not all(isinstance(d, str) and len(d) <= 160 for d in dims) or len(dims) > 30:
        raise _no_valido(campo)
    return volcar(dims)


def _v_filtros_defecto(db: Session, org: str, valor, tipo: str, campo: str):
    filtros = valor or {}
    if not isinstance(filtros, dict) or not all(isinstance(v, (str, int, float, bool)) for v in filtros.values()):
        raise _no_valido(campo)
    return volcar(filtros)


def _v_de_lista(admitidos: tuple):
    """Validador de un campo que solo admite vacío o un valor de `admitidos`."""
    def validar(db: Session, org: str, valor, tipo: str, campo: str):
        if valor not in (None, "", *admitidos):
            raise _no_valido(campo)
        return valor or None
    return validar


def _v_handler(db: Session, org: str, valor, tipo: str, campo: str):
    if tipo == "calculada" and not existe(valor):
        raise _no_valido(campo)
    return valor if tipo == "calculada" else None


def _v_i18n(db: Session, org: str, valor, tipo: str, campo: str):
    if valor is not None and not isinstance(valor, dict):
        raise _no_valido(campo)
    return volcar({k: str(v)[:2000] for k, v in (valor or {}).items() if k in ("es", "en", "zh")})


def _v_categoria(db: Session, org: str, valor, tipo: str, campo: str):
    return (valor or None) and str(valor)[:60]


def _v_propietario(db: Session, org: str, valor, tipo: str, campo: str):
    return valor or None


#: Campos editables de una métrica, en el orden en que se validan, y su validador.
_VALIDADORES = (
    ("entidad_base", _v_entidad_base), ("expresion", _v_expresion), ("dimensiones", _v_dimensiones),
    ("filtros_defecto", _v_filtros_defecto), ("grano", _v_de_lista(GRANOS)),
    ("grafico_defecto", _v_de_lista(GRAFICOS)), ("handler", _v_handler), ("etiqueta_i18n", _v_i18n),
    ("descripcion_i18n", _v_i18n), ("categoria", _v_categoria), ("propietario_id", _v_propietario),
)


def _validar_campos(db: Session, org: str, datos: dict, tipo: str) -> dict:
    if tipo not in ("declarativa", "calculada"):
        raise _no_valido("tipo")
    limpio: dict[str, Any] = {}
    for campo, validar in _VALIDADORES:
        if campo not in datos:
            continue
        valor = validar(db, org, datos[campo], tipo, campo)
        if valor is not _OMITIR:
            limpio[campo] = valor
    return limpio


def _auditar(db: Session, usuario, accion: str, m: AnaliticaMetrica, evento: str, antes=None, despues=None) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, accion, "analitica_metricas", m.id, m.clave, old_values=antes, new_values=despues,
              metadata={"evento": evento, "version": m.version})


def crear(db: Session, usuario, org: str, datos: dict) -> dict:
    clave = (datos.get("clave") or "").strip()
    if not _CLAVE.match(clave):
        raise _error(422, "analitica_campo_no_valido", campo="clave")
    if db.query(AnaliticaMetrica.id).filter(AnaliticaMetrica.organization_id == org,
                                            AnaliticaMetrica.clave == clave).first():
        raise _error(409, "analitica_clave_existente", clave=clave)
    tipo = datos.get("tipo") or "declarativa"
    campos = _validar_campos(db, org, {**datos, "entidad_base": datos.get("entidad_base"),
                                       "expresion": datos.get("expresion")} if tipo == "declarativa" else datos, tipo)
    m = AnaliticaMetrica(organization_id=org, clave=clave, tipo=tipo, estado="borrador", origen="empresa",
                         creada_por=usuario.id, propietario_id=campos.pop("propietario_id", None) or usuario.id,
                         **campos)
    m.version = version_de(definicion_de_fila(m))
    db.add(m)
    db.flush()
    _auditar(db, usuario, "CREATE", m, "analitica.catalogo.cambiar", despues=campos_versionados(definicion_de_fila(m)))
    db.commit()
    return serializar(m, detalle=True)


def editar(db: Session, usuario, org: str, clave: str, datos: dict) -> dict:
    m = cargar_metrica(db, org, clave)
    antes = campos_versionados(definicion_de_fila(m))
    campos = _validar_campos(db, org, datos, datos.get("tipo") or m.tipo)
    for k, v in campos.items():
        setattr(m, k, v)
    if "tipo" in datos and datos["tipo"]:
        m.tipo = datos["tipo"]
    m.origen = "empresa"
    nueva = version_de(definicion_de_fila(m))
    descertificada = False
    if nueva != m.version:
        m.version = nueva
        if m.estado == "certificada":
            m.estado, m.certificada_por, m.certificada_en = "borrador", None, None
            descertificada = True
    db.flush()
    _auditar(db, usuario, "UPDATE", m, "analitica.catalogo.cambiar", antes=antes,
             despues={**campos_versionados(definicion_de_fila(m)), "descertificada": descertificada})
    db.commit()
    return serializar(m, detalle=True)


def ensayar(db: Session, usuario, org: str, clave: str, caps: set) -> dict:
    """Compila con WHERE 1=0 y lo ejecuta en la base principal (sin leer datos)."""
    m = cargar_metrica(db, org, clave)
    definicion = definicion_de_fila(m)
    if m.tipo == "calculada":
        if not existe(m.handler):
            raise _error(422, "analitica_metrica_no_valida", motivo=texto_de_salida("metrica.calculo_no_registrado", calculo=m.handler))
        sql = None
    else:
        esquema = esquema_de(db, org)
        lim = limites(db, org)
        dialecto = dialecto_principal(db)
        consulta = MetricQuery(metric=m.clave, dimensions=list(definicion.dimensiones))
        plan = compilar(definicion, consulta, esquema, dialecto=dialecto, filas_max=lim.filas_max, solo_validar=True)
        contexto = contexto_de(esquema, org, caps, alcance_de(db, usuario, caps), lim.filas_max)
        seguro = aplicar(plan.sql, contexto, lectura=dialecto, escritura=dialecto)
        ejecutar_principal(db, seguro.sql, org, limite=1, tiempo_max_ms=lim.tiempo_max_ms, coste_max=None)
        sql = seguro.sql
    m.validada_en, m.validada_version = datetime.now(timezone.utc), m.version
    db.flush()
    _auditar(db, usuario, "UPDATE", m, "analitica.ensayar", despues={"validada_version": m.version})
    db.commit()
    return {"clave": m.clave, "version": m.version, "valida": True, "sql": sql}


def nombre_de_metrica(m: AnaliticaMetrica) -> str:
    """El nombre de la métrica en el idioma de quien lee: lo que se enseña en lugar de su clave."""
    return texto(m.etiqueta_i18n, idioma_en_curso()) or m.clave


def certificar(db: Session, usuario, org: str, clave: str, caps: set) -> dict:
    if "analitica.certificar" not in caps and not getattr(usuario, "is_superadmin", False):
        raise _error(403, "capacidad_requerida", capacidad="analitica.certificar")
    m = cargar_metrica(db, org, clave)
    if m.estado == "retirada":
        raise _error(409, "analitica_metrica_retirada", clave=nombre_de_metrica(m))
    if m.creada_por and m.creada_por == usuario.id:
        raise _error(409, "analitica_sod_certificacion")
    if not m.validada_version or m.validada_version != m.version:
        raise _error(409, "analitica_metrica_sin_ensayo")
    antes = {"estado": m.estado}
    m.estado, m.certificada_por, m.certificada_en = "certificada", usuario.id, datetime.now(timezone.utc)
    db.flush()
    _auditar(db, usuario, "APPROVE", m, "analitica.certificar", antes=antes, despues={"estado": m.estado})
    db.commit()
    return serializar(m, detalle=True)


def retirar(db: Session, usuario, org: str, clave: str, caps: set) -> dict:
    if "analitica.certificar" not in caps and not getattr(usuario, "is_superadmin", False):
        raise _error(403, "capacidad_requerida", capacidad="analitica.certificar")
    m = cargar_metrica(db, org, clave)
    antes = {"estado": m.estado}
    m.estado, m.retirada_por, m.retirada_en = "retirada", usuario.id, datetime.now(timezone.utc)
    db.flush()
    _auditar(db, usuario, "UPDATE", m, "analitica.retirar", antes=antes, despues={"estado": m.estado})
    db.commit()
    return serializar(m, detalle=True)
